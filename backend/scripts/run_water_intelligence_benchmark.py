"""
Reproducible 8-Scenario Environmental Impact Simulation Benchmark (Workstream B).

Executes identical 72-hour hourly scenarios comparing Fixed Schedule, Moisture Threshold,
and TerraNexus Evidence-Aware Water Intelligence across all 8 required stress/fault conditions.
Outputs clearly labeled simulated benchmark JSON and summary table.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engines.evidence_water_intelligence import (
    evaluate_decision_evidence,
    evaluate_safe_action_gateway,
    rank_measurement_value_priorities,
    run_counterfactual_irrigation_comparison,
)


def run_all_scenarios() -> dict:
    hours = 72
    scenarios = [
        {
            "name": "1_normal_conditions",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=50.0, air_temp_c=27.0, air_rh_pct=58.0),
            "sim_kwargs": dict(temp_c_series=[27.0] * hours, rh_pct_series=[58.0] * hours, daily_water_budget_l=750.0),
        },
        {
            "name": "2_extreme_heat_43C",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=46.0, air_temp_c=43.0, air_rh_pct=35.0),
            "sim_kwargs": dict(temp_c_series=[43.0] * hours, rh_pct_series=[35.0] * hours, daily_water_budget_l=1400.0),
        },
        {
            "name": "3_high_vpd_3.4kPa",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=3.0, soil_moisture_pct=45.0, air_temp_c=38.0, air_rh_pct=22.0),
            "sim_kwargs": dict(temp_c_series=[38.0] * hours, rh_pct_series=[22.0] * hours, daily_water_budget_l=1400.0),
        },
        {
            "name": "4_limited_water_supply",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=46.0, air_temp_c=32.0, air_rh_pct=42.0),
            "sim_kwargs": dict(temp_c_series=[32.0] * hours, rh_pct_series=[42.0] * hours, daily_water_budget_l=450.0),
        },
        {
            "name": "5_sensor_dropout",
            "evidence_kwargs": dict(calibrated=False, measurement_age_minutes=5.0, soil_moisture_pct=None, soil_adc_raw=None, air_temp_c=30.0, air_rh_pct=50.0),
            "sim_kwargs": dict(temp_c_series=[30.0] * hours, rh_pct_series=[50.0] * hours, daily_water_budget_l=450.0),
        },
        {
            "name": "6_stale_measurements_18h",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=1080.0, soil_moisture_pct=48.0, air_temp_c=29.0, air_rh_pct=52.0),
            "sim_kwargs": dict(temp_c_series=[29.0] * hours, rh_pct_series=[52.0] * hours, daily_water_budget_l=450.0),
        },
        {
            "name": "7_uncalibrated_com6_adc_613",
            "evidence_kwargs": dict(calibrated=False, measurement_age_minutes=1.0, soil_moisture_pct=None, soil_adc_raw=613, air_temp_c=26.7, air_rh_pct=64.0),
            "sim_kwargs": dict(temp_c_series=[26.7] * hours, rh_pct_series=[64.0] * hours, daily_water_budget_l=450.0),
        },
        {
            "name": "8_conflicting_dual_sensors",
            "evidence_kwargs": dict(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=36.0, secondary_soil_moisture_pct=74.0, air_temp_c=31.0, air_rh_pct=48.0),
            "sim_kwargs": dict(temp_c_series=[31.0] * hours, rh_pct_series=[48.0] * hours, daily_water_budget_l=450.0),
        },
    ]

    results = []
    for sc in scenarios:
        ev = evaluate_decision_evidence(**sc["evidence_kwargs"])
        init_m = sc["evidence_kwargs"].get("soil_moisture_pct")
        cf = run_counterfactual_irrigation_comparison(
            scenario_name=sc["name"],
            hours=hours,
            initial_moisture_pct=float(init_m) if init_m is not None else 52.0,
            evidence_state=ev["evidence_state"],
            **sc["sim_kwargs"],
        )
        gw = evaluate_safe_action_gateway(
            proposed_liters=100.0,
            evidence_state=ev["evidence_state"],
            daily_water_limit_l=sc["sim_kwargs"]["daily_water_budget_l"],
            already_used_today_l=0.0,
            current_moisture_pct=sc["evidence_kwargs"]["soil_moisture_pct"],
            human_approved=True,
            actuator_hardware_verified=False,
        )
        results.append({
            "scenario": sc["name"],
            "evidence_score": ev["evidence_score"],
            "evidence_state": ev["evidence_state"],
            "hard_gates": ev["hard_gates_triggered"],
            "gateway_mode": gw["execution_mode"],
            "fixed_l": cf["strategies"]["fixed_schedule"]["total_water_l"],
            "threshold_l": cf["strategies"]["moisture_threshold"]["total_water_l"],
            "terranexus_l": cf["strategies"]["terranexus_evidence_aware"]["total_water_l"],
            "fixed_stress_hr": cf["strategies"]["fixed_schedule"]["crop_stress_violation_hours"],
            "threshold_stress_hr": cf["strategies"]["moisture_threshold"]["crop_stress_violation_hours"],
            "terranexus_stress_hr": cf["strategies"]["terranexus_evidence_aware"]["crop_stress_violation_hours"],
            "sim_delta_vs_fixed_pct": cf["simulated_water_delta_vs_fixed_pct"],
            "sim_delta_vs_threshold_pct": cf["simulated_water_delta_vs_threshold_pct"],
            "terranexus_cost_aed": cf["strategies"]["terranexus_evidence_aware"]["estimated_cost_aed"],
        })

    mv_uncal = rank_measurement_value_priorities(current_moisture_pct=44.0, calibrated=False)
    return {
        "provenance": "REPRODUCIBLE_72H_SIMULATED_BENCHMARK (NOT MEASURED PHYSICAL FIELD SAVINGS)",
        "scenarios": results,
        "measurement_value_uncalibrated_top3": mv_uncal["priorities"][:3],
    }


if __name__ == "__main__":
    print(json.dumps(run_all_scenarios(), indent=2))
