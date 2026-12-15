# TerraNexus AI 2.0 — Four-Week Al Dhafra Greenhouse Pilot Proposal (Shadow Mode)

> **Status**: Proposed non-binding pilot protocol. **No farm partnership, institutional endorsement, or pilot agreement is currently claimed.**

## 1. Objective
Evaluate TerraNexus AI 2.0 under real Al Dhafra greenhouse conditions using a **zero-risk shadow-mode design** (observe-only alongside the farmer's existing irrigation schedule; zero autonomous valve or pump control).

## 2. Four-Week Schedule

| Week | Phase | Concrete Activities | Deliverables |
|---|---|---|---|
| **Week 1** | **Installation & Baseline Calibration** | Install 1–2 stationary TerraNode kits (capacitive soil probe + SHT31/DHT sensor) in a tomato greenhouse bay; perform two-point dry/moist calibration in actual greenhouse soil; verify EEPROM persistence and 60-min packet reliability. | Calibration certificate JSON, 60-min CSV reliability log. |
| **Week 2** | **Shadow-Mode Observation** | Log continuous soil moisture, air temp, RH, and Air VPD alongside the farmer's existing irrigation schedule (record actual water applied via existing meter or graduated bucket check). Capture 20–30 real greenhouse tomato leaf photos with webcam/phone. | Paired sensor + water-volume log; local leaf dataset. |
| **Week 3** | **Side-by-Side Comparison (Optional 2-Bay Trial)** | With farmer consent, compare Bay A (existing fixed schedule) vs. Bay B (farmer manually applies TerraNexus-proposed irrigation adjustments while retaining 100% override authority). Review bilingual Arabic/English daily recommendations. | Measured water applied (mL/L) per bay; leaf health log. |
| **Week 4** | **Audit & Farmer Usability Review** | Conduct anonymized 5-task usability evaluation (`EXTERNAL_USER_TESTING.md`), compute measured water-volume difference (if paired bays ran), audit sensor drift, and deliver bilingual pilot findings report. | Anonymized usability report + verified physical water & sensor audit. |

## 3. Safety & Data Governance Commitments
- **Zero Autonomous Actuation**: TerraNexus AI never opens or closes valves automatically during the pilot.
- **No Chemical Prescriptions**: Leaf screening flags suspected issues for licensed agronomist inspection only.
- **Farmer Data Ownership**: All CSV/JSON logs remain locally on-device unless the farm owner explicitly consents to anonymized research sharing.
