"""
Documented 1D Grid Sweep for 'What would change this decision?' using the existing
Evidence-Aware Water Intelligence engine without modifying engine physics.

Holds crop, initial soil moisture, and 72-hour weather series fixed while varying
only `daily_water_budget_l` across an explicit, documented grid. Reports exact
tested grid points and adjacent transitions without interpolating thresholds.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engines.evidence_water_intelligence import (
    evaluate_decision_evidence,
    run_counterfactual_irrigation_comparison,
)


def classify_outcome(stress_hours: int, evidence_state: str, tn_water_l: float, thresh_water_l: float) -> str:
    if evidence_state != "SUFFICIENT_EVIDENCE":
        return "AUTOMATION_BLOCKED_UNCALIBRATED"
    if stress_hours > 0:
        return "CROP_STRESS_INCURRED"
    if tn_water_l < thresh_water_l:
        return "ZERO_STRESS_WATER_SAVED"
    return "ZERO_STRESS_EQUAL_WATER"


def sweep_daily_cap(
    *,
    scenario_id: str,
    title_en: str,
    title_ar: str,
    hours: int,
    initial_moisture_pct: float | None,
    temp_c: float,
    rh_pct: float,
    calibrated: bool,
    soil_adc_raw: int | None,
    caps: list[float],
    step_l: float,
) -> dict:
    ev = evaluate_decision_evidence(
        calibrated=calibrated,
        measurement_age_minutes=2.0 if calibrated else 1.0,
        soil_moisture_pct=initial_moisture_pct,
        soil_adc_raw=soil_adc_raw,
        air_temp_c=temp_c,
        air_rh_pct=rh_pct,
    )
    points = []
    for cap in caps:
        cf = run_counterfactual_irrigation_comparison(
            scenario_name=scenario_id,
            hours=hours,
            initial_moisture_pct=float(initial_moisture_pct) if initial_moisture_pct is not None else 50.0,
            temp_c_series=[temp_c] * hours,
            rh_pct_series=[rh_pct] * hours,
            daily_water_budget_l=float(cap),
            evidence_state=ev["evidence_state"],
        )
        cs = cf["constrained_strategies"]
        th = cs["moisture_threshold_constrained"]
        tn = cs["terranexus_evidence_aware"]
        outcome = classify_outcome(
            tn["crop_stress_violation_hours"],
            ev["evidence_state"],
            tn["total_water_l"],
            th["total_water_l"],
        )
        points.append(
            {
                "daily_water_budget_l": cap,
                "evidence_state": ev["evidence_state"],
                "threshold_water_l": th["total_water_l"],
                "threshold_stress_hours": th["crop_stress_violation_hours"],
                "terranexus_water_l": tn["total_water_l"],
                "terranexus_stress_hours": tn["crop_stress_violation_hours"],
                "water_diff_l": round(th["total_water_l"] - tn["total_water_l"], 1),
                "outcome_band": outcome,
            }
        )

    transitions = []
    for idx in range(len(points) - 1):
        a = points[idx]
        b = points[idx + 1]
        if a["outcome_band"] != b["outcome_band"]:
            transitions.append(
                {
                    "from_cap_l": a["daily_water_budget_l"],
                    "to_cap_l": b["daily_water_budget_l"],
                    "from_outcome": a["outcome_band"],
                    "to_outcome": b["outcome_band"],
                    "from_point": a,
                    "to_point": b,
                }
            )

    return {
        "scenario_id": scenario_id,
        "title_en": title_en,
        "title_ar": title_ar,
        "held_fixed": {
            "crop": "Tomato (mid-season fruiting, Kc=1.15, 80 m², 0.4 m root depth)",
            "horizon_hours": hours,
            "initial_moisture_pct": initial_moisture_pct,
            "soil_adc_raw": soil_adc_raw,
            "air_temp_c": temp_c,
            "air_rh_pct": rh_pct,
            "calibrated": calibrated,
        },
        "varied_input": "daily_water_budget_l",
        "grid_resolution_l": step_l,
        "tested_caps_l": caps,
        "points": points,
        "transitions": transitions,
        "no_interpolation_note": "Only tested grid points are reported. No exact threshold is inferred between adjacent tested values.",
    }


def main() -> None:
    payload = {
        "provenance": "72-HOUR SIMULATION — DOCUMENTED 1D GRID SWEEP (EXISTING EVIDENCE-AWARE ENGINE)",
        "sweeps": [
            sweep_daily_cap(
                scenario_id="normal_conditions",
                title_en="Normal Conditions (27°C, 58% RH, 50% initial soil moisture)",
                title_ar="ظروف طبيعية (27°م، رطوبة 58%، رطوبة تربة ابتدائية 50%)",
                hours=72,
                initial_moisture_pct=50.0,
                temp_c=27.0,
                rh_pct=58.0,
                calibrated=True,
                soil_adc_raw=None,
                caps=[300, 350, 400, 450, 500, 550, 600, 650, 700, 750, 800, 850, 900],
                step_l=50,
            ),
            sweep_daily_cap(
                scenario_id="limited_water_supply",
                title_en="Tight Budget Weather (32°C, 42% RH, 46% initial soil moisture)",
                title_ar="طقس الميزانية المحدودة (32°م، رطوبة 42%، رطوبة تربة ابتدائية 46%)",
                hours=72,
                initial_moisture_pct=46.0,
                temp_c=32.0,
                rh_pct=42.0,
                calibrated=True,
                soil_adc_raw=None,
                caps=[350, 450, 550, 650, 750, 850, 950, 1050, 1150, 1250, 1350, 1450, 1550, 1650],
                step_l=100,
            ),
            sweep_daily_cap(
                scenario_id="uncalibrated_com6_adc_613",
                title_en="Recorded COM6 Probe (Uncalibrated ADC 613 — Automation Held)",
                title_ar="حساس COM6 المسجل (ADC 613 غير معاير — التشغيل الآلي متوقف)",
                hours=72,
                initial_moisture_pct=None,
                temp_c=26.7,
                rh_pct=64.0,
                calibrated=False,
                soil_adc_raw=613,
                caps=[300, 450, 600, 750, 900],
                step_l=150,
            ),
        ],
    }

    out_path = (
        Path(__file__).resolve().parents[2]
        / "frontend"
        / "public"
        / "demo-data"
        / "decision_sensitivity_grid.json"
    )
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for s in payload["sweeps"]:
        print(f"=== {s['scenario_id']} (step={s['grid_resolution_l']} L/day, transitions={len(s['transitions'])}) ===")
        for tr in s["transitions"]:
            a, b = tr["from_point"], tr["to_point"]
            print(
                f"  {tr['from_cap_l']} L/d ({a['outcome_band']}: TN {a['terranexus_water_l']}L / {a['terranexus_stress_hours']}h) -> "
                f"{tr['to_cap_l']} L/d ({b['outcome_band']}: TN {b['terranexus_water_l']}L / {b['terranexus_stress_hours']}h)"
            )


if __name__ == "__main__":
    main()
