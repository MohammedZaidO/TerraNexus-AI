# TerraNexus AI 2.0 — Final Submission Evidence Hub (Development Branch)

> **Frozen Milestone 3 Baseline**: [`v1.0.0-milestone3`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v1.0.0-milestone3) (`ad62c41`) remains untouched on `main`.
> **Official Milestone 3 Demo Video**: [https://youtu.be/XFVKTUw3sGo](https://youtu.be/XFVKTUw3sGo)

## 1. Audited Field Tomato Computer Vision Benchmark (CPU-Only, Zero Paid GPU)

Evaluated across **identical untouched deduplicated PlantDoc tomato field samples (`n=145`, 9 mapped classes)** after perceptual dHash audit removed `18` exact duplicate pairs and `5` near-duplicate pairs (`744` raw rows → `721` unique clusters → `469` train / `107` val / `145` untouched test). Original `tomato_mobilenetv2.onnx` (`8.8 MB`, Apache-2.0) is preserved untouched.

| Candidate (Identical Fixed Test Set, `n=145`) | Accuracy | Macro F1 | ECE (↓ Better) | Abstention Rate | Selective Acc (↑ Accepted) |
|---|---:|---:|---:|---:|---:|
| **A. Preserved Baseline MobileNetV2 ONNX** | `36.55%` | `0.2713` | `0.4100` | `22.76%` | `34.82%` |
| **B. Baseline + ExG Leaf Pre-Crop** | `35.17%` | `0.2574` | `0.4075` | — | — |
| **C. Field-Adapted Transfer Head + Temp (`T=0.663`)** | `41.38%` | `0.3432` | `0.1198` | `69.66%` | `72.73%` |
| **D. 2-View (Full + ExG) Transfer + Temp (`T=0.659`)** | **`42.07%`** | **`0.3536`** | **`0.1197` (-71%)** | `69.66%` | **`75.00%` (+40.2 pts)** |

- Manifest: `backend/ml/models/plantdoc_test_manifest.json`
- Full per-class metrics & confusion matrices: `backend/ml/models/field_cv_benchmark.json`
- Reproducible script: `ml/audit_and_benchmark_field_cv.py`

## 2. Physical Hardware Reliability & Simple Windows Calibration Wizard
- **Firmware (`TerraNode_UNO.ino`)**: Zero-heap static-buffer insertion-sort trimmed-median ADC filtering (`8072 bytes / 25%` flash, `323 bytes / 15%` SRAM).
- **Gateway (`serial_gateway.py`)**: Sequence-gap packet loss, inter-packet jitter, 5-sample rolling ADC median, potential rail-fault warnings (`<=5` / `>=1018`, explicitly non-definitive), 30–60 min reliability recording + CSV/JSON export, and `PING`-based EEPROM persistence verification.
- **One-Click Windows Launcher**: Double-click `LAUNCH_CALIBRATION_WIZARD.bat` → opens `/hardware-setup#wizard`.

## 3. Controlled Irrigation Experiment Logger & FAO-56 SciPy Optimizer
- Dedicated SQLite table (`irrigation_experiment_entries`) + `/irrigation` panel logging actual water applied (`mL`), soil ADC/% before & after, air temp, RH, and VPD across **Fixed-Schedule**, **Soil-Threshold**, and **TerraNexus-Guided** treatments (strictly separate from simulated multi-zone forecasts).
- Enhanced `irrigation_optimizer.py` with FAO-56 Table 12 Tomato \(K_c\) (`0.60 / 0.88 / 1.15 / 0.80`), configurable AED water & pumping electricity costs, 5 sensitivity scenarios, and explicit disclosure that Air VPD alone is not complete Penman-Monteith \(ET_0\).

## 4. Temporal Multimodal Fusion & 6-Part Bilingual AI Agronomist
- `multimodal.py`: `rule_based_evidence_fusion_v2` separating `measured_observations`, `model_predictions`, `temporal_risk_trend`, and `prioritized_actions` (never claims to be an end-to-end neural multimodal model).
- `assistant.py` & `/assistant`: 6-part bilingual EN/AR RTL reasoning cards + 1-click printable/downloadable Bilingual Farm Report.

## 5. Vercel-Only Public Demo, Commercial Scalability & External Validation
- **Vercel Public Demo Guide**: [`docs/VERCEL_DEPLOYMENT_GUIDE.md`](docs/VERCEL_DEPLOYMENT_GUIDE.md) (`NEXT_PUBLIC_DEMO_MODE=vercel_static`, real browser ONNX WASM + client-side FAO-56 LP + recorded COM6 evidence; local Windows COM6 untouched).
- **Commercial Viability (AED)**: [`docs/COMMERCIAL_SCALABILITY_AED.md`](docs/COMMERCIAL_SCALABILITY_AED.md) + interactive `/analytics` calculator.
- **4-Week Al Dhafra Pilot Proposal**: [`docs/AL_DHAFRA_PILOT_PROPOSAL.md`](docs/AL_DHAFRA_PILOT_PROPOSAL.md).
- **External-User Validation**: [`EXTERNAL_USER_TESTING.md`](EXTERNAL_USER_TESTING.md) (intentionally unfilled until genuine participant feedback is supplied).
