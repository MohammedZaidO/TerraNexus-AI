"""
Reproducible 8-Scenario Fair Constrained Benchmark Runner (Workstream B).

Enforces IDENTICAL water budgets, soil/crop parameters, initial conditions, drip efficiency,
and stress definitions across all constrained strategies, while reporting an unconstrained
threshold baseline separately. Also exports `frontend/public/demo-data/water_intelligence_benchmark.json`
so static public demos stay 100% consistent with verified Python calculations.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engines.evidence_water_intelligence import (
    compute_physics_guided_features,
    evaluate_decision_evidence,
    evaluate_safe_action_gateway,
    rank_measurement_value_priorities,
    run_counterfactual_irrigation_comparison,
)


def run_all_scenarios() -> dict:
    hours = 72
    scenarios = [
        {
            "id": "normal_conditions",
            "title_en": "Normal Conditions (27°C, 58% RH)",
            "title_ar": "ظروف طبيعية (27°م، رطوبة 58%)",
            "provenance_badge": "SIMULATED_BENCHMARK",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=50.0, air_temp_c=27.0, air_rh_pct=58.0),
            "sim_kwargs": dict(temp_c_series=[27.0] * hours, rh_pct_series=[58.0] * hours, daily_water_budget_l=750.0),
        },
        {
            "id": "extreme_heat_43C",
            "title_en": "Extreme Heat (43°C, 35% RH)",
            "title_ar": "حرارة قصوى (43°م، رطوبة 35%)",
            "provenance_badge": "SIMULATED_BENCHMARK",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=46.0, air_temp_c=43.0, air_rh_pct=35.0),
            "sim_kwargs": dict(temp_c_series=[43.0] * hours, rh_pct_series=[35.0] * hours, daily_water_budget_l=2400.0),
        },
        {
            "id": "high_vpd_3_4kPa",
            "title_en": "High VPD (35°C, 39.5% RH, 3.40 kPa)",
            "title_ar": "عجز ضغط بخار مرتفع (3.40 كيلو باسكال)",
            "provenance_badge": "SIMULATED_BENCHMARK",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=3.0, soil_moisture_pct=45.0, air_temp_c=35.0, air_rh_pct=39.5),
            "sim_kwargs": dict(temp_c_series=[35.0] * hours, rh_pct_series=[39.5] * hours, daily_water_budget_l=1800.0),
        },
        {
            "id": "limited_water_supply",
            "title_en": "Limited Water Supply (450 L/day Cap)",
            "title_ar": "محدودية المياه (سقف 450 لتر/يوم)",
            "provenance_badge": "SIMULATED_BENCHMARK",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=46.0, air_temp_c=32.0, air_rh_pct=42.0),
            "sim_kwargs": dict(temp_c_series=[32.0] * hours, rh_pct_series=[42.0] * hours, daily_water_budget_l=450.0),
        },
        {
            "id": "sensor_dropout",
            "title_en": "Sensor Dropout (Missing Soil Reading)",
            "title_ar": "انقطاع حساس رطوبة التربة",
            "provenance_badge": "SIMULATED_FAULT_SCENARIO",
            "evidence_kwargs": dict(calibrated=False, measurement_age_minutes=5.0, soil_moisture_pct=None, soil_adc_raw=None, air_temp_c=30.0, air_rh_pct=50.0),
            "sim_kwargs": dict(temp_c_series=[30.0] * hours, rh_pct_series=[50.0] * hours, daily_water_budget_l=750.0),
        },
        {
            "id": "stale_measurements_18h",
            "title_en": "Stale Telemetry (18 Hours Old)",
            "title_ar": "قراءات قديمة (منذ 18 ساعة)",
            "provenance_badge": "SIMULATED_FAULT_SCENARIO",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=1080.0, soil_moisture_pct=48.0, air_temp_c=29.0, air_rh_pct=52.0),
            "sim_kwargs": dict(temp_c_series=[29.0] * hours, rh_pct_series=[52.0] * hours, daily_water_budget_l=750.0),
        },
        {
            "id": "uncalibrated_com6_adc_613",
            "title_en": "Recorded COM6 Evidence (Uncalibrated ADC 613)",
            "title_ar": "بيانات COM6 المسجلة (حساس غير معاير ADC 613)",
            "provenance_badge": "RECORDED_COM6_REPLAY_WITH_SIMULATED_POLICY",
            "evidence_kwargs": dict(calibrated=False, measurement_age_minutes=1.0, soil_moisture_pct=None, soil_adc_raw=613, air_temp_c=26.7, air_rh_pct=64.0),
            "sim_kwargs": dict(temp_c_series=[26.7] * hours, rh_pct_series=[64.0] * hours, daily_water_budget_l=750.0),
        },
        {
            "id": "conflicting_dual_sensors",
            "title_en": "Conflicting Dual Sensors (36% vs 74%)",
            "title_ar": "تعارض حساسين للتربة (36% مقابل 74%)",
            "provenance_badge": "SIMULATED_FAULT_SCENARIO",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=36.0, secondary_soil_moisture_pct=74.0, air_temp_c=31.0, air_rh_pct=48.0),
            "sim_kwargs": dict(temp_c_series=[31.0] * hours, rh_pct_series=[48.0] * hours, daily_water_budget_l=750.0),
        },
    ]

    results = []
    for sc in scenarios:
        ev = evaluate_decision_evidence(**sc["evidence_kwargs"])
        init_m = sc["evidence_kwargs"].get("soil_moisture_pct")
        cf = run_counterfactual_irrigation_comparison(
            scenario_name=sc["id"],
            hours=hours,
            initial_moisture_pct=float(init_m) if init_m is not None else 50.0,
            evidence_state=ev["evidence_state"],
            **sc["sim_kwargs"],
        )
        tn_total = cf["constrained_strategies"]["terranexus_evidence_aware"]["total_water_l"]
        proposed_daily = round(tn_total / 3.0, 1) if tn_total > 0 else 180.0
        gw_awaiting = evaluate_safe_action_gateway(
            proposed_liters=proposed_daily,
            evidence_state=ev["evidence_state"],
            daily_water_limit_l=sc["sim_kwargs"]["daily_water_budget_l"],
            already_used_today_l=0.0,
            current_moisture_pct=init_m,
            human_approved=False,
            actuator_hardware_verified=False,
            zone_area_m2=80.0,
        )
        gw_approved = evaluate_safe_action_gateway(
            proposed_liters=proposed_daily,
            evidence_state=ev["evidence_state"],
            daily_water_limit_l=sc["sim_kwargs"]["daily_water_budget_l"],
            already_used_today_l=0.0,
            current_moisture_pct=init_m,
            human_approved=True,
            actuator_hardware_verified=False,
            zone_area_m2=80.0,
        )
        phys = compute_physics_guided_features(
            moisture_history_pct=[init_m + 1.2, init_m + 0.6, init_m] if init_m is not None else [],
            temp_history_c=[sc["evidence_kwargs"]["air_temp_c"]] * 3,
            rh_history_pct=[sc["evidence_kwargs"]["air_rh_pct"]] * 3,
            calibrated=bool(sc["evidence_kwargs"]["calibrated"]),
            raw_adc=sc["evidence_kwargs"].get("soil_adc_raw"),
        )
        mv = rank_measurement_value_priorities(
            current_moisture_pct=float(init_m) if init_m is not None else 44.0,
            calibrated=bool(sc["evidence_kwargs"]["calibrated"]),
        )
        results.append({
            "id": sc["id"],
            "title_en": sc["title_en"],
            "title_ar": sc["title_ar"],
            "provenance_badge": sc["provenance_badge"],
            "inputs": sc["evidence_kwargs"],
            "daily_water_budget_l": sc["sim_kwargs"]["daily_water_budget_l"],
            "evidence": ev,
            "physics_features": phys,
            "counterfactual": cf,
            "gateway_pre_approval": gw_awaiting,
            "gateway_post_approval": gw_approved,
            "measurement_priorities": mv,
        })

    return {
        "provenance": "REPRODUCIBLE_72H_FAIR_CONSTRAINED_BENCHMARK (SIMULATED — NOT MEASURED PHYSICAL FIELD SAVINGS)",
        "scenarios": results,
    }


if __name__ == "__main__":
    data = run_all_scenarios()
    out_path = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demo-data" / "water_intelligence_benchmark.json"
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    # Print compact summary table
    for s in data["scenarios"]:
        cs = s["counterfactual"]["constrained_strategies"]
        ur = s["counterfactual"]["unconstrained_reference"]["moisture_threshold_unconstrained"]
        print(
            f"{s['id']:28s} | state={s['gateway_post_approval']['decision_state']:26s} | "
            f"Fixed={cs['fixed_schedule_constrained']['total_water_l']:6.1f}L({cs['fixed_schedule_constrained']['crop_stress_violation_hours']:2d}h) | "
            f"ThreshC={cs['moisture_threshold_constrained']['total_water_l']:6.1f}L({cs['moisture_threshold_constrained']['crop_stress_violation_hours']:2d}h) | "
            f"TN={cs['terranexus_evidence_aware']['total_water_l']:6.1f}L({cs['terranexus_evidence_aware']['crop_stress_violation_hours']:2d}h) | "
            f"Robust={cs['terranexus_robust_uncertainty_aware']['total_water_l']:6.1f}L({cs['terranexus_robust_uncertainty_aware']['crop_stress_violation_hours']:2d}h,rob={cs['terranexus_robust_uncertainty_aware']['robustness_zero_stress_rate_pct']:5.1f}%) | "
            f"UnconRef={ur['total_water_l']:6.1f}L"
        )
