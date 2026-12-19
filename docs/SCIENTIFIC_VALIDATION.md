# TerraNexus AI — Critical Scientific Model Audit & Remaining Physical Validation Protocol

**Frozen Software Baseline:** [`v2.0.0-software`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v2.0.0-software) (`c9c9eff908fec33c859cb2b4249b65bbfd36502c`)  
**Audited Artifacts:** `backend/ml/models/field_cv_benchmark.json`, `backend/ml/models/plantdoc_test_manifest.json`, `backend/ml/models/field_adapted_head.npz`, `frontend/public/demo-data/field_adapted_head.json`.

---

## 1. Critical Scientific Audit of Deployed Crop Screening Model (Candidate C)

> **Positioning Disclosure:** TerraNexus AI's tomato leaf vision model is an **experimental crop screening classifier with uncertainty abstention**, **not** a dependable standalone agricultural diagnostic tool. It never prescribes pesticides or chemical dosages.

### 1.1 Dataset Split, Deduplication & Denominator Verification
- **Source Dataset:** `Project-AgML/plant_doc_classification` (CC BY 4.0, Singh et al., 2020), tomato subset (`744` raw images).
- **Perceptual Deduplication:** dHash audit removed `18` exact duplicate pairs and `5` near-duplicate pairs (Hamming distance `<= 6`), yielding **`721` unique clustered images**.
- **Stratified Split:** `train = 469`, `val = 107`, **`test = 145`** (untouched held-out set, locked by SHA-256 hashes in `plantdoc_test_manifest.json`).
- **Active Classes:** `9` tomato classes present in PlantDoc (`Target_Spot` is completely absent in PlantDoc vs. `10` classes in PlantVillage).
- **Selection Discipline (No Test-Set Leakage):** Hyperparameter `C`, temperature scaling (`T`), and candidate selection were determined strictly on `train`/`val` (`val` Macro F1: Baseline A `0.2157`, **Candidate C `0.3992` [Selected & Deployed]**, Candidate D `0.3933` [Unselected Comparison]). Rejection thresholds (`confidence < 0.55` or normalized `entropy > 0.72`) were fixed a priori from Milestone 3.

### 1.2 Exact Held-Out Test Metrics & Denominators (`n = 145`)

| Candidate | Status | Overall Acc (`correct / 145`) | Balanced Acc (9-Class Mean Recall) | Macro F1 | ECE (↓) | Coverage (`accepted / 145`) | Selective Acc (`correct_acc / accepted`) | p50 Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **A. Baseline MobileNetV2 ONNX** | Preserved Baseline | `53/145 = 36.55%` | `32.29%` | `0.2713` | `0.4100` | `112/145 = 77.24%` | `39/112 = 34.82%` | `1.99 ms` |
| **B. Baseline + ExG Pre-Crop** | Unselected | `51/145 = 35.17%` | `31.37%` | `0.2574` | `0.4075` | `114/145 = 78.62%` | `40/114 = 35.09%` | `13.97 ms` |
| **C. Field Transfer Head (`T=0.663`)** | **DEPLOYED (Val-Selected)** | **`60/145 = 41.38%`** | **`37.22%`** | **`0.3432`** | **`0.1198`** | **`44/145 = 30.34%`** | **`32/44 = 72.73%`** | **`2.04 ms`** |
| **D. 2-View Full+ExG (`T=0.659`)** | **Unselected Comparison** | `61/145 = 42.07%` | `38.23%` | `0.3536` | `0.1197` | `44/145 = 30.34%` | `33/44 = 75.00%` | `15.82 ms` |

- **Why Candidate C Remains Deployed:** Candidate C won on validation Macro F1 (`0.3992` vs. `0.3933`) and runs `7.75×` faster (`2.04 ms` vs. `15.82 ms`). Candidate D's `+0.69%` higher held-out test accuracy represents exactly **1 additional image out of 145** (`61` vs. `60`, specifically `1` extra `Tomato_mosaic_virus` sample) and must **not** trigger post-hoc test-set model switching.
- **Joint Metric Requirement:** `72.73%` selective accuracy applies **only** to the `30.34%` (`44/145`) of field images passing the abstention gate; the remaining `69.66%` (`101/145`) are safely flagged as uncertain for manual inspection. Selective accuracy is never presented without coverage and overall accuracy (`41.38%`).

### 1.3 Root-Cause Diagnosis of Field Performance Limitations (Supported by Confusion Matrix)

| Class (`n=145` Test) | Support | Candidate C Recall | Primary Confusion Pattern in Test Matrix | Supported Root Cause |
|---|---:|---:|---|---|
| `Spider_mites` | `2` | `0.00%` (`0/2`) | Both predicted as `TYLCV` (`2/2`) | Extreme class scarcity (`n=2` test, minimal train rows); fine stippling lost at `224×224` resolution. |
| `Bacterial_spot` | `21` | `9.52%` (`2/21`) | Confused with `Septoria_leaf_spot` (`6`) & `Early_blight` (`5`) | Visual symptom overlap (small dark necrotic foliar lesions under uncontrolled field lighting). |
| `Leaf_Mold` | `18` | `16.67%` (`3/18`) | Confused with `Late_blight` (`5`), `TYLCV` (`3`), `healthy` (`3`) | Underside fungal fuzz vs. upper-surface yellowing; frozen PlantVillage backbone misses field texture. |
| `Early_blight` | `17` | `23.53%` (`4/17`) | Confused with `Bacterial_spot` (`5`), `Late_blight` (`3`), `TYLCV` (`3`) | Overlapping necrotic lesion morphology + cluttered multi-leaf field backgrounds. |
| `Tomato_mosaic_virus` | `11` | `27.27%` (`3/11`) | Confused with `healthy` (`3`), `Leaf_Mold` (`2`) | Subtle leaf mottling masked by specular glare / shadow variation. |
| `Late_blight` | `21` | `57.14%` (`12/21`) | Scattered (`2` each across 4 classes) | Moderate separability when large water-soaked lesions are visible. |
| `Septoria_leaf_spot` | `28` | `60.71%` (`17/28`) | Confused with `Bacterial_spot` (`5`) | Largest support class (`28`), still overlaps with bacterial necrotic spotting. |
| `healthy` | `13` | `61.54%` (`8/13`) | Confused with `Tomato_mosaic_virus` (`2`) | Field dust, shadows, and partial senescence mimic mild chlorosis. |
| `Tomato_Yellow_Leaf_Curl_Virus` | `14` | `78.57%` (`11/14`) | Strongest recall | Distinct macro-level leaf curling and yellowing survive `224×224` downsampling. |

**Key Scientific Finding:** The performance ceiling (`41.38%` overall) is driven primarily by **studio-to-field domain shift** (frozen MobileNetV2 features trained on detached single PlantVillage leaves), **small field training size & class imbalance** (`469` train rows; `Spider_mites` severely underrepresented; `Target_Spot` missing), **high visual overlap among necrotic foliar diseases**, and **honest calibration** (temperature scaling reduces ECE from `0.4100` to `0.1198`, trading coverage for selective reliability).

---

## 2. Valid Protocol for Any Future Model Improvement (Preserving Current Model)

Any future model candidate (not authorized for production replacement without separate approval) must follow:
1. **Locked Test Preservation:** Never tune hyperparameters, data augmentation, or thresholds on the locked `n=145` PlantDoc test manifest (`plantdoc_test_manifest.json`).
2. **Independent Field Evaluation:** Collect an independent local Al Dhafra greenhouse tomato photo set (`>= 100` labeled leaves verified by an agronomist) for out-of-distribution evaluation.
3. **Architecture & Training Candidates:** Evaluate end-to-end fine-tuning with leaf-segmentation preprocessing, class-balanced focal loss, and higher-resolution input (`320×320` or patch tiling for mites/spots) using `k`-fold stratified cross-validation on `train+val` only.
4. **Mandatory Reporting:** Report overall accuracy, balanced accuracy, Macro F1, per-class recall, ECE, and full risk–coverage curves (`coverage` at `20%–100%`). Never promise a target accuracy without measured held-out evidence.

---

## 3. Remaining Physical Validation — Precise Execution Protocol (PENDING)

> **Status Disclosure:** None of the three physical experiments below have been executed yet. If the team cannot complete them before the 19 December 2026 submission deadline, this limitation is preserved explicitly in `FINAL_SUBMISSION.md` and `docs/EVIDENCE_REGISTER.md`.

### 3.1 Required Materials
- Existing verified Arduino Uno R3 (`COM6`, `115200 baud`) + USB cable + Windows 11 laptop with TerraNexus AI (`v2.0.0-software`).
- Capacitive soil moisture sensor v1.2 (or existing verified `A0` soil probe) + DHT11/DHT22 (`D2`).
- **Two identical tomato pots (or soil containers)** with the same local sandy-loam potting mix (`Pot A — Fixed Schedule Control`, `Pot B — TerraNexus Guided`).
- **Graduated measuring cylinder or kitchen scale (`±1 mL` / `±1 g` precision)**, clean water container, and digital stopwatch/phone timer.
- Dry soil sample (air-dried 48h) and saturated/field-capacity soil sample (watered until drainage stops, rested 30 min).

### 3.2 Experiment 1 — Physical Two-Point `COM6` Soil Calibration
1. Run `LAUNCH_CALIBRATION_WIZARD.bat` on Windows (works with existing Milestone 3 firmware via backend software calibration, or after optional `TerraNode_UNO.ino` upload).
2. **Dry Point (`CAL_DRY`):** Insert clean, dry probe into air-dried local soil to marked depth (`5 cm`); wait `60 s` for stabilization; record `10` consecutive raw ADC readings and compute median (`ADC_DRY`).
3. **Wet Point (`CAL_WET`):** Insert probe to the exact same `5 cm` depth in drained field-capacity soil; wait `60 s`; record `10` consecutive raw ADC readings and compute median (`ADC_WET`).
4. **Acceptance Criteria:** `|ADC_DRY - ADC_WET| >= 120` counts; standard deviation of `10` readings `<= 15` ADC counts at each point; rail-fault flags (`<= 5` or `>= 1018`) absent; calibration JSON exported and verified to persist across USB reconnect.
5. **Important Unit Note:** The resulting `0–100%` value is a **relative soil moisture calibration index**, not laboratory gravimetric/volumetric water content (`m³/m³`).

### 3.3 Experiment 2 — 30–60 Minute Arduino Uno `COM6` Reliability Soak Test
1. Keep Arduino Uno connected on `COM6` in stable ambient conditions for **`30` to `60` continuous minutes** (`>= 900` expected packets at `0.5 Hz` or `>= 1,800` at `1 Hz`).
2. Start reliability recording via `/hardware-setup` (`POST /api/hardware/reliability/record/start`) and stop at minute `30` or `60`, exporting CSV + summary JSON.
3. **Acceptance Criteria:** Packet loss `< 1.0%`, JSON parse errors `= 0`, duplicate sequence IDs `= 0`, unexpected serial disconnects `= 0`, soil ADC drift `< 20` counts under undisturbed moisture, and DHT temperature/RH readings within physical bounds (`0–55°C`, `5–99% RH`).

### 3.4 Experiment 3 — Measured Physical `mL` Paired Irrigation Trial (72-Hour Benchtop Test)
1. **Baseline Comparison:**
   - **Pot A (Control — Fixed Schedule):** Apply fixed manual volume (e.g., `150 mL` every `24 h` regardless of soil reading).
   - **Pot B (Treatment — TerraNexus Guided):** Check calibrated soil moisture index and Air VPD every `12 h`; irrigate **only** when TerraNexus proposes water, applying the exact human-approved `mL` volume via graduated cylinder and logging every event in `/irrigation` (`POST /api/experiments/irrigation`).
2. **Data Recording Template (CSV / `/irrigation` Logger):**

| Timestamp (ISO-8601) | Pot (`A_Control` / `B_TerraNexus`) | Pre-Irrigation Soil ADC | Pre-Irrigation Calibrated % | Air Temp (°C) | RH (%) | Air VPD (kPa) | Proposed Volume (mL) | Actual Applied Volume (mL) | Post-30min Soil % | Visible Leaf Turgor / Notes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `YYYY-MM-DDTHH:MM` | `A_Control` | | | | | | `N/A` | | | |
| `YYYY-MM-DDTHH:MM` | `B_TerraNexus` | | | | | | | | | |

3. **Acceptance Criteria & Analysis Procedure:**
   - Export paired records via `GET /api/experiments/irrigation/export?format=csv`.
   - Compute total water applied (`V_A`, `V_B` in `mL`), relative difference `(V_A - V_B) / V_A`, moisture stability (time spent within target `[45%, 70%]` index band), and zero visible wilting/stress events in Pot B.
   - **No Extrapolation Rule:** Report the exact `72 h` measured `mL` difference strictly as a **benchtop pot-trial measurement**; never extrapolate a 3-day pot test into annual hectare-scale farm savings without explicitly stating all scaling assumptions.
