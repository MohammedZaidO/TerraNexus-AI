# TerraNexus AI — External User Testing & Qualitative Feedback

**Status:** **QUALITATIVE FEEDBACK & INDIVIDUAL WRITTEN STAKEHOLDER ACKNOWLEDGEMENTS LOGGED (2 EXTERNAL PARTICIPANTS) — STRUCTURED TIMED TASK PROTOCOL PENDING**  
*(All entries below reflect genuine participant feedback only. Unrecorded fields such as task-by-task completion, testing durations, exact receipt dates, and quantitative usability ratings are intentionally omitted rather than invented.)*

**Project:** TerraNexus AI (The Elites — Tatweer Hackathon Edition 2, Environment Track)  
**Target Sample:** Minimum 2 external users outside the core development team.

---

## 1. Recorded Qualitative Participant Feedback (External Review)

- **Participants:** **Abdullah** and **Ubaid** (external participants; formal roles/titles, individual task checklists, and exact session durations were not logged and are not fabricated).
- **Feedback Type:** Qualitative demonstration feedback (non-experimental).
- **Summary of Qualitative Feedback:**
  - Appreciated the clean, well-organized user interface and overall presentation.
  - Responded positively to the demonstrated platform functionality, automation capabilities, and potential operational efficiency.
  - Shared the qualitative impression that automation could potentially reduce manual workload by more than half.
  - Expressed informal willingness to support future development of the project through their networks.

### Explicit Scientific & Reporting Boundaries
1. **Perceived Workload Reduction Is Not a Measured Result:** The participants' impression that automation could reduce manual workload by more than half is a **qualitative perception only**, not a measured time-motion study or controlled farm experiment.
2. **Model Performance Is Not 100% Accurate:** Participant satisfaction with demonstrated AI behavior must **not** be presented as `100%` accuracy. The audited held-out evaluation metrics remain unchanged: deployed validation-selected **Candidate C** achieves **`41.38%` overall field accuracy**, **`72.73%` selective accuracy** (accepted predictions only), and **`30.34%` prediction coverage** on the fixed deduplicated PlantDoc field test set (`n=145`), alongside `99.00%` on PlantVillage held-out (`n=200`).
3. **No Commercial Commitment or Endorsement:** Informal willingness to help through personal networks does **not** constitute a formal commercial commitment, signed pilot agreement, funding pledge, or institutional endorsement.

### 1B. Newly Received Individual Written Stakeholder Acknowledgements (Distinct From Section 1)
Following the earlier informal qualitative review summarized in Section 1, both participants supplied individual written acknowledgement statements with explicit publication permission for Tatweer Hackathon documentation and presentation:
- **TN-001 — Abdullah bin Khalid** (self-reported farmer, ~8 years experience, Abu Dhabi, UAE): Highlighted potential to support farmers via irrigation management, soil monitoring, reducing unnecessary water consumption, and consolidating farm information in one dashboard.
- **TN-002 — Ubaid ur Rahman** (self-reported agricultural products producer & local market operator, ~7 years experience, Al Dhafra / Liwa, Abu Dhabi, UAE): Highlighted water-usage monitoring, informed irrigation decisions, and the necessity for simple, practical everyday operation.

Full verbatim quotes, self-reported background notes, privacy constraints (no WhatsApp screenshots or photographs), and publication consent statements are documented in [`docs/STAKEHOLDER_ACKNOWLEDGEMENTS.md`](docs/STAKEHOLDER_ACKNOWLEDGEMENTS.md), with engineering traceability in [`docs/STAKEHOLDER_REQUIREMENTS_TRACEABILITY.md`](docs/STAKEHOLDER_REQUIREMENTS_TRACEABILITY.md). Neither participant completed a structured timed usability experiment; Sections 3 and 4 below remain intentionally unfilled.

---

## 2. Standard 5-Minute Structured Testing Protocol (Optional Future Quantitative Pass)

1. **Setup:** Run TerraNexus AI locally (`http://localhost:3000`) with either live Arduino Uno USB telemetry (`COM6`) or **`RECORDED PHYSICAL HARDWARE SESSION — COM6`** replay mode.
2. **Task 1 — Status & Sensor Reading:** Ask the tester to identify Zone B temperature, humidity, Air VPD, and whether soil moisture is calibrated.
3. **Task 2 — AI Crop Health Screening:** Ask the tester to upload or capture a tomato leaf image on `/plant-health`, inspect the CAM heatmap, and explain what the uncertainty/screening disclaimer means.
4. **Task 3 — Water Intelligence Proposal:** Ask the tester to review the SciPy HiGHS irrigation proposal on `/irrigation` and check whether any pump is actuated automatically.
5. **Task 4 — Bilingual AI Agronomist:** Ask the tester to switch to Arabic (`العربية`) or English and ask one question on `/assistant`.
6. **Task 5 — Research Transparency:** Ask the tester to inspect `/research` and verify whether domain-shift limitations are clear.

---

## 3. Tester #1 Structured Record (Unfilled Template — Pending Timed Session)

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

## 4. Tester #2 Structured Record (Unfilled Template — Pending Timed Session)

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

## 5. Actionable Changes Logged From Real Feedback

| Issue Reported by Tester | Severity | Engineering Action Taken | Commit / Status |
|---|---|---|---|
| *(Pending real sessions)* | — | — | — |
