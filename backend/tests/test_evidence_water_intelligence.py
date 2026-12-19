"""
Comprehensive Property, Boundary & Integration Tests for
Experimental Evidence-Aware Water Intelligence (Workstream B).

Covers:
1. Water conservation & exact mass-balance checks
2. Nonnegative water allocations across all policies
3. Daily water-cap compliance for all constrained strategies
4. Physically invalid inputs (negative age, out-of-range temp/RH/ADC/efficiency/budget)
5. Missing & stale measurements
6. Sensor disagreement / conflicting dual probes
7. Infeasible irrigation requirements (zero water budget)
8. Deterministic scenario replay
9. Safety gateway bypass attempts & 6 explicit agricultural safety states
10. Unit consistency & refusal to convert raw ADC to volumetric VWC
11. Baseline comparison fairness (identical constraints + separate unconstrained reference)
12. Backend API & frontend static demo JSON consistency
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{Path(tempfile.gettempdir()) / 'terranexus_pytest.db'}")
os.environ.setdefault("AUTH_SECRET_KEY", "pytest-hmac-secret-key-not-for-production")
os.environ.setdefault("OPERATOR_USERNAME", "operator")
os.environ.setdefault("OPERATOR_PASSWORD", "pytest-operator-pass")
os.environ.setdefault("VIEWER_USERNAME", "viewer")
os.environ.setdefault("VIEWER_PASSWORD", "pytest-viewer-pass")
os.environ.setdefault("ROBOT_DEVICE_TOKEN", "pytest-robot-device-token")

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.engines.evidence_water_intelligence import (
    SAFETY_STATES,
    compute_physics_guided_features,
    evaluate_decision_evidence,
    evaluate_safe_action_gateway,
    rank_measurement_value_priorities,
    run_counterfactual_irrigation_comparison,
)


def test_mass_balance_conservation_and_nonnegative_allocations():
    res = run_counterfactual_irrigation_comparison(
        scenario_name="normal_conditions",
        hours=72,
        initial_moisture_pct=50.0,
        daily_water_budget_l=750.0,
        evidence_state="SUFFICIENT_EVIDENCE",
    )
    for name, s in res["constrained_strategies"].items():
        assert s["total_water_l"] >= 0.0, f"{name} negative water"
        assert s["mass_balance_residual_l"] < 1e-3, f"{name} mass balance residual {s['mass_balance_residual_l']}"
        assert s["estimated_cost_aed"] >= 0.0
    ur = res["unconstrained_reference"]["moisture_threshold_unconstrained"]
    assert ur["mass_balance_residual_l"] < 1e-3


def test_fair_daily_water_cap_compliance_across_all_constrained_strategies():
    for cap in (450.0, 750.0, 2400.0):
        res = run_counterfactual_irrigation_comparison(
            scenario_name=f"cap_{cap}",
            hours=72,
            initial_moisture_pct=46.0,
            temp_c_series=[34.0] * 72,
            rh_pct_series=[40.0] * 72,
            daily_water_budget_l=cap,
            evidence_state="SUFFICIENT_EVIDENCE",
        )
        for name, s in res["constrained_strategies"].items():
            assert s["budget_constrained"] is True
            assert s["max_daily_water_used_l"] <= cap + 0.1, f"{name} exceeded daily cap {cap}"
            assert s["total_water_l"] <= cap * 3.0 + 0.3, f"{name} exceeded 3-day total cap"
        ur = res["unconstrained_reference"]["moisture_threshold_unconstrained"]
        assert ur["budget_constrained"] is False


def test_extreme_heat_terranexus_no_wasteful_overconsumption_vs_threshold():
    res = run_counterfactual_irrigation_comparison(
        scenario_name="extreme_heat_43C",
        hours=72,
        initial_moisture_pct=46.0,
        temp_c_series=[43.0] * 72,
        rh_pct_series=[35.0] * 72,
        daily_water_budget_l=2400.0,
        evidence_state="SUFFICIENT_EVIDENCE",
    )
    cs = res["constrained_strategies"]
    assert cs["terranexus_evidence_aware"]["crop_stress_violation_hours"] == 0
    assert cs["terranexus_evidence_aware"]["total_water_l"] <= cs["moisture_threshold_constrained"]["total_water_l"]
    assert cs["terranexus_robust_uncertainty_aware"]["robustness_zero_stress_rate_pct"] == 100.0


def test_physically_invalid_inputs_rejected_or_blocked():
    neg_age = evaluate_decision_evidence(
        calibrated=True, measurement_age_minutes=-5.0, soil_moisture_pct=50.0, air_temp_c=28.0, air_rh_pct=50.0
    )
    assert neg_age["evidence_state"] == "UNSAFE_ACTION_BLOCKED"

    bad_temp = evaluate_decision_evidence(
        calibrated=True, measurement_age_minutes=1.0, soil_moisture_pct=50.0, air_temp_c=95.0, air_rh_pct=50.0
    )
    assert bad_temp["evidence_state"] == "UNSAFE_ACTION_BLOCKED"

    bad_adc = evaluate_decision_evidence(
        calibrated=False, measurement_age_minutes=1.0, soil_moisture_pct=None, soil_adc_raw=1022, air_temp_c=28.0, air_rh_pct=50.0
    )
    assert bad_adc["evidence_state"] == "UNSAFE_ACTION_BLOCKED"

    with pytest.raises(ValueError):
        run_counterfactual_irrigation_comparison(scenario_name="bad_eff", drip_efficiency=1.5)
    with pytest.raises(ValueError):
        run_counterfactual_irrigation_comparison(scenario_name="bad_budget", daily_water_budget_l=-10.0)


def test_missing_stale_and_conflicting_sensors_never_recommend_zero_irrigation_silently():
    cases = [
        evaluate_decision_evidence(calibrated=False, measurement_age_minutes=1.0, soil_moisture_pct=None, soil_adc_raw=613, air_temp_c=26.7, air_rh_pct=64.0),
        evaluate_decision_evidence(calibrated=False, measurement_age_minutes=5.0, soil_moisture_pct=None, soil_adc_raw=None, air_temp_c=30.0, air_rh_pct=50.0),
        evaluate_decision_evidence(calibrated=True, measurement_age_minutes=1080.0, soil_moisture_pct=48.0, air_temp_c=29.0, air_rh_pct=52.0),
        evaluate_decision_evidence(calibrated=True, measurement_age_minutes=2.0, soil_moisture_pct=36.0, secondary_soil_moisture_pct=74.0, air_temp_c=31.0, air_rh_pct=48.0),
    ]
    for ev in cases:
        # Without verified zone area, NO unsupported fixed volume is prescribed
        gw_unscoped = evaluate_safe_action_gateway(
            proposed_liters=180.0,
            evidence_state=ev["evidence_state"],
            daily_water_limit_l=750.0,
            already_used_today_l=0.0,
            current_moisture_pct=None,
            human_approved=True,
            actuator_hardware_verified=False,
            zone_area_m2=None,
        )
        assert gw_unscoped["automated_execution_allowed"] is False
        assert gw_unscoped["zero_irrigation_recommended"] is False
        assert gw_unscoped["universally_safe_fallback_claimed"] is False
        assert gw_unscoped["conservative_fallback_guidance"]["interim_protective_pulse_l"] is None

        # With explicit 80 m2 reference zone, fallback pulse is scoped strictly to that reference scenario
        gw = evaluate_safe_action_gateway(
            proposed_liters=180.0,
            evidence_state=ev["evidence_state"],
            daily_water_limit_l=750.0,
            already_used_today_l=0.0,
            current_moisture_pct=None,
            human_approved=True,
            actuator_hardware_verified=False,
            zone_area_m2=80.0,
        )
        assert gw["automated_execution_allowed"] is False
        assert gw["zero_irrigation_recommended"] is False
        assert gw["conservative_fallback_guidance"] is not None
        assert gw["conservative_fallback_guidance"]["interim_protective_pulse_l"] == 180.0
        assert "REFERENCE_SCENARIO_ONLY" in gw["conservative_fallback_guidance"]["fallback_scope"]
        assert "CONSERVATIVE_FALLBACK_GUIDANCE" in gw["active_safety_states"]
        for st in gw["active_safety_states"]:
            assert st in SAFETY_STATES


def test_infeasible_zero_water_budget_handled_cleanly():
    res = run_counterfactual_irrigation_comparison(
        scenario_name="zero_budget",
        hours=72,
        initial_moisture_pct=46.0,
        daily_water_budget_l=0.0,
        evidence_state="SUFFICIENT_EVIDENCE",
    )
    for name, s in res["constrained_strategies"].items():
        assert s["total_water_l"] == 0.0, f"{name} allocated water under zero budget"
        assert s["mass_balance_residual_l"] < 1e-3


def test_deterministic_scenario_replay():
    r1 = run_counterfactual_irrigation_comparison(scenario_name="det", hours=72, initial_moisture_pct=48.0, daily_water_budget_l=750.0)
    r2 = run_counterfactual_irrigation_comparison(scenario_name="det", hours=72, initial_moisture_pct=48.0, daily_water_budget_l=750.0)
    assert r1 == r2


def test_safety_gateway_bypass_attempts_blocked():
    # Bypass 1: Unapproved action cannot execute
    unapproved = evaluate_safe_action_gateway(
        proposed_liters=100.0, evidence_state="SUFFICIENT_EVIDENCE", daily_water_limit_l=500.0,
        already_used_today_l=0.0, current_moisture_pct=42.0, human_approved=False, actuator_hardware_verified=True,
    )
    assert unapproved["decision_state"] == "SAFE_RECOMMENDATION"
    assert unapproved["action_allowed"] is False
    assert unapproved["physical_actuation_claimed"] is False

    # Bypass 2: Negative volume blocked
    neg = evaluate_safe_action_gateway(
        proposed_liters=-50.0, evidence_state="SUFFICIENT_EVIDENCE", daily_water_limit_l=500.0,
        already_used_today_l=0.0, current_moisture_pct=42.0, human_approved=True, actuator_hardware_verified=False,
    )
    assert neg["action_allowed"] is False

    # Bypass 3: Hypoxia ceiling > 82% blocks watering
    hypoxia = evaluate_safe_action_gateway(
        proposed_liters=80.0, evidence_state="SUFFICIENT_EVIDENCE", daily_water_limit_l=500.0,
        already_used_today_l=0.0, current_moisture_pct=88.0, human_approved=True, actuator_hardware_verified=False,
    )
    assert hypoxia["action_allowed"] is False
    assert hypoxia["zero_irrigation_recommended"] is True

    # Bypass 4: No verified hardware cannot claim physical actuation
    manual = evaluate_safe_action_gateway(
        proposed_liters=80.0, evidence_state="SUFFICIENT_EVIDENCE", daily_water_limit_l=500.0,
        already_used_today_l=0.0, current_moisture_pct=42.0, human_approved=True, actuator_hardware_verified=False,
    )
    assert manual["decision_state"] == "HUMAN_APPROVED_MANUAL_PLAN"
    assert manual["physical_actuation_claimed"] is False


def test_physics_features_units_and_raw_adc_refusal():
    uncal = compute_physics_guided_features(
        moisture_history_pct=[], temp_history_c=[26.7], rh_history_pct=[64.0], calibrated=False, raw_adc=613
    )
    assert uncal["root_zone_water_deficit_mm"] is None
    assert "NOT interpreted as volumetric" in uncal["volumetric_water_content_refusal"]

    mv = rank_measurement_value_priorities(current_moisture_pct=44.0, calibrated=False)
    assert mv["method"] == "sensitivity_based_measurement_prioritization"
    assert mv["priorities"][0]["unit"] == "L / 12h horizon"
    assert "calibration" in mv["priorities"][0]["measurement"].lower()


def test_backend_api_and_frontend_benchmark_json_consistency():
    client = TestClient(app)
    unauth = client.get("/api/water-intelligence/scenarios")
    assert unauth.status_code == 401

    login = client.post("/api/auth/login", json={"username": "operator", "password": "pytest-operator-pass"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = client.get("/api/water-intelligence/scenarios", headers=headers)
    assert resp.status_code == 200
    api_data = resp.json()
    assert len(api_data["scenarios"]) == 8

    json_path = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demo-data" / "water_intelligence_benchmark.json"
    assert json_path.exists()
    static_data = json.loads(json_path.read_text(encoding="utf-8"))
    assert api_data == static_data

    eval_resp = client.post(
        "/api/water-intelligence/evaluate",
        json={"calibrated": False, "soil_adc_raw": 613, "air_temp_c": 26.7, "air_rh_pct": 64.0, "human_approved": True},
        headers=headers,
    )
    assert eval_resp.status_code == 200
    assert eval_resp.json()["gateway"]["decision_state"] == "INSUFFICIENT_EVIDENCE"
    assert eval_resp.json()["gateway"]["zero_irrigation_recommended"] is False
