# TerraNexus AI — External User Testing Protocol & Feedback Template

**Status:** **PENDING REAL EXTERNAL TESTER SESSIONS**  
*(Do not fabricate participants, quotes, ratings, or outcomes. Fill in only with genuine feedback from real external testers.)*

**Project:** TerraNexus AI (The Elites — Tatweer Hackathon Edition 2, Environment Track)  
**Target Sample:** Minimum 2 external users (e.g., farmer/agronomy student, university peer, or mentor outside the core development team).

---

## 1. Standard 5-Minute Testing Protocol

1. **Setup:** Run TerraNexus AI locally (`http://localhost:3000`) with either live Arduino Uno USB telemetry (`COM6`) or **`RECORDED PHYSICAL HARDWARE SESSION — COM6`** replay mode.
2. **Task 1 — Status & Sensor Reading:** Ask the tester to identify Zone B temperature, humidity, Air VPD, and whether soil moisture is calibrated.
3. **Task 2 — AI Crop Health Screening:** Ask the tester to upload or capture a tomato leaf image on `/plant-health`, inspect the CAM heatmap, and explain what the uncertainty/screening disclaimer means.
4. **Task 3 — Water Intelligence Proposal:** Ask the tester to review the SciPy HiGHS irrigation proposal on `/irrigation` and check whether any pump is actuated automatically.
5. **Task 4 — Bilingual AI Agronomist:** Ask the tester to switch to Arabic (`العربية`) or English and ask one question on `/assistant`.
6. **Task 5 — Research Transparency:** Ask the tester to inspect `/research` and verify whether domain-shift limitations are clear.

---

## 2. Tester #1 Record (Unfilled Template)

- **Participant Role / Background:** *(e.g., Agronomy student / Farm supervisor — no private PII)*
- **Date & Duration:** `YYYY-MM-DD`, `__ min`
- **Language / UI Mode Tested:** `[ ] English  [ ] Arabic (RTL)  |  [ ] Farmer Mode  [ ] Expert Mode`
- **Data Mode Tested:** `[ ] Live Arduino Uno USB  [ ] Recorded COM6 Replay  [ ] Simulation`

| Task | Completed Without Help? | Rating (1–5) | Observed Friction / Notes |
|---|---|---|---|
| 1. Hardware Verification & Sensor Readings | `[ ] Yes [ ] Partial [ ] No` | `/5` | |
| 2. Tomato AI Vision & CAM Explanation | `[ ] Yes [ ] Partial [ ] No` | `/5` | |
| 3. Irrigation Optimization Proposal | `[ ] Yes [ ] Partial [ ] No` | `/5` | |
| 4. Bilingual AI Agronomist | `[ ] Yes [ ] Partial [ ] No` | `/5` | |
| 5. Research Transparency & Honesty | `[ ] Yes [ ] Partial [ ] No` | `/5` | |

- **What was most useful?**
  > *(Insert verbatim tester quote)*
- **What was confusing or needs improvement before the final pitch?**
  > *(Insert verbatim tester quote)*

---

## 3. Tester #2 Record (Unfilled Template)

- **Participant Role / Background:** *(e.g., University mentor / Engineering peer — no private PII)*
- **Date & Duration:** `YYYY-MM-DD`, `__ min`
- **Language / UI Mode Tested:** `[ ] English  [ ] Arabic (RTL)  |  [ ] Farmer Mode  [ ] Expert Mode`
- **Data Mode Tested:** `[ ] Live Arduino Uno USB  [ ] Recorded COM6 Replay  [ ] Simulation`

| Task | Completed Without Help? | Rating (1–5) | Observed Friction / Notes |
|---|---|---|---|
| 1. Hardware Verification & Sensor Readings | `[ ] Yes [ ] Partial [ ] No` | `/5` | |
| 2. Tomato AI Vision & CAM Explanation | `[ ] Yes [ ] Partial [ ] No` | `/5` | |
| 3. Irrigation Optimization Proposal | `[ ] Yes [ ] Partial [ ] No` | `/5` | |
| 4. Bilingual AI Agronomist | `[ ] Yes [ ] Partial [ ] No` | `/5` | |
| 5. Research Transparency & Honesty | `[ ] Yes [ ] Partial [ ] No` | `/5` | |

- **What was most useful?**
  > *(Insert verbatim tester quote)*
- **What was confusing or needs improvement before the final pitch?**
  > *(Insert verbatim tester quote)*

---

## 4. Actionable Changes Logged From Real Feedback

| Issue Reported by Tester | Severity | Engineering Action Taken | Commit / Status |
|---|---|---|---|
| *(Pending real sessions)* | — | — | — |
