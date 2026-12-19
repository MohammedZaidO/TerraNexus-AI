"""Unit tests for Experimental Evidence-Aware Water Intelligence (Workstream B)."""

from app.engines.evidence_water_intelligence import (
    compute_physics_guided_features,
    evaluate_decision_evidence,
    evaluate_safe_action_gateway,
    rank_measurement_value_priorities,
    run_counterfactual_irrigation_comparison,
)


def test_decision_evidence_hard_gates_uncalibrated_adc_613():
    res = evaluate_decision_evidence(
        calibrated=False,
        measurement_age_minutes=1.0,
        soil_moisture_pct=None,
        soil_adc_raw=613,
        air_temp_c=26.7,
        air_rh_pct=64.0,
    )
    assert res["evidence_state"] == "INSUFFICIENT_EVIDENCE"
    assert any("UNCALIBRATED_SOIL_SENSOR" in g for g in res["hard_gates_triggered"])


def test_decision_evidence_unsafe_blocks_on_conflict_and_staleness():
    conflict = evaluate_decision_evidence(
        calibrated=True,
        measurement_age_minutes=5.0,
        soil_moisture_pct=42.0,
        secondary_soil_moisture_pct=80.0,
        air_temp_c=30.0,
        air_rh_pct=50.0,
    )
    assert conflict["evidence_state"] == "UNSAFE_ACTION_BLOCKED"

    stale = evaluate_decision_evidence(
        calibrated=True,
        measurement_age_minutes=600.0,
        soil_moisture_pct=48.0,
        air_temp_c=30.0,
        air_rh_pct=50.0,
    )
    assert stale["evidence_state"] == "UNSAFE_ACTION_BLOCKED"


def test_physics_features_refuse_raw_adc_as_volumetric():
    uncal = compute_physics_guided_features(
        moisture_history_pct=[],
        temp_history_c=[26.7],
        rh_history_pct=[64.0],
        calibrated=False,
        raw_adc=613,
    )
    assert uncal["calibrated"] is False
    assert uncal["root_zone_water_deficit_mm"] is None
    assert uncal["water_stress_trajectory"] == "UNMEASURED_UNCALIBRATED"
    assert "NOT interpreted as volumetric" in uncal["volumetric_water_content_refusal"]

    cal = compute_physics_guided_features(
        moisture_history_pct=[54.0, 52.8, 51.2],
        temp_history_c=[33.0, 35.0, 36.0],
        rh_history_pct=[42.0, 38.0, 35.0],
        calibrated=True,
        last_irrigation_liters=50.0,
        post_irrigation_delta_pct=6.0,
    )
    assert cal["moisture_depletion_velocity_pct_per_hr"] > 0
    assert cal["thermal_stress_exposure_c_hr"] > 0
    assert cal["cumulative_vpd_exposure_kpa_hr"] > 0
    assert cal["irrigation_response_efficiency_pct_per_l"] == 0.12


def test_counterfactual_engine_preserves_crop_safety_and_labels_simulation():
    res = run_counterfactual_irrigation_comparison(
        scenario_name="normal_conditions",
        hours=72,
        evidence_state="SUFFICIENT_EVIDENCE",
    )
    assert "SIMULATED" in res["provenance"]
    assert res["crop_safety_preserved"] is True
    assert res["strategies"]["terranexus_evidence_aware"]["crop_stress_violation_hours"] == 0
    assert res["strategies"]["terranexus_evidence_aware"]["total_water_l"] < res["strategies"]["fixed_schedule"]["total_water_l"]


def test_measurement_value_engine_ranks_uncalibrated_soil_first():
    mv = rank_measurement_value_priorities(current_moisture_pct=44.0, calibrated=False)
    assert mv["method"] == "heuristic_perturbation_sensitivity_ranking"
    assert mv["priorities"][0]["priority_rank"] == 1
    assert "calibration" in mv["priorities"][0]["measurement"].lower()


def test_safe_action_gateway_enforces_human_approval_and_hardware_provenance():
    blocked = evaluate_safe_action_gateway(
        proposed_liters=80.0,
        evidence_state="SUFFICIENT_EVIDENCE",
        daily_water_limit_l=400.0,
        already_used_today_l=0.0,
        current_moisture_pct=42.0,
        human_approved=False,
        actuator_hardware_verified=False,
    )
    assert blocked["action_allowed"] is False
    assert blocked["physical_actuation_claimed"] is False

    manual_ok = evaluate_safe_action_gateway(
        proposed_liters=80.0,
        evidence_state="SUFFICIENT_EVIDENCE",
        daily_water_limit_l=400.0,
        already_used_today_l=0.0,
        current_moisture_pct=42.0,
        human_approved=True,
        actuator_hardware_verified=False,
    )
    assert manual_ok["action_allowed"] is True
    assert manual_ok["execution_mode"] == "HUMAN_APPROVED_MANUAL_PLAN"
    assert manual_ok["physical_actuation_claimed"] is False
