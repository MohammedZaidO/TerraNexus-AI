"""
Experimental Release Candidate (Workstream B): Evidence-Aware Water Intelligence.

Builds on `app.engines.irrigation_optimizer` and `app.engines.environmental` without
duplicating existing solvers. Provides:
1. Decision Evidence Score with explicit hard safety gates
2. Physics-guided feature engineering (refusing raw ADC -> volumetric VWC conversion)
3. Fair Constrained Counterfactual Irrigation Engine + Separate Unconstrained Reference
4. Deterministic Robust Uncertainty-Aware Optimization across plausible VPD/AWC/efficiency envelopes
5. Sensitivity-Based Measurement Prioritization (explicitly distinguished from formal EVPI)
6. Six-State Agricultural Safe Action Gateway with Conservative Fallback Guidance
   (blocking unsafe automation NEVER silently recommends zero irrigation)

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
DEFAULT_AWC_MM_PER_M = 140.0
DEFAULT_DRIP_EFFICIENCY = 0.90

# Explicit 6-state agricultural safety taxonomy
SAFETY_STATES = (
    "SAFE_RECOMMENDATION",
    "HUMAN_APPROVED_MANUAL_PLAN",
    "INSUFFICIENT_EVIDENCE",
    "AUTOMATED_EXECUTION_BLOCKED",
    "MANUAL_INSPECTION_REQUIRED",
    "CONSERVATIVE_FALLBACK_GUIDANCE",
)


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

    Hard safety gates cannot be overridden by weighted subscores.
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
    if measurement_age_minutes < 0:
        subscores["freshness"] = 0.0
        hard_gates_triggered.append(
            f"IMPLAUSIBLE_TIMESTAMP: Negative measurement age ({measurement_age_minutes} min)."
        )
    elif measurement_age_minutes <= 15.0:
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
    if soil_adc_raw is not None and (soil_adc_raw < 0 or soil_adc_raw > 1023):
        plausible = False
        hard_gates_triggered.append(f"IMPLAUSIBLE_ADC: Soil ADC {soil_adc_raw} outside 10-bit [0, 1023].")
    elif soil_adc_raw is not None and (soil_adc_raw <= 5 or soil_adc_raw >= 1018):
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
        subscores["sensor_agreement"] = 0.75

    # 6. Forecast uncertainty
    subscores["forecast_confidence"] = round(max(0.0, min(1.0, 1.0 - max(0.0, forecast_uncertainty_pct) / 60.0)), 3)

    # 7. Crop and soil parameter completeness
    param_score = (0.5 if crop_params_complete else 0.0) + (0.5 if soil_params_complete else 0.0)
    subscores["parameter_completeness"] = param_score
    if param_score < 1.0:
        warnings.append("Incomplete crop or soil hydraulic parameters; using conservative sandy-loam defaults.")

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

    unsafe_prefixes = (
        "POTENTIAL_ADC_RAIL_FAULT",
        "IMPLAUSIBLE_",
        "CONFLICTING_SENSORS",
        "STALE_TELEMETRY_BLOCK",
    )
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
    awc_mm_per_m: float = DEFAULT_AWC_MM_PER_M,
    last_irrigation_liters: float | None = None,
    area_m2: float = 80.0,
    post_irrigation_delta_pct: float | None = None,
) -> dict[str, Any]:
    """
    B. Physics-guided feature engineering with explicit units, assumptions,
    and strict refusal to convert uncalibrated raw ADC into volumetric water content.
    """
    if dt_hours <= 0:
        raise ValueError("dt_hours must be positive")
    if root_depth_m <= 0 or awc_mm_per_m <= 0 or area_m2 <= 0:
        raise ValueError("root_depth_m, awc_mm_per_m, and area_m2 must be positive")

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
        diffs = np.diff(m) / dt_hours
        depletion_velocity = round(-float(diffs[-1]), 3)
        if np.max(np.abs(diffs)) > 25.0:
            anomalies.append("abrupt_moisture_step_spike")
    else:
        depletion_velocity = 0.0

    if len(m) >= 3:
        diffs = np.diff(m) / dt_hours
        trend_acceleration = round(-float(np.diff(diffs)[-1]) / dt_hours, 3)
    else:
        trend_acceleration = 0.0

    current_m = float(m[-1])
    deficit_pct = max(0.0, target_mid_pct - current_m)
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


def _simulate_single_policy(
    *,
    policy: str,
    hours: int,
    initial_moisture_pct: float,
    temps: list[float],
    rhs: list[float],
    area_m2: float,
    root_depth_m: float,
    awc_mm_per_m: float,
    drip_efficiency: float,
    kc: float,
    daily_water_budget_l: float | None,
    cost_per_l: float,
    target_min_pct: float,
    target_max_pct: float,
    evidence_state: str,
    vpd_multiplier: float = 1.0,
    robust_margin_pct: float = 0.0,
) -> dict[str, Any]:
    """Deterministic hourly root-zone water-balance simulation with exact mass conservation."""
    liters_per_pct = area_m2 * root_depth_m * (awc_mm_per_m / 100.0)
    m = float(initial_moisture_pct)
    initial_storage_l = m * liters_per_pct

    total_water_l = 0.0
    total_et_loss_l = 0.0
    drainage_overflow_l = 0.0
    stress_violation_hours = 0
    stress_severity_pct_hr = 0.0
    overwater_hours = 0
    irr_events = 0
    deficits: list[float] = []
    daily_used = 0.0
    max_daily_used = 0.0

    for h in range(hours):
        if h % 24 == 0:
            daily_used = 0.0
        vpd_raw = compute_vpd_kpa(temps[h], rhs[h])
        vpd = (vpd_raw if vpd_raw is not None else 1.2) * vpd_multiplier

        # Physical evapotranspiration depletion (% moisture/hr) with exact mass-balance tracking
        et_depletion_pct = 0.38 * kc * max(0.45, min(4.5, vpd / 1.1))
        actual_et_pct = min(m, et_depletion_pct)
        m -= actual_et_pct
        total_et_loss_l += actual_et_pct * liters_per_pct

        remaining_budget = float("inf") if daily_water_budget_l is None else max(0.0, daily_water_budget_l - daily_used)
        proposed_l = 0.0

        if policy == "fixed_schedule_constrained":
            if h % 12 == 6:
                proposed_l = 420.0
        elif policy in ("moisture_threshold_constrained", "unconstrained_threshold_reference"):
            if m < target_min_pct:
                proposed_l = max(0.0, (target_max_pct - m) * liters_per_pct / drip_efficiency)
        elif policy in ("terranexus_evidence_aware", "terranexus_robust_uncertainty_aware"):
            if evidence_state in ("UNSAFE_ACTION_BLOCKED", "INSUFFICIENT_EVIDENCE"):
                # Automated execution is blocked; conservative manual fallback is tracked separately
                # in the Safe Action Gateway so blocked automation is never confused with 0 L advice.
                proposed_l = 0.0
            else:
                # Predictive horizon replenishment targeting (target_min + band) without target_max overshoot.
                # Avoids unnecessary watering near end-of-horizon while strictly protecting crop floor.
                band_pct = 5.0 + robust_margin_pct
                trigger_pct = target_min_pct + (1.5 if robust_margin_pct > 0 else 0.5)
                if m < trigger_pct:
                    target_fill_pct = min(target_max_pct - 2.0, target_min_pct + band_pct)
                    proposed_l = max(0.0, (target_fill_pct - m) * liters_per_pct / drip_efficiency)

        applied_l = max(0.0, min(proposed_l, remaining_budget))
        if applied_l > 0.5:
            irr_events += 1
            total_water_l += applied_l
            daily_used += applied_l
            max_daily_used = max(max_daily_used, daily_used)
            effective_l = applied_l * drip_efficiency
            delta_m = effective_l / liters_per_pct
            if m + delta_m > 100.0:
                overflow_pct = (m + delta_m) - 100.0
                drainage_overflow_l += overflow_pct * liters_per_pct
                m = 100.0
            else:
                m += delta_m

        if m < CRITICAL_STRESS_FLOOR_PCT:
            stress_violation_hours += 1
            stress_severity_pct_hr += (CRITICAL_STRESS_FLOOR_PCT - m)
        if m > HYPOXIA_CEILING_PCT:
            overwater_hours += 1
        deficits.append(max(0.0, target_min_pct - m))

    terminal_storage_l = m * liters_per_pct
    effective_irr_l = total_water_l * drip_efficiency
    # Mass balance: initial + effective_irrigation - et_loss - drainage == terminal
    mass_balance_residual_l = abs(
        (initial_storage_l + effective_irr_l - total_et_loss_l - drainage_overflow_l) - terminal_storage_l
    )

    total_budget_capacity_l = (
        daily_water_budget_l * (hours / 24.0) if daily_water_budget_l is not None else None
    )

    return {
        "policy": policy,
        "budget_constrained": daily_water_budget_l is not None,
        "total_water_l": round(total_water_l, 1),
        "max_daily_water_used_l": round(max_daily_used, 1),
        "budget_utilization_pct": (
            round((total_water_l / total_budget_capacity_l) * 100.0, 1)
            if total_budget_capacity_l and total_budget_capacity_l > 0
            else None
        ),
        "mean_soil_deficit_pct": round(float(np.mean(deficits)), 2),
        "max_soil_deficit_pct": round(float(np.max(deficits)), 2),
        "terminal_soil_deficit_pct": round(max(0.0, target_min_pct - m), 2),
        "crop_stress_violation_hours": stress_violation_hours,
        "crop_stress_severity_pct_hr": round(stress_severity_pct_hr, 2),
        "overwatering_hypoxia_hours": overwater_hours,
        "irrigation_frequency_events": irr_events,
        "estimated_cost_aed": round(total_water_l * cost_per_l, 3),
        "final_moisture_pct": round(m, 1),
        "mass_balance_residual_l": round(mass_balance_residual_l, 6),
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
    awc_mm_per_m: float = DEFAULT_AWC_MM_PER_M,
    drip_efficiency: float = DEFAULT_DRIP_EFFICIENCY,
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
    C. Fair Constrained Counterfactual Irrigation Engine + Robust Uncertainty-Aware Extension.

    ALL competing strategies (`fixed_schedule_constrained`, `moisture_threshold_constrained`,
    `terranexus_evidence_aware`, `terranexus_robust_uncertainty_aware`) share IDENTICAL
    environmental conditions, soil/crop parameters, drip efficiency, and `daily_water_budget_l`.
    An unconstrained threshold baseline is reported separately as `unconstrained_reference`.
    """
    if hours <= 0 or area_m2 <= 0 or root_depth_m <= 0 or awc_mm_per_m <= 0:
        raise ValueError("Simulation geometry and horizon parameters must be positive")
    if not (0.1 <= drip_efficiency <= 1.0):
        raise ValueError("drip_efficiency must be in [0.1, 1.0]")
    if daily_water_budget_l < 0:
        raise ValueError("daily_water_budget_l must be non-negative")

    kc = STAGE_KC.get(growth_stage, 1.15)
    cost_per_l = (water_cost_aed_per_m3 + energy_kwh_per_m3 * electricity_aed_per_kwh) / 1000.0
    temps = temp_c_series or [29.0 + 5.0 * float(np.sin(2 * np.pi * (h % 24) / 24.0)) for h in range(hours)]
    rhs = rh_pct_series or [55.0 - 12.0 * float(np.sin(2 * np.pi * (h % 24) / 24.0)) for h in range(hours)]

    common = dict(
        hours=hours,
        initial_moisture_pct=initial_moisture_pct,
        temps=temps,
        rhs=rhs,
        area_m2=area_m2,
        root_depth_m=root_depth_m,
        awc_mm_per_m=awc_mm_per_m,
        drip_efficiency=drip_efficiency,
        kc=kc,
        cost_per_l=cost_per_l,
        target_min_pct=target_min_pct,
        target_max_pct=target_max_pct,
        evidence_state=evidence_state,
    )

    fixed_c = _simulate_single_policy(policy="fixed_schedule_constrained", daily_water_budget_l=daily_water_budget_l, **common)
    thresh_c = _simulate_single_policy(policy="moisture_threshold_constrained", daily_water_budget_l=daily_water_budget_l, **common)
    tn_c = _simulate_single_policy(policy="terranexus_evidence_aware", daily_water_budget_l=daily_water_budget_l, **common)
    tn_robust = _simulate_single_policy(
        policy="terranexus_robust_uncertainty_aware",
        daily_water_budget_l=daily_water_budget_l,
        robust_margin_pct=4.0,
        **common,
    )
    unconstrained_ref = _simulate_single_policy(
        policy="unconstrained_threshold_reference",
        daily_water_budget_l=None,
        **common,
    )

    # Deterministic robustness envelope across plausible uncertainty combinations
    # (VPD ±15%, AWC ±10%, efficiency ±5%)
    envelope_cases = [
        (0.85, 1.10, min(1.0, drip_efficiency + 0.05)),
        (1.00, 1.00, drip_efficiency),
        (1.15, 0.90, max(0.5, drip_efficiency - 0.05)),
        (1.15, 1.00, drip_efficiency),
        (1.00, 0.90, max(0.5, drip_efficiency - 0.05)),
    ]
    robust_zero_stress = 0
    tn_zero_stress = 0
    worst_robust_stress_hr = 0
    worst_tn_stress_hr = 0
    for v_mult, awc_mult, eff_val in envelope_cases:
        env_common = {**common, "awc_mm_per_m": awc_mm_per_m * awc_mult, "drip_efficiency": eff_val}
        r_sim = _simulate_single_policy(
            policy="terranexus_robust_uncertainty_aware",
            daily_water_budget_l=daily_water_budget_l,
            vpd_multiplier=v_mult,
            robust_margin_pct=4.0,
            **env_common,
        )
        t_sim = _simulate_single_policy(
            policy="terranexus_evidence_aware",
            daily_water_budget_l=daily_water_budget_l,
            vpd_multiplier=v_mult,
            **env_common,
        )
        if r_sim["crop_stress_violation_hours"] == 0:
            robust_zero_stress += 1
        if t_sim["crop_stress_violation_hours"] == 0:
            tn_zero_stress += 1
        worst_robust_stress_hr = max(worst_robust_stress_hr, r_sim["crop_stress_violation_hours"])
        worst_tn_stress_hr = max(worst_tn_stress_hr, t_sim["crop_stress_violation_hours"])

    tn_robust["robustness_zero_stress_rate_pct"] = round(robust_zero_stress / len(envelope_cases) * 100.0, 1)
    tn_robust["worst_case_envelope_stress_hr"] = worst_robust_stress_hr
    tn_c["robustness_zero_stress_rate_pct"] = round(tn_zero_stress / len(envelope_cases) * 100.0, 1)
    tn_c["worst_case_envelope_stress_hr"] = worst_tn_stress_hr

    sim_saving_vs_fixed_pct = (
        round((fixed_c["total_water_l"] - tn_c["total_water_l"]) / fixed_c["total_water_l"] * 100.0, 1)
        if fixed_c["total_water_l"] > 0
        else 0.0
    )
    sim_saving_vs_thresh_pct = (
        round((thresh_c["total_water_l"] - tn_c["total_water_l"]) / thresh_c["total_water_l"] * 100.0, 1)
        if thresh_c["total_water_l"] > 0
        else 0.0
    )

    return {
        "provenance": "SIMULATED_COUNTERFACTUAL_BENCHMARK (NOT MEASURED PHYSICAL FIELD SAVINGS)",
        "fairness_guarantee": (
            f"All constrained strategies evaluated under identical {hours}h environment, initial moisture "
            f"({initial_moisture_pct}%), AWC ({awc_mm_per_m} mm/m), drip efficiency ({drip_efficiency:.0%}), "
            f"Kc ({kc}), and daily water cap ({daily_water_budget_l} L/day)."
        ),
        "robustness_definition": {
            "evaluated_scenarios": len(envelope_cases),
            "denominator": len(envelope_cases),
            "scenarios": [
                {"name": "mild_envelope", "vpd_mult": 0.85, "awc_mult": 1.10, "drip_eff": round(min(1.0, drip_efficiency + 0.05), 2)},
                {"name": "nominal", "vpd_mult": 1.00, "awc_mult": 1.00, "drip_eff": round(drip_efficiency, 2)},
                {"name": "severe_combined", "vpd_mult": 1.15, "awc_mult": 0.90, "drip_eff": round(max(0.5, drip_efficiency - 0.05), 2)},
                {"name": "high_vpd_only", "vpd_mult": 1.15, "awc_mult": 1.00, "drip_eff": round(drip_efficiency, 2)},
                {"name": "low_awc_and_eff", "vpd_mult": 1.00, "awc_mult": 0.90, "drip_eff": round(max(0.5, drip_efficiency - 0.05), 2)},
            ],
            "parameter_ranges": "VPD ±15% (0.85x–1.15x), AWC ±10% (0.90x–1.10x), drip efficiency ±0.05",
            "feasibility_definition": f"Zero crop-stress hours (moisture >= {CRITICAL_STRESS_FLOOR_PCT}% over {hours}h) while obeying daily_water_budget_l ({daily_water_budget_l} L/day).",
            "interpretation_note": (
                "100% indicates zero-stress feasibility across these 5 evaluated uncertainty scenarios only, not universal "
                "real-world reliability. 0% under limited water indicates that the daily cap cannot prevent stress in any scenario."
            ),
        },
        "scenario_name": scenario_name,
        "evidence_state": evidence_state,
        "hours": hours,
        "daily_water_budget_l": daily_water_budget_l,
        "constrained_strategies": {
            "fixed_schedule_constrained": fixed_c,
            "moisture_threshold_constrained": thresh_c,
            "terranexus_evidence_aware": tn_c,
            "terranexus_robust_uncertainty_aware": tn_robust,
        },
        "unconstrained_reference": {
            "moisture_threshold_unconstrained": unconstrained_ref,
            "note": "Reported separately for physical demand reference; NOT part of the fair budget-constrained comparison.",
        },
        "simulated_water_delta_vs_fixed_pct": sim_saving_vs_fixed_pct,
        "simulated_water_delta_vs_threshold_pct": sim_saving_vs_thresh_pct,
        "equations": {
            "et_depletion_pct_per_hr": "0.38 * Kc * clamp(VPD / 1.1, 0.45, 4.5)",
            "liters_per_pct": "area_m2 * root_depth_m * (awc_mm_per_m / 100)",
            "mass_balance": "S_final = S_init + (L_applied * drip_efficiency) - L_ET - L_drainage",
            "stress_definition": f"moisture < {CRITICAL_STRESS_FLOOR_PCT}% (duration in hr; severity in %-hr below floor)",
        },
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
    D. Sensitivity-Based Measurement Prioritization Engine.

    Explicitly classified as sensitivity-based measurement prioritization (one-at-a-time
    perturbation swing ΔL in liters over a 12-hour horizon), NOT a formally validated
    Bayesian Expected Value of Perfect Information (EVPI) model.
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
    m_lo_in = max(5.0, current_moisture_pct - m_delta)
    m_hi_in = min(95.0, current_moisture_pct + m_delta)
    m_low = compute_zone_demand_liters(
        current_moisture_pct=m_lo_in, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=root_depth_m, growth_stage=growth_stage,
        vpd_kpa=vpd_kpa, horizon_hours=12.0,
    )["demand_liters"]
    m_high = compute_zone_demand_liters(
        current_moisture_pct=m_hi_in, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=root_depth_m, growth_stage=growth_stage,
        vpd_kpa=vpd_kpa, horizon_hours=12.0,
    )["demand_liters"]
    factors.append({
        "measurement": "Two-point soil moisture calibration" if not calibrated else "Secondary soil probe redundancy",
        "measurement_ar": "معايرة حساس رطوبة التربة بنقطتين" if not calibrated else "حساس رطوبة تربة إضافي للتحقق",
        "allocation_swing_l": round(abs(m_low - m_high), 1),
        "unit": "L / 12h horizon",
        "parameter_range": f"{m_lo_in:.1f}% to {m_hi_in:.1f}% (±{m_delta:.0f}% soil moisture uncertainty)",
        "why_it_matters": "Directly shifts estimated root-zone deficit across 44.8 L per 1% soil moisture (80 m² × 0.4 m root depth).",
        "feasibility": "High (15 min via LAUNCH_CALIBRATION_WIZARD.bat, 0 AED)" if not calibrated else "Medium (~18 AED probe)",
    })

    # 2. Soil capacity / root depth uncertainty (±25%)
    r_lo_in, r_hi_in = round(root_depth_m * 0.75, 2), round(root_depth_m * 1.25, 2)
    r_low = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=r_lo_in, growth_stage=growth_stage,
        vpd_kpa=vpd_kpa, horizon_hours=12.0,
    )["demand_liters"]
    r_high = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=r_hi_in, growth_stage=growth_stage,
        vpd_kpa=vpd_kpa, horizon_hours=12.0,
    )["demand_liters"]
    factors.append({
        "measurement": "Site soil texture & root-zone depth measurement",
        "measurement_ar": "قياس قوام التربة وعمق الجذور الفعلي",
        "allocation_swing_l": round(abs(r_high - r_low), 1),
        "unit": "L / 12h horizon",
        "parameter_range": f"{r_lo_in} m to {r_hi_in} m effective root depth (±25%)",
        "why_it_matters": "Scales total water storage capacity (liters per 1% moisture) linearly with root-zone volume.",
        "feasibility": "Medium (manual soil jar & root check, 0 AED)",
    })

    # 3. Crop coefficient Kc / growth stage uncertainty
    kc_stages = ["vegetative", "fruiting"] if growth_stage != "vegetative" else ["seedling", "fruiting"]
    kc_vals = [
        compute_zone_demand_liters(
            current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
            area_m2=area_m2, root_depth_m=root_depth_m, growth_stage=st,
            vpd_kpa=vpd_kpa, horizon_hours=12.0,
        )["demand_liters"]
        for st in kc_stages
    ]
    factors.append({
        "measurement": "Verified crop growth stage (FAO-56 Kc)",
        "measurement_ar": "تأكيد مرحلة نمو المحصول (معامل Kc)",
        "allocation_swing_l": round(abs(kc_vals[0] - kc_vals[1]), 1),
        "unit": "L / 12h horizon",
        "parameter_range": f"Kc={STAGE_KC[kc_stages[0]]:.2f} ({kc_stages[0]}) vs Kc={STAGE_KC[kc_stages[1]]:.2f} ({kc_stages[1]})",
        "why_it_matters": "Changes both evapotranspiration drying speed and FAO-56 crop water multiplier.",
        "feasibility": "High (visual farmer entry, 0 AED)",
    })

    # 4. Weather / VPD uncertainty (±35%)
    v_lo_in, v_hi_in = round(max(0.3, vpd_kpa * 0.65), 2), round(vpd_kpa * 1.35, 2)
    v_low = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=root_depth_m, growth_stage=growth_stage,
        vpd_kpa=v_lo_in, horizon_hours=12.0,
    )["demand_liters"]
    v_high = compute_zone_demand_liters(
        current_moisture_pct=current_moisture_pct, target_min_pct=45.0, target_max_pct=70.0,
        area_m2=area_m2, root_depth_m=root_depth_m, growth_stage=growth_stage,
        vpd_kpa=v_hi_in, horizon_hours=12.0,
    )["demand_liters"]
    factors.append({
        "measurement": "Calibrated air temp/RH (SHT31) & VPD logging",
        "measurement_ar": "حساس حرارة ورطوبة معاير (SHT31) لحساب VPD",
        "allocation_swing_l": round(abs(v_high - v_low), 1),
        "unit": "L / 12h horizon",
        "parameter_range": f"VPD {v_lo_in} kPa to {v_hi_in} kPa (±35%)",
        "why_it_matters": "Drives atmospheric evaporative demand forecast across the 12-hour horizon.",
        "feasibility": "High (~30 AED SHT31 sensor upgrade)",
    })

    # 5. Irrigation delivery efficiency / drip flow rate (0.75 vs 0.95)
    eff_swing = round(abs((base / 0.75) - (base / 0.95)), 1) if base > 0 else 0.0
    factors.append({
        "measurement": "Drip emitter flow-rate / catch-can uniformity check",
        "measurement_ar": "قياس معدل تدفق النقاطات وكفاءة التوزيع",
        "allocation_swing_l": eff_swing,
        "unit": "L / 12h horizon",
        "parameter_range": "75% to 95% drip delivery efficiency",
        "why_it_matters": "Determines gross pumped liters needed to deliver target net root-zone moisture.",
        "feasibility": "High (graduated cylinder catch-can test, 0 AED)",
    })

    ranked = sorted(factors, key=lambda x: x["allocation_swing_l"], reverse=True)
    for idx, item in enumerate(ranked, start=1):
        item["priority_rank"] = idx

    return {
        "method": "sensitivity_based_measurement_prioritization",
        "swing_definition": "full_range_span (|demand_at_upper_bound - demand_at_lower_bound|; half-range is swing / 2)",
        "method_disclaimer": (
            "Sensitivity-based measurement prioritization using one-at-a-time parameter perturbations (full-range ΔL span "
            "over 12h for an 80 m² × 0.4 m fruiting tomato reference zone). Not a formally validated Bayesian EVPI calculation."
        ),
        "baseline_demand_l": base,
        "assumptions": {
            "area_m2": area_m2,
            "root_depth_m": root_depth_m,
            "horizon_hours": 12.0,
            "awc_mm_per_m": DEFAULT_AWC_MM_PER_M,
        },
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
    zone_area_m2: float | None = None,
    fallback_depth_mm: float = 2.25,
) -> dict[str, Any]:
    """
    E. Six-State Agricultural Safe Action Gateway.

    CRITICAL SAFETY INVARIANTS:
    1. Blocking an unsafe automated action MUST NEVER be interpreted as recommending
       zero irrigation.
    2. A fixed fallback volume (e.g., 180 L = 2.25 mm on an 80 m² reference zone) is
       NEVER presented as universally safe. When verified zone area is unavailable,
       `interim_protective_pulse_l` is `None` and qualified manual inspection guidance
       is returned instead of an unsupported volume.
    3. Human operator approval alone does NOT establish agricultural safety; evidence
       and physical limit gates must pass first.
    """
    block_reasons: list[str] = []
    remaining_budget = max(0.0, daily_water_limit_l - already_used_today_l)
    if zone_area_m2 is not None and zone_area_m2 > 0 and remaining_budget > 0:
        safe_fallback_l: float | None = round(min(zone_area_m2 * fallback_depth_mm, remaining_budget), 1)
        fallback_scope = (
            f"REFERENCE_SCENARIO_ONLY ({zone_area_m2:.0f} m² zone × {fallback_depth_mm:.2f} mm gross protective depth, "
            f"bounded by {remaining_budget:.1f} L remaining cap; NOT a universal volume recommendation)"
        )
    else:
        safe_fallback_l = None
        fallback_scope = (
            "NO_FIXED_VOLUME_PRESCRIBED (verified zone area / emitter capacity unavailable; "
            "perform physical soil inspection and follow verified local manual schedule)"
        )

    if proposed_liters < 0:
        block_reasons.append("Proposed irrigation volume cannot be negative.")
    if (already_used_today_l + max(0.0, proposed_liters)) > daily_water_limit_l:
        block_reasons.append(
            f"Exceeds daily water budget ({already_used_today_l + proposed_liters:.1f} L > {daily_water_limit_l:.1f} L)."
        )
    if current_moisture_pct is not None and current_moisture_pct > HYPOXIA_CEILING_PCT and proposed_liters > 0:
        block_reasons.append(
            f"Crop safety block: soil moisture ({current_moisture_pct:.1f}%) exceeds hypoxia ceiling ({HYPOXIA_CEILING_PCT}%)."
        )

    # Case 1: Sensor fault, staleness, or conflict -> Automated Execution Blocked + Manual Inspection + Conservative Fallback
    if evidence_state == "UNSAFE_ACTION_BLOCKED":
        block_reasons.insert(0, "Automated execution blocked: sensor data is stale, faulty, or conflicting.")
        vol_en = (
            f"For this {zone_area_m2:.0f} m² reference zone only, if topsoil feels dry before sensors are restored, "
            f"apply a conservative manual check pulse of up to {safe_fallback_l} L ({fallback_depth_mm:.2f} mm gross, within daily cap) and re-check within 6 hours."
            if safe_fallback_l is not None
            else "Without verified zone area and emitter capacity, follow the farm's verified local manual watering schedule after physical soil inspection."
        )
        vol_ar = (
            f"لهذه المنطقة المرجعية ({zone_area_m2:.0f} م²) فقط، إذا كانت التربة جافة قبل إصلاح الحساس يمكن تطبيق دفعة يدوية احترازية حتى {safe_fallback_l} لتر ضمن الحد اليومي وإعادة الفحص خلال 6 ساعات."
            if safe_fallback_l is not None
            else "مع عدم توفر مساحة المنطقة الموثقة ومعدل التدفق، اتبع جدول الري اليدوي المعتمد في المزرعة بعد فحص التربة."
        )
        return {
            "decision_state": "MANUAL_INSPECTION_REQUIRED",
            "active_safety_states": [
                "AUTOMATED_EXECUTION_BLOCKED",
                "MANUAL_INSPECTION_REQUIRED",
                "CONSERVATIVE_FALLBACK_GUIDANCE",
            ],
            "automated_execution_allowed": False,
            "action_allowed": False,
            "zero_irrigation_recommended": False,
            "physical_actuation_claimed": False,
            "universally_safe_fallback_claimed": False,
            "block_reasons": block_reasons,
            "manual_instruction_en": "Manual field inspection required. Automated irrigation remains blocked even if operator approval is checked.",
            "manual_instruction_ar": "مطلوب فحص ميداني يدوي. يبقى الري الآلي محجوباً حتى مع تفعيل موافقة المشغّل.",
            "conservative_fallback_guidance": {
                "recommended_manual_check_first": True,
                "interim_protective_pulse_l": safe_fallback_l,
                "fallback_scope": fallback_scope,
                "note": vol_en,
                "guidance_en": f"Do NOT assume zero water is needed. Physically check topsoil feel (5 cm depth) and sensor wiring. {vol_en}",
                "guidance_ar": f"لا تفترض أن المحصول لا يحتاج للماء. افحص رطوبة التربة يدوياً على عمق 5 سم وتوصيلات الحساسات. {vol_ar}",
            },
        }

    # Case 2: Uncalibrated or missing sensor -> Insufficient Evidence + Conservative Fallback
    if evidence_state == "INSUFFICIENT_EVIDENCE":
        block_reasons.insert(0, "Insufficient calibrated evidence for automated or precision volume prescription.")
        vol_en = (
            f"For this {zone_area_m2:.0f} m² reference zone only, maintain the farmer's verified manual schedule or apply up to "
            f"{safe_fallback_l} L ({fallback_depth_mm:.2f} mm gross) only if topsoil is physically dry."
            if safe_fallback_l is not None
            else "Maintain the farmer's verified local manual schedule after checking topsoil moisture by hand — no fixed volume is prescribed without verified zone parameters."
        )
        vol_ar = (
            f"لهذه المنطقة المرجعية ({zone_area_m2:.0f} م²) فقط، حافظ على جدول الري اليدوي أو استخدم حتى {safe_fallback_l} لتر فقط عند جفاف التربة السطحية."
            if safe_fallback_l is not None
            else "حافظ على جدول الري اليدوي المعتمد بعد فحص التربة باليد — لا تُوصف كمية ثابتة دون التحقق من مساحة المنطقة."
        )
        return {
            "decision_state": "INSUFFICIENT_EVIDENCE",
            "active_safety_states": [
                "INSUFFICIENT_EVIDENCE",
                "AUTOMATED_EXECUTION_BLOCKED",
                "CONSERVATIVE_FALLBACK_GUIDANCE",
            ],
            "automated_execution_allowed": False,
            "action_allowed": False,
            "zero_irrigation_recommended": False,
            "physical_actuation_claimed": False,
            "universally_safe_fallback_claimed": False,
            "block_reasons": block_reasons,
            "manual_instruction_en": "Complete two-point soil calibration before enabling precision recommendations. Operator approval cannot override insufficient evidence.",
            "manual_instruction_ar": "أكمل معايرة حساس التربة بنقطتين قبل تفعيل التوصيات الدقيقة. لا يمكن لموافقة المشغّل تجاوز نقص الأدلة.",
            "conservative_fallback_guidance": {
                "recommended_manual_check_first": True,
                "interim_protective_pulse_l": safe_fallback_l,
                "fallback_scope": fallback_scope,
                "note": vol_en,
                "guidance_en": f"Complete two-point soil calibration (LAUNCH_CALIBRATION_WIZARD.bat). {vol_en}",
                "guidance_ar": f"أكمل معايرة حساس التربة بنقطتين عبر معالج المعايرة. {vol_ar}",
            },
        }

    # Case 3: Hard budget / hypoxia / negative-volume violation
    if block_reasons:
        is_hypoxia = any("hypoxia" in r.lower() for r in block_reasons)
        return {
            "decision_state": "AUTOMATED_EXECUTION_BLOCKED",
            "active_safety_states": ["AUTOMATED_EXECUTION_BLOCKED", "MANUAL_INSPECTION_REQUIRED"],
            "automated_execution_allowed": False,
            "action_allowed": False,
            "zero_irrigation_recommended": is_hypoxia,
            "physical_actuation_claimed": False,
            "universally_safe_fallback_claimed": False,
            "block_reasons": block_reasons,
            "manual_instruction_en": "Pause irrigation to prevent root hypoxia." if is_hypoxia else f"Adjust proposal within remaining daily cap ({remaining_budget:.1f} L).",
            "manual_instruction_ar": "أوقف الري مؤقتاً لتجنب اختناق الجذور." if is_hypoxia else f"عدّل الكمية لتبقى ضمن المتبقي من الميزانية اليومية ({remaining_budget:.1f} لتر).",
            "conservative_fallback_guidance": {
                "recommended_manual_check_first": True,
                "interim_protective_pulse_l": 0.0 if is_hypoxia else safe_fallback_l,
                "fallback_scope": "HYPOXIA_PAUSE" if is_hypoxia else fallback_scope,
                "note": "Pause irrigation to prevent root hypoxia." if is_hypoxia else f"Adjust proposal within remaining daily cap ({remaining_budget:.1f} L).",
                "guidance_en": (
                    "Pause irrigation to prevent root hypoxia." if is_hypoxia
                    else f"Adjust proposal to remain within remaining daily cap ({remaining_budget:.1f} L)."
                ),
                "guidance_ar": (
                    "أوقف الري مؤقتًا لتجنب اختناق الجذور." if is_hypoxia
                    else f"عدّل الكمية المقترحة لتبقى ضمن المتبقي من الميزانية اليومية ({remaining_budget:.1f} لتر)."
                ),
            },
        }

    # Case 4: Sufficient evidence, safe limits, awaiting explicit human approval
    if not human_approved:
        return {
            "decision_state": "SAFE_RECOMMENDATION",
            "active_safety_states": ["SAFE_RECOMMENDATION"],
            "automated_execution_allowed": False,
            "action_allowed": False,
            "zero_irrigation_recommended": proposed_liters == 0,
            "physical_actuation_claimed": False,
            "proposed_liters": round(proposed_liters, 1),
            "block_reasons": ["Mandatory human operator approval required before execution."],
            "manual_instruction_en": f"Evidence and physical limits verified. Review {round(proposed_liters, 1)} L proposal and confirm human approval before manual application.",
            "manual_instruction_ar": f"تم التحقق من الأدلة والحدود الفيزيائية. راجع مقترح {round(proposed_liters, 1)} لتر وأكد موافقة المشغّل قبل التطبيق اليدوي.",
            "conservative_fallback_guidance": None,
        }

    # Case 5: Human approved, no verified physical actuator -> Human-Approved Manual Plan
    if not actuator_hardware_verified:
        return {
            "decision_state": "HUMAN_APPROVED_MANUAL_PLAN",
            "active_safety_states": ["HUMAN_APPROVED_MANUAL_PLAN"],
            "automated_execution_allowed": False,
            "action_allowed": True,
            "zero_irrigation_recommended": proposed_liters == 0,
            "physical_actuation_claimed": False,
            "approved_liters": round(proposed_liters, 1),
            "note": "Approved for manual farmer execution; no physical valve actuator hardware verified.",
            "manual_instruction_en": f"Human-approved manual irrigation plan ({round(proposed_liters, 1)} L). No physical pump or valve actuation is triggered by this software.",
            "manual_instruction_ar": f"خطة ري يدوية معتمدة من المشغّل ({round(proposed_liters, 1)} لتر). لا يقوم هذا البرنامج بتشغيل أي مضخة أو صمام فعلي.",
            "conservative_fallback_guidance": None,
        }

    # Case 6: Human approved + verified hardware actuator
    return {
        "decision_state": "HUMAN_APPROVED_MANUAL_PLAN",
        "active_safety_states": ["HUMAN_APPROVED_MANUAL_PLAN"],
        "automated_execution_allowed": True,
        "action_allowed": True,
        "zero_irrigation_recommended": proposed_liters == 0,
        "physical_actuation_claimed": True,
        "approved_liters": round(proposed_liters, 1),
        "manual_instruction_en": f"Approved for verified hardware actuator ({round(proposed_liters, 1)} L).",
        "manual_instruction_ar": f"معتمد للتشغيل عبر مشغّل عتادي موثّق ({round(proposed_liters, 1)} لتر).",
        "conservative_fallback_guidance": None,
    }
