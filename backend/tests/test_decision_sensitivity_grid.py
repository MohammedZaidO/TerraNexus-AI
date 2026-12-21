"""Regression checks for the documented 'What would change this decision?' grid sweep."""

from __future__ import annotations

import json
from pathlib import Path

from app.engines.evidence_water_intelligence import (
    evaluate_decision_evidence,
    run_counterfactual_irrigation_comparison,
)

GRID_FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "public"
    / "demo-data"
    / "decision_sensitivity_grid.json"
)


def test_sensitivity_grid_fixture_exists_and_matches_published_cases():
    assert GRID_FIXTURE.exists(), "decision_sensitivity_grid.json must exist"
    doc = json.loads(GRID_FIXTURE.read_text(encoding="utf-8"))
    sweeps = {s["scenario_id"]: s for s in doc["sweeps"]}

    assert {"normal_conditions", "limited_water_supply", "uncalibrated_com6_adc_613"} <= set(sweeps)

    # Normal conditions at 750 L/day matches published benchmark exactly
    normal_750 = next(
        p for p in sweeps["normal_conditions"]["points"] if p["daily_water_budget_l"] == 750
    )
    assert normal_750["threshold_water_l"] == 2250.0
    assert normal_750["terranexus_water_l"] == 2131.5
    assert normal_750["threshold_stress_hours"] == 0
    assert normal_750["terranexus_stress_hours"] == 0

    # Tight budget at 450 L/day matches published benchmark exactly
    tight_450 = next(
        p for p in sweeps["limited_water_supply"]["points"] if p["daily_water_budget_l"] == 450
    )
    assert tight_450["threshold_water_l"] == 1350.0
    assert tight_450["terranexus_water_l"] == 1350.0
    assert tight_450["threshold_stress_hours"] == 46
    assert tight_450["terranexus_stress_hours"] == 46

    # Multi-transition handling: both normal and limited water detect >= 2 adjacent transitions
    assert len(sweeps["normal_conditions"]["transitions"]) >= 2
    assert len(sweeps["limited_water_supply"]["transitions"]) >= 2

    # Uncalibrated COM6 probe remains strictly blocked with zero transitions across every cap
    uncal = sweeps["uncalibrated_com6_adc_613"]
    assert uncal["transitions"] == []
    for pt in uncal["points"]:
        assert pt["evidence_state"] == "INSUFFICIENT_EVIDENCE"
        assert pt["terranexus_water_l"] == 0.0
        assert pt["outcome_band"] == "AUTOMATION_BLOCKED_UNCALIBRATED"


def test_sensitivity_grid_point_reproduces_live_engine():
    doc = json.loads(GRID_FIXTURE.read_text(encoding="utf-8"))
    normal = next(s for s in doc["sweeps"] if s["scenario_id"] == "normal_conditions")
    tr = normal["transitions"][0]
    ev = evaluate_decision_evidence(
        calibrated=True,
        measurement_age_minutes=2.0,
        soil_moisture_pct=50.0,
        air_temp_c=27.0,
        air_rh_pct=58.0,
    )
    cf = run_counterfactual_irrigation_comparison(
        scenario_name="normal_conditions",
        hours=72,
        initial_moisture_pct=50.0,
        temp_c_series=[27.0] * 72,
        rh_pct_series=[58.0] * 72,
        daily_water_budget_l=float(tr["from_cap_l"]),
        evidence_state=ev["evidence_state"],
    )
    tn = cf["constrained_strategies"]["terranexus_evidence_aware"]
    assert tn["total_water_l"] == tr["from_point"]["terranexus_water_l"]
    assert tn["crop_stress_violation_hours"] == tr["from_point"]["terranexus_stress_hours"]
