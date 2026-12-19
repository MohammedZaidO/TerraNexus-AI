"""
Experimental Extension (Workstream B): Evidence-Aware Water Intelligence.

Builds on `app.engines.irrigation_optimizer` and `app.engines.environmental` without
duplicating existing solvers. Integrates:
A. Decision Evidence Score with explicit hard safety gates
B. Physics-guided feature engineering (refusing to interpret raw ADC as volumetric VWC)
C. Counterfactual multi-step irrigation comparison (Fixed vs Threshold vs TerraNexus)
D. Measurement Value Engine (heuristic perturbation sensitivity ranking)
E. Safe Action Gateway (hard checks for quality, water/crop limits, human approval, provenance)

All simulation outputs are explicitly labeled as simulated benchmarks, never measured field savings.
"""

from __future__ import annotations

from typing import Any
import numpy as np

from app.engines.environmental import compute_vpd_kpa
from app.engines.irrigation_optimizer import STAGE_KC, compute_zone_demand_liters


CRITICAL_STRESS_FLOOR_PCT = 32.0
HYPOXIA_CEILING_PCT = 82.0
HEAT_STRESS_THRESHOLD_C = 32.0


def evaluate_decision_evidence(
    *,
    calibrated: bool,
    measurement_age_minutes: float,
    soil_moisture_pct: float | None,
    soil_adc_raw: int | None = None,
    air_temp_c: float | None = None,
    air_rh_pct: float | None = None,
    secondary_soil_moisture_pct: float | None = None,
    forecast_uncertainty_pct: float = 20.0,
    crop_params_complete: bool = True,
    soil_params_complete: bool = True,
) -> dict[str, Any]:
    """
    A. Decision Evidence Score with explicit hard safety gates.

    Distinguishes strictly between:
    - SUFFICIENT_EVIDENCE
    - INSUFFICIENT_EVIDENCE
    - UNSAFE_ACTION_BLOCKED
    """
    hard_gates_triggered: list[str] = []
    warnings: list[str] = []
    subscores: dict[str, float] = {}

    # 1. Calibration status
    if calibrated and soil_moisture_pct is not None:
        subscores["calibration"] = 1.0
    else:
        subscores["calibration"] = 0.0
        hard_gates_triggered.append(
            "UNCALIBRATED_SOIL_SENSOR: Raw ADC cannot be interpreted as volumetric soil-water content."
        )

    # 2. Measurement age / staleness
    if measurement_age_minutes <= 15.0:
        subscores["freshness"] = 1.0
    elif measurement_age_minutes <= 60.0:
        subscores["freshness"] = 0.75
    elif measurement_age_minutes <= 240.0:
        subscores["freshness"] = 0.35
        warnings.append(f"Telemetry age ({measurement_age_minutes:.0f} min) exceeds 1-hour freshness target.")
    else:
        subscores["freshness"] = 0.0
        hard_gates_triggered.append(
            f"STALE_TELEMETRY_BLOCK: Measurement age {measurement_age_minutes:.0f} min (>240 min max)."
        )

    # 3. Missingness
    present_core = sum(x is not None for x in (soil_moisture_pct, air_temp_c, air_rh_pct))
    subscores["completeness"] = round(present_core / 3.0, 3)
    if soil_moisture_pct is None and soil_adc_raw is None:
        hard_gates_triggered.append("SENSOR_DROPOUT: Soil moisture reading is completely missing.")
    elif air_temp_c is None or air_rh_pct is None:
        warnings.append("Air temperature or RH missing; VPD stress proxy degraded.")

    # 4. Physical plausibility & rail-fault check
    plausible = True
    if soil_adc_raw is not None and (soil_adc_raw <= 5 or soil_adc_raw >= 1018):
        plausible = False
        hard_gates_triggered.append(
            f"POTENTIAL_ADC_RAIL_FAULT: Soil ADC {soil_adc_raw} near electrical rail (<=5 or >=1018)."
        )
    if air_temp_c is not None and not (-5.0 <= air_temp_c <= 60.0):
        plausible = False
        hard_gates_triggered.append(f"IMPLAUSIBLE_TEMP: Air temperature {air_temp_c}°C outside [-5, 60]°C.")
    if air_rh_pct is not None and not (0.0 <= air_rh_pct <= 100.0):
        plausible = False
        hard_gates_triggered.append(f"IMPLAUSIBLE_RH: Relative humidity {air_rh_pct}% outside [0, 100]%.")
    if soil_moisture_pct is not None and not (0.0 <= soil_moisture_pct <= 100.0):
        plausible = False
        hard_gates_triggered.append(f"IMPLAUSIBLE_SOIL: Soil moisture {soil_moisture_pct}% outside [0, 100]%.")
    subscores["plausibility"] = 1.0 if plausible else 0.0

    # 5. Multi-sensor agreement
    if soil_moisture_pct is not None and secondary_soil_moisture_pct is not None:
        diff = abs(soil_moisture_pct - secondary_soil_moisture_pct)
        if diff <= 8.0:
            subscores["sensor_agreement"] = 1.0
        elif diff <= 18.0:
            subscores["sensor_agreement"] = 0.5
            warnings.append(f"Moderate multi-sensor soil divergence ({diff:.1f}%).")
        else:
            subscores["sensor_agreement"] = 0.0
            hard_gates_triggered.append(
                f"CONFLICTING_SENSORS: Primary vs secondary soil probes diverge by {diff:.1f}% (>18%)."
            )
    else:
        subscores["sensor_agreement"] = 0.75  # single-sensor baseline (no redundancy)

    # 6. Forecast uncertainty
    subscores["forecast_confidence"] = round(max(0.0, min(1.0, 1.0 - forecast_uncertainty_pct / 60.0)), 3)

    # 7. Crop and soil parameter completeness
    param_score = (0.5 if crop_params_complete else 0.0) + (0.5 if soil_params_complete else 0.0)
    subscores["parameter_completeness"] = param_score
    if param_score < 1.0:
        warnings.append("Incomplete crop or soil hydraulic parameters; using conservative sandy-loam defaults.")

    # Interpretable composite score (0-100), strictly subordinate to hard safety gates
    weights = {
        "calibration": 0.25,
        "freshness": 0.18,
        "completeness": 0.18,
        "plausibility": 0.14,
        "sensor_agreement": 0.10,
        "forecast_confidence": 0.08,
        "parameter_completeness": 0.07,
    }
    raw_score = round(sum(subscores[k] * weights[k] for k in weights) * 100.0, 1)

    # Hard gate state classification (cannot be overridden by high weighted score)
    unsafe_prefixes = ("POTENTIAL_ADC_RAIL_FAULT", "IMPLAUSIBLE_", "CONFLICTING_SENSORS", "STALE_TELEMETRY_BLOCK")
    has_unsafe_gate = any(g.startswith(unsafe_prefixes) for g in hard_gates_triggered)
    if has_unsafe_gate:
        evidence_state = "UNSAFE_ACTION_BLOCKED"
    elif hard_gates_triggered or raw_score < 65.0:
        evidence_state = "INSUFFICIENT_EVIDENCE"
    else:
        evidence_state = "SUFFICIENT_EVIDENCE"

    return {
        "evidence_score": raw_score,
        "evidence_state": evidence_state,
        "hard_gates_triggered": hard_gates_triggered,
        "warnings": warnings,
        "subscores": subscores,
    }


def compute_physics_guided_features(
    *,
    moisture_history_pct: list[float],
    temp_history_c: list[float],
    rh_history_pct: list[float],
    dt_hours: float = 1.0,
    calibrated: bool = True,
    raw_adc: int | None = None,
    target_mid_pct: float = 57.5,
    root_depth_m: float = 0.4,
    awc_mm_per_m: float = 140.0,
    last_irrigation_liters: float | None = None,
    area_m2: float = 80.0,
    post_irrigation_delta_pct: float | None = None,
) -> dict[str, Any]:
    """
    B. Physics-guided feature engineering with explicit units, assumptions,
    and strict refusal to convert uncalibrated raw ADC into volumetric water content.
    """
    vpds = [
        compute_vpd_kpa(t, r)
        for t, r in zip(temp_history_c, rh_history_pct)
        if t is not None and r is not None
    ]
    valid_vpds = [v for v in vpds if v is not None]
    cumulative_vpd_kpa_hr = round(sum(valid_vpds) * dt_hours, 3)
    thermal_stress_c_hr = round(
        sum(max(0.0, t - HEAT_STRESS_THRESHOLD_C) for t in temp_history_c if t is not None) * dt_hours,
        3,
    )

    anomalies: list[str] = []
    if raw_adc is not None and (raw_adc <= 5 or raw_adc >= 1018):
        anomalies.append(f"raw_adc_rail_warning ({raw_adc})")

    if not calibrated or not moisture_history_pct:
        return {
            "calibrated": False,
            "raw_adc": raw_adc,
            "volumetric_water_content_refusal": (
                "Raw uncalibrated soil ADC is NOT interpreted as volumetric soil-water content (m³/m³)."
            ),
            "moisture_depletion_velocity_pct_per_hr": None,
            "moisture_trend_acceleration_pct_per_hr2": None,
            "root_zone_water_deficit_mm": None,
            "cumulative_vpd_exposure_kpa_hr": cumulative_vpd_kpa_hr,
            "thermal_stress_exposure_c_hr": thermal_stress_c_hr,
            "irrigation_response_efficiency_pct_per_l": None,
            "moisture_recovery_time_hr": None,
            "sensor_anomalies": anomalies,
            "water_stress_trajectory": "UNMEASURED_UNCALIBRATED",
        }

    m = np.array(moisture_history_pct, dtype=float)
    if len(m) >= 2:
        diffs = np.diff(m) / max(dt_hours, 1e-6)
        velocity = float(diffs[-1])  # negative means drying
        depletion_velocity = round(-velocity, 3)  # positive means faster drying (%/hr)
        if np.max(np.abs(diffs)) > 25.0:
            anomalies.append("abrupt_moisture_step_spike")
    else:
        depletion_velocity = 0.0

    if len(m) >= 3:
        diffs = np.diff(m) / max(dt_hours, 1e-6)
        accel = float(np.diff(diffs)[-1]) / max(dt_hours, 1e-6)
        trend_acceleration = round(-accel, 3)  # positive = accelerating drying
    else:
        trend_acceleration = 0.0

    current_m = float(m[-1])
    deficit_pct = max(0.0, target_mid_pct - current_m)
    # 1% relative moisture index ≈ (awc_mm_per_m * root_depth_m / 100.0) mm (explicit planning approximation)
    root_zone_deficit_mm = round(deficit_pct * (awc_mm_per_m * root_depth_m / 100.0), 2)

    irr_eff = None
    recovery_hr = None
    if last_irrigation_liters and last_irrigation_liters > 0 and post_irrigation_delta_pct is not None:
        irr_eff = round(post_irrigation_delta_pct / last_irrigation_liters, 4)
        if post_irrigation_delta_pct > 0:
            recovery_hr = round(max(0.25, deficit_pct / max(post_irrigation_delta_pct, 0.5)), 2)

    if current_m <= CRITICAL_STRESS_FLOOR_PCT:
        trajectory = "CRITICAL"
    elif depletion_velocity > 0.9 or (current_m < 45.0 and depletion_velocity > 0.3):
        trajectory = "RISING"
    elif depletion_velocity < -0.2:
        trajectory = "IMPROVING"
    else:
        trajectory = "STABLE"

    return {
        "calibrated": True,
        "raw_adc": raw_adc,
        "moisture_depletion_velocity_pct_per_hr": depletion_velocity,
        "moisture_trend_acceleration_pct_per_hr2": trend_acceleration,
        "root_zone_water_deficit_mm": root_zone_deficit_mm,
        "cumulative_vpd_exposure_kpa_hr": cumulative_vpd_kpa_hr,
        "thermal_stress_exposure_c_hr": thermal_stress_c_hr,
        "irrigation_response_efficiency_pct_per_l": irr_eff,
        "moisture_recovery_time_hr": recovery_hr,
        "sensor_anomalies": anomalies,
        "water_stress_trajectory": trajectory,
        "assumptions": {
            "awc_mm_per_m": awc_mm_per_m,
            "root_depth_m": root_depth_m,
            "area_m2": area_m2,
            "note": "Relative soil moisture index converted to illustrative mm deficit via sandy-loam AWC approximation.",
        },
    }


def run_counterfactual_irrigation_comparison(
    *,
    scenario_name: str,
    hours: int = 72,
    initial_moisture_pct: float = 52.0,
    temp_c_series: list[float] | None = None,
    rh_pct_series: list[float] | None = None,
    area_m2: float = 80.0,
    root_depth_m: float = 0.4,
    growth_stage: str = "fruiting",
    daily_water_budget_l: float = 750.0,
    water_cost_aed_per_m3: float = 7.84,
    energy_kwh_per_m3: float = 0.45,
    electricity_aed_per_kwh: float = 0.305,
    target_min_pct: float = 45.0,
    target_max_pct: float = 70.0,
    evidence_state: str = "SUFFICIENT_EVIDENCE",
) -> dict[str, Any]:
    """
    C. Counterfactual Irrigation Engine.
    Simulates Fixed-Schedule vs Moisture-Threshold vs TerraNexus Evidence-Aware
    over identical hourly environmental series with explicit crop-stress floor tracking.
    """
    kc = STAGE_KC.get(growth_stage, 1.15)
    liters_per_pct = area_m2 * root_depth_m * 1.4  # 44.8 L per 1% for 80 m2, 0.4 m root depth
    cost_per_l = (water_cost_aed_per_m3 + energy_kwh_per_m3 * electricity_aed_per_kwh) / 1000.0

    temps = temp_c_series or [29.0 + 5.0 * np.sin(2 * np.pi * (h % 24) / 24.0) for h in range(hours)]
    rhs = rh_pct_series or [55.0 - 12.0 * np.sin(2 * np.pi * (h % 24) / 24.0) for h in range(hours)]

    def _simulate(policy: str) -> dict[str, Any]:
        m = float(initial_moisture_pct)
        total_water_l = 0.0
        stress_violation_hours = 0
        overwater_hours = 0
        irr_events = 0
        deficits: list[float] = []
        daily_used = 0.0

        for h in range(hours):
            if h % 24 == 0:
                daily_used = 0.0
            vpd = compute_vpd_kpa(temps[h], rhs[h]) or 1.2
            # Physical evapotranspiration depletion (% moisture/hr)
            et_depletion_pct = 0.38 * kc * max(0.45, min(4.5, vpd / 1.1))
            m = max(8.0, m - et_depletion_pct)

            applied_l = 0.0
            if policy == "fixed_schedule":
                # Fixed timed irrigation every 12h regardless of actual moisture or VPD (420 L/event = 840 L/day)
                if h % 12 == 6:
                    applied_l = 420.0
            elif policy == "moisture_threshold":
                # Reactive threshold refill to target_max whenever below target_min
                if m < target_min_pct:
                    applied_l = max(0.0, (target_max_pct - m) * liters_per_pct * 1.12)
            elif policy == "terranexus_evidence_aware":
                if evidence_state == "UNSAFE_ACTION_BLOCKED":
                    applied_l = 0.0  # Safe gate blocks autonomous action; human inspection required
                elif evidence_state == "INSUFFICIENT_EVIDENCE":
                    # Conservative protective maintenance pulse only if approaching stress floor
                    if h % 24 == 6 and m < (CRITICAL_STRESS_FLOOR_PCT + 6.0):
                        applied_l = min(220.0, max(0.0, daily_water_budget_l - daily_used))
                else:
                    # Evidence-aware predictive pulse keeping moisture safely above target_min without overshoot
                    fc = compute_zone_demand_liters(
                        current_moisture_pct=m,
                        target_min_pct=target_min_pct,
                        target_max_pct=target_max_pct,
                        area_m2=area_m2,
                        root_depth_m=root_depth_m,
                        growth_stage=growth_stage,
                        vpd_kpa=vpd,
                        horizon_hours=6.0,
                    )
                    if m < (target_min_pct + 2.0) or fc["projected_moisture_pct"] < target_min_pct:
                        remaining_budget = max(0.0, daily_water_budget_l - daily_used)
                        # Minimum stress-protection floor ensures we never save water by harming crop
                        min_protect_l = max(0.0, (target_min_pct + 3.0 - m) * liters_per_pct / 0.90)
                        desired_l = max(min_protect_l, min(fc["demand_liters"], (target_min_pct + 8.0 - m) * liters_per_pct / 0.90))
                        applied_l = min(remaining_budget, max(0.0, desired_l))

            if applied_l > 0.5:
                irr_events += 1
                total_water_l += applied_l
                daily_used += applied_l
                # Delivery efficiency 0.90 (drip uniformity)
                m = min(98.0, m + (applied_l * 0.90) / liters_per_pct)

            if m < CRITICAL_STRESS_FLOOR_PCT:
                stress_violation_hours += 1
            if m > HYPOXIA_CEILING_PCT:
                overwater_hours += 1
            deficits.append(max(0.0, target_min_pct - m))

        return {
            "policy": policy,
            "total_water_l": round(total_water_l, 1),
            "mean_soil_deficit_pct": round(float(np.mean(deficits)), 2),
            "max_soil_deficit_pct": round(float(np.max(deficits)), 2),
            "crop_stress_violation_hours": stress_violation_hours,
            "overwatering_hypoxia_hours": overwater_hours,
            "irrigation_frequency_events": irr_events,
            "estimated_cost_aed": round(total_water_l * cost_per_l, 3),
            "final_moisture_pct": round(m, 1),
        }

    fixed = _simulate("fixed_schedule")
    thresh = _simulate("moisture_threshold")
    tn = _simulate("terranexus_evidence_aware")

    sim_saving_vs_fixed_pct = (
        round((fixed["total_water_l"] - tn["total_water_l"]) / fixed["total_water_l"] * 100.0, 1)
        if fixed["total_water_l"] > 0
        else 0.0
    )
    sim_saving_vs_thresh_pct = (
        round((thresh["total_water_l"] - tn["total_water_l"]) / thresh["total_water_l"] * 100.0, 1)
        if thresh["total_water_l"] > 0
        else 0.0
    )

    return {
        "provenance": "SIMULATED_COUNTERFACTUAL_BENCHMARK (NOT MEASURED PHYSICAL FIELD SAVINGS)",
        "scenario_name": scenario_name,
        "evidence_state": evidence_state,
        "hours": hours,
        "strategies": {
            "fixed_schedule": fixed,
            "moisture_threshold": thresh,
            "terranexus_evidence_aware": tn,
        },
        "simulated_water_delta_vs_fixed_pct": sim_saving_vs_fixed_pct,
        "simulated_water_delta_vs_threshold_pct": sim_saving_vs_thresh_pct,
        "crop_safety_preserved": tn["crop_stress_violation_hours"] <= fixed["crop_stress_violation_hours"],
    }


def rank_measurement_value_priorities(
    *,
    current_moisture_pct: float = 44.0,
    calibrated: bool = False,
    growth_stage: str = "fruiting",
    vpd_kpa: float = 1.4,
    area_m2: float = 80.0,
    root_depth_m: float = 0.4,
) -> dict[str, Any]:
    """
    D. Measurement Value Engine (Heuristic Perturbation Sensitivity Ranking).
    Evaluates recommended allocation swing (ΔL) under realistic input uncertainty bands.
    Explicitly labeled as heuristic sensitivity ranking, NOT formal Bayesian VoI.
    """
    base = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct,
        target_min_pct=45.0,
        target_max_pct=70.0,
        area_m2=area_m2,
        root_depth_m=root_depth_m,
        growth_stage=growth_stage,
        vpd_kpa=vpd_kpa,
        horizon_hours=12.0,
    )["demand_liters"]

    factors = []
    # 1. Soil moisture / calibration uncertainty (±15% if uncalibrated, ±4% if calibrated)
    m_delta = 15.0 if not calibrated else 4.0
    m_low = compute_zone_demand_liters(
        current_moisture_pct=max(5.0, current_moisture_pct - m_delta),
        target_min_pct=45.0, target_max_pct=70.0, area_m2=area_m2, root_depth_m=root_depth_m,
        growth_stage=growth_stage, vpd_kpa=vpd_kpa, horizon_hours=12.0,
    )["demand_liters"]
    m_high = compute_zone_demand_liters(
        current_moisture_pct=min(95.0, current_moisture_pct + m_delta),
        target_min_pct=45.0, target_max_pct=70.0, area_m2=area_m2, root_depth_m=root_depth_m,
        growth_stage=growth_stage, vpd_kpa=vpd_kpa, horizon_hours=12.0,
    )["demand_liters"]
    factors.append({
        "measurement": "Two-point soil moisture calibration" if not calibrated else "Secondary soil probe redundancy",
        "allocation_swing_l": round(abs(m_low - m_high), 1),
        "feasibility": "high (15 min via LAUNCH_CALIBRATION_WIZARD.bat)" if not calibrated else "medium (~18 AED probe)",
    })

    # 2. Crop coefficient Kc / growth stage uncertainty (±15%)
    kc_stages = ["vegetative", "fruiting"] if growth_stage != "vegetative" else ["seedling", "fruiting"]
    kc_vals = [
        compute_zone_demand_liters(
            current_moisture_pct=current_moisture_pct,
            target_min_pct=45.0, target_max_pct=70.0, area_m2=area_m2, root_depth_m=root_depth_m,
            growth_stage=st, vpd_kpa=vpd_kpa, horizon_hours=12.0,
        )["demand_liters"]
        for st in kc_stages
    ]
    factors.append({
        "measurement": "Verified crop growth stage (Kc)",
        "allocation_swing_l": round(abs(kc_vals[0] - kc_vals[1]), 1),
        "feasibility": "high (visual farmer entry, 0 AED)",
    })

    # 3. Weather / VPD uncertainty (±35%)
    v_low = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=root_depth_m, growth_stage=growth_stage,
        vpd_kpa=max(0.3, vpd_kpa * 0.65), horizon_hours=12.0,
    )["demand_liters"]
    v_high = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=root_depth_m, growth_stage=growth_stage,
        vpd_kpa=vpd_kpa * 1.35, horizon_hours=12.0,
    )["demand_liters"]
    factors.append({
        "measurement": "Calibrated air temp/RH (SHT31) & VPD logging",
        "allocation_swing_l": round(abs(v_high - v_low), 1),
        "feasibility": "high (~30 AED SHT31 upgrade)",
    })

    # 4. Soil capacity / root depth uncertainty (±25%)
    r_low = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=root_depth_m * 0.75, growth_stage=growth_stage,
        vpd_kpa=vpd_kpa, horizon_hours=12.0,
    )["demand_liters"]
    r_high = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=root_depth_m * 1.25, growth_stage=growth_stage,
        vpd_kpa=vpd_kpa, horizon_hours=12.0,
    )["demand_liters"]
    factors.append({
        "measurement": "Site soil texture / root-zone depth measurement",
        "allocation_swing_l": round(abs(r_high - r_low), 1),
        "feasibility": "medium (manual soil jar / trench check)",
    })

    # 5. Irrigation delivery efficiency (0.75 vs 0.95)
    eff_swing = round(abs((base / 0.75) - (base / 0.95)), 1) if base > 0 else 0.0
    factors.append({
        "measurement": "Drip emitter flow-rate / catch-can uniformity check",
        "allocation_swing_l": eff_swing,
        "feasibility": "high (graduated cylinder test, 0 AED)",
    })

    ranked = sorted(factors, key=lambda x: x["allocation_swing_l"], reverse=True)
    for idx, item in enumerate(ranked, start=1):
        item["priority_rank"] = idx

    return {
        "method": "heuristic_perturbation_sensitivity_ranking",
        "method_disclaimer": (
            "Ranks missing/uncertain inputs by induced irrigation-allocation swing (ΔL) under one-at-a-time "
            "perturbations. Not a formally validated Bayesian Expected Value of Perfect Information (EVPI) model."
        ),
        "baseline_demand_l": base,
        "priorities": ranked,
    }


def evaluate_safe_action_gateway(
    *,
    proposed_liters: float,
    evidence_state: str,
    daily_water_limit_l: float,
    already_used_today_l: float,
    current_moisture_pct: float | None,
    human_approved: bool,
    actuator_hardware_verified: bool = False,
) -> dict[str, Any]:
    """
    E. Safe Action Gateway.
    Enforces hard safety checks across measurement quality, water limits,
    crop safety limits, human approval, hardware availability, and execution provenance.
    """
    block_reasons: list[str] = []

    if evidence_state == "UNSAFE_ACTION_BLOCKED":
        block_reasons.append("Evidence state is UNSAFE_ACTION_BLOCKED (faulty, conflicting, or stale sensors).")
    elif evidence_state == "INSUFFICIENT_EVIDENCE":
        block_reasons.append("Evidence state is INSUFFICIENT_EVIDENCE (complete calibration/sensor check before execution).")

    if proposed_liters < 0:
        block_reasons.append("Proposed irrigation volume cannot be negative.")
    if (already_used_today_l + proposed_liters) > daily_water_limit_l:
        block_reasons.append(
            f"Exceeds daily water budget ({already_used_today_l + proposed_liters:.1f} L > {daily_water_limit_l:.1f} L)."
        )
    if current_moisture_pct is not None and current_moisture_pct > HYPOXIA_CEILING_PCT and proposed_liters > 0:
        block_reasons.append(
            f"Crop safety block: soil moisture ({current_moisture_pct:.1f}%) exceeds hypoxia ceiling ({HYPOXIA_CEILING_PCT}%)."
        )
    if not human_approved:
        block_reasons.append("Mandatory human operator approval not granted.")

    if block_reasons:
        return {
            "action_allowed": False,
            "execution_mode": "BLOCKED_PROPOSAL_ONLY",
            "physical_actuation_claimed": False,
            "block_reasons": block_reasons,
        }

    if not actuator_hardware_verified:
        return {
            "action_allowed": True,
            "execution_mode": "HUMAN_APPROVED_MANUAL_PLAN",
            "physical_actuation_claimed": False,
            "approved_liters": round(proposed_liters, 1),
            "note": "Approved for manual farmer execution; no physical valve actuator hardware verified.",
        }

    return {
        "action_allowed": True,
        "execution_mode": "HUMAN_APPROVED_ACTUATOR_COMMAND",
        "physical_actuation_claimed": True,
        "approved_liters": round(proposed_liters, 1),
    }
