# TerraNexus AI — Technical & Scientific Validation Report

**Project:** TerraNexus AI — Multimodal Agricultural Intelligence & Predictive Water-Management Platform  
**Team:** The Elites | **Track:** Environment (Tatweer Hackathon Edition 2, Al Dhafra, UAE)  
**Tagline:** *Every drop matters. Every plant understood.*  
**Date:** December 15, 2026

---

## 1. Engineering Pivot & Methodological Framing

Following academic supervisor feedback that mobile robotic soil sampling is inefficient for continuous multi-zone monitoring, Team The Elites pivoted the working core to **TerraNode UNO** — a scalable stationary environmental sensing architecture integrated with local CPU computer vision, explainable multimodal evidence fusion, and constrained water allocation optimization — while preserving **TerraScout X1** robotics on `/robot` as an optional future inspection module.

All validation results below strictly distinguish between:
- **Verified Physical Hardware Measurements** (captured on the team leader's Windows laptop over USB `COM6` at `115200` baud),
- **Reproducible Offline ML Evaluations** (executed on CPU with ONNX Runtime against held-out PlantVillage and full PlantDoc tomato field datasets),
- **Controlled Simulated Experiments** (identical-assumption irrigation strategy comparisons citing FAO-56 and the UAE National Guideline for Efficient Irrigation), and
- **Roadmap Capabilities** (not yet implemented or field-tested).

---

## 2. Physical Serial Communication Reliability (Arduino Uno — COM6)

### 2.1 Firmware Compilation Verification (`arduino-cli`, `arduino:avr:uno`)

| Sketch | Flash Used / 32,256 B | SRAM Used / 2,048 B | Status |
|---|---|---|---|
| `TerraNode_UNO.ino` (integrated core) | 7,874 B (24%) | 323 B (15%) | PASS |
| `01_UNO_Soil_Moisture_Test.ino` | 3,702 B (11%) | 200 B (9%) | PASS |
| `02_UNO_DHT_Sensor_Test.ino` | 5,306 B (16%) | 219 B (10%) | PASS |
| `03_UNO_LDR_Light_Test.ino` | 2,202 B (6%) | 188 B (9%) | PASS |
| `04_UNO_Relay_LED_Test.ino` | 4,140 B (12%) | 208 B (10%) | PASS |

### 2.2 Genuine Physical USB Serial Verification (`COM6`, `115200` baud, Protocol `2.0-uno`)

Captured on the team leader's Windows laptop (`device_id: terranode-uno-01`, assigned to **Zone B — Tomatoes**, **Plant T-01**):

| Metric | Observed Physical Value |
|---|---|
| Received packets (Session A snapshot) | **34** |
| Duplicate packets | **0** |
| JSON parsing errors | **0** |
| Serial reconnects | **0** |
| Freshness at observation | **1.0 s** |
| Snapshot temperature / humidity | **26.7°C** / **64.0% RH** |
| Snapshot soil moisture raw ADC | **613** (`soil_moisture_percent: null` — `UNCALIBRATED`) |
| Calculated Air VPD (Tetens) | **1.261 kPa** |

**Sequential Recorded Observations (Session A, Sequences 17–21):**

| Sequence | Soil Raw ADC | Soil % | Air Temp (°C) | Relative Humidity (%) | Computed VPD (kPa) | Quality |
|---:|---:|---|---:|---:|---:|---|
| 17 | 591 | `null` | 30.1 | 85.0 | 0.640 | `UNCALIBRATED` |
| 18 | 559 | `null` | 31.5 | 87.0 | 0.601 | `UNCALIBRATED` |
| 19 | 528 | `null` | 32.4 | 88.0 | 0.584 | `UNCALIBRATED` |
| 20 | 605 | `null` | 32.5 | 88.0 | 0.587 | `UNCALIBRATED` |
| 21 | 612 | `null` | 32.5 | 88.0 | 0.587 | `UNCALIBRATED` |

A second raw NDJSON capture (Session B, `2026-12-15T11:34:46Z`–`11:35:32Z`) recorded the `BOOT` ACK (`TERRANODE_UNO_READY`) and 15 continuous 2.5-second frames (`sequence_id` 4–18, `uptime_ms` 10008–45008, `soil_moisture_raw` 612–613, `22.6°C`, `62–63% RH`, VPD `1.015 kPa`). Both sessions are preserved verbatim in `evidence/TerraNexus_AI_Physical_Evidence.json` and replayed under the explicit banner **`RECORDED PHYSICAL HARDWARE SESSION — COM6`**.

---

## 3. Missing, Uncalibrated & Stale Sensor Safeguards

- **No silent simulation fallback in physical mode:** When `operatingMode == "physical"` and no fresh hardware link exists, `/api/zones` and `/api/dashboard/summary` return `null` for unmeasured channels (`EC`, `pH`, `NPK`, `light_raw`, `water_level_raw`).
- **Uncalibrated moisture honesty:** Until two-point calibration (`dry_raw != wet_raw`) is stored in Uno EEPROM and SQLite `sensor_calibrations`, `soil_moisture_percent` is strictly emitted as `null` (`sensor_quality: "UNCALIBRATED"`).
- **Staleness & anomaly detection:** Readings older than `12.0 s` trigger `is_stale: true`; rail-stuck ADC values (`0` or `1023` for >=8 consecutive readings) and `>4°C / 3σ` temperature spikes raise explicit diagnostics.

---

## 4. Two-Point Soil Moisture Calibration & VPD Verification

### 4.1 Relative Two-Point Calibration Methodology
Given operator-recorded dry soil ADC (`dry_raw`) and moist soil ADC (`wet_raw`), relative moisture index is:

$$\text{Moisture}_{\text{rel}}(\%) = \text{clip}\!\left(\frac{\text{dry\_raw} - \text{raw}}{\text{dry\_raw} - \text{wet\_raw}} \times 100,\; 0,\; 100\right)$$

**Methodological boundary:** This index reflects *relative* probe response in the target substrate and is **never** equated to laboratory volumetric water content (VWC, \(\text{m}^3/\text{m}^3\)) or absolute irrigation volume without soil-specific gravimetric calibration, bulk density, and root-zone depth parameters (FAO-56).

### 4.2 Air Vapour Pressure Deficit (Tetens Equation Verification)
Following FAO Irrigation and Drainage Paper 56 (Eq. 11 & 17):

$$e_s(T) = 0.6108 \exp\!\left(\frac{17.27\,T}{T + 237.3}\right), \qquad \text{VPD} = e_s(T)\left(1 - \frac{\text{RH}}{100}\right)$$

- At `26.7°C`, `64.0% RH`: \(e_s = 3.503\,\text{kPa} \Rightarrow \text{VPD} = 3.503 \times 0.36 = \mathbf{1.261\,\text{kPa}}\) (verified exact).
- At `22.6°C`, `63.0% RH`: \(e_s = 2.743\,\text{kPa} \Rightarrow \text{VPD} = 2.743 \times 0.37 = \mathbf{1.015\,\text{kPa}}\) (verified exact).

---

## 5. Computer Vision Evaluation & Cross-Domain Limitations

**Model Provenance:** Pretrained `neghani/plantvillage-mobilenetv2` (Apache-2.0 license), exported to dual-output CPU ONNX (`tomato_mobilenetv2.onnx`, 8.8 MB: `logits` + `1280×7×7` feature map for Class Activation Mapping). **Team The Elites did not train this backbone from scratch**; we exported, verified, added CAM explainability, added uncertainty rejection, and integrated it into multimodal evidence fusion.

| Evaluation Benchmark | Samples | Classes | Accuracy | Macro F1 | CPU p50 Latency |
|---|---:|---:|---:|---:|---:|
| **PlantVillage Tomato Held-Out** (`split=test`) | 200 | 10 | **99.00%** | **0.9900** | **2.04 ms** |
| **PlantDoc Independent Field Tomato** (`split=train`, full mapped subset) | 744 | 9 | **30.11%** | **0.2109** | **2.69 ms** |

**PlantDoc Per-Class Support (Audited):** `Septoria_leaf_spot` (150), `Late_blight` (111), `Bacterial_spot` (110), `Leaf_Mold` (91), `Early_blight` (88), `Tomato_Yellow_Leaf_Curl_Virus` (75), `healthy` (63), `Tomato_mosaic_virus` (54), `Spider_mites` (2). `Target_Spot` is absent in PlantDoc.

**Scientific Interpretation:** The drop from 99.00% on clean lab backgrounds to 30.11% accuracy / 0.2109 Macro F1 across 744 cluttered field images quantifies severe **lab-to-field domain shift**. TerraNexus AI explicitly mitigates overconfident failure through:
1. Confidence rejection (`< 55%`) and normalized entropy rejection (`> 0.72`),
2. Visual CAM heatmaps showing which leaf regions drove the score,
3. Multimodal evidence fusion checking agreement against live temperature, humidity, VPD, and soil conditions, and
4. Preliminary-screening framing requiring agronomist/farmer verification.

---

## 6. Controlled Simulated Irrigation Optimization Benchmark

Methodologically grounded in **FAO Irrigation and Drainage Paper 56** crop coefficients ($K_c$: seedling 0.65, vegetative 0.90, flowering 1.15, fruiting 1.20, mature 0.85) and the **UAE National Guideline for Efficient Irrigation** (water-budget awareness for arid sandy-loam cultivation).

**Controlled 4-Zone Simulated Scenario** (identical initial states, 12-hour horizon, VPD = `1.261 kPa`, total computed zone demand = `3,991.1 L`):
- Zone A (Date Palms, mature, 34% vs 35–55%), Zone B (Tomatoes T-01, fruiting, 36% vs 48–68%), Zone C (Cucumbers, flowering, 54% vs 50–72%), Zone D (Peppers, vegetative, 41% vs 45–65%).

| Strategy | Budget Cap (L) | Respects Budget? | Simulated Water Used (L) | Over-Application (L) | Stress-Weighted Unmet Score (Lower = Better) |
|---|---:|---|---:|---:|---:|
| **Fixed 15-min Timer** (unconditional) | N/A | No | 960.0 | Applies to wet Zone C (210 L) | Ignores crop stress & moisture |
| **Threshold-Based Refill** (unconstrained) | N/A | No | 4,363.4 | **872.7** | 575.5 (exceeds budget by >7×) |
| **Equal Budget Split** | 250 / 400 / 600 | Yes | 250 / 400 / 600 | 0.0 | 5,652.9 / 5,442.6 / 5,162.2 |
| **SciPy HiGHS Constrained LP** | 250 / 400 / 600 | **Yes** | 250 / 400 / 600 | **0.0** | **5,415.4 / 5,062.6 / 4,592.2** (-4.2% to -11.0% stress vs Equal) |

**Strict Disclosure:** These are **simulated scenario outcomes** using assumed sandy-loam available water capacity (`1.4 L/m²` per 1% relative moisture per meter root depth). Real-world water savings are **not claimed** and require calibrated VWC sensors and flow-metered field trials.

---

## 7. Offline Operation, Security & Human-Approval Boundaries

- **100% Local Execution:** FastAPI backend, SQLite persistence, PySerial gateway, ONNX CPU inference, SciPy HiGHS solver, and deterministic bilingual AI Agronomist run offline on a standard Windows 11 laptop without paid cloud APIs.
- **Safety & RBAC:** Operator vs Read-Only Viewer roles (`HTTPOnly` session cookie + Bearer fallback), separate robot device tokens, optional Uno relay disabled by default (`#define ENABLE_RELAY 0`, boots OFF), and explicit human approval required for all irrigation proposals.
- **Automated Test Verification:** `19/19` backend pytest tests passing; `15/15` Next.js production routes compiling cleanly.
