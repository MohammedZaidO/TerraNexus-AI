# TerraNexus AI

**Stationary Multimodal Agricultural Intelligence Platform** for arid-zone precision farming in **Al Dhafra, UAE**, built by **Team The Elites** for **Tatweer Hackathon Edition 2 — Environment Track**.

![TerraNexus AI System Architecture](docs/TerraNexus_AI_Architecture.svg)

---

## Official Live Public Demo & Demonstration Video

> **[Launch TerraNexus AI 2.0 Live Public Demo (Vercel)](https://terra-nexus-ai.vercel.app/)** — zero login, zero paid APIs, real browser ONNX WASM inference, client-side FAO-56 LP irrigation & recorded `COM6` evidence.
>
> **[Watch the TerraNexus AI Milestone 3 Demonstration on YouTube](https://youtu.be/XFVKTUw3sGo)**
>
> **Direct URLs:** https://terra-nexus-ai.vercel.app/ | https://youtu.be/XFVKTUw3sGo

- **Repository 1080p MP4**: [`docs/video/TerraNexus_AI_Milestone3_Demo_1080p.mp4`](docs/video/TerraNexus_AI_Milestone3_Demo_1080p.mp4) (`1920x1080`, `30 fps`, H.264 + AAC, burned-in English subtitles)
- **English Subtitles (`.srt`)**: [`docs/video/TerraNexus_AI_Demo_Subtitles.srt`](docs/video/TerraNexus_AI_Demo_Subtitles.srt)
- **Voiceover Script**: [`docs/video/TerraNexus_AI_Voiceover_Script.md`](docs/video/TerraNexus_AI_Voiceover_Script.md)
- **Reproducible Video Builder & Physical Clip Splice**: [`scripts/video/build_demo_video.py`](scripts/video/build_demo_video.py) and [`scripts/video/append_physical_footage.py`](scripts/video/append_physical_footage.py)

---

## Milestone 3 Stationary Working Core

Following technical feedback from our university professor, Milestone 3 focuses on a **reliable, stationary, USB-connected multimodal core** that operates 100% locally on a Windows 11 CPU laptop without requiring ESP32 radios, Bluetooth, MQTT brokers, paid cloud APIs, or robotics assembly — while preserving all **TerraScout X1** robotics work for the December 19 final submission.

### Core Subsystems
1. **TerraNode UNO Hardware & USB Serial Gateway** (`firmware/arduino-uno/TerraNode_UNO/TerraNode_UNO.ino` + `backend/app/hal/serial_gateway.py`):
   - Arduino Uno (`115200 baud`, NDJSON schema `2.0-uno`), DHT11/DHT22 air temperature & humidity (`D2`), 8-sample averaged soil moisture ADC (`A0`), EEPROM-backed two-point dry/wet calibration (`CAL_DRY` / `CAL_WET`), sequence deduplication, reboot detection, and strict `null` reporting for unmeasured channels.
2. **Real CPU ONNX Tomato Disease Vision + CAM Explainability** (`backend/ml/models/tomato_mobilenetv2.onnx`):
   - Exported dual-output MobileNetV2 ONNX (`neghani/plantvillage-mobilenetv2`, Apache-2.0) running locally via ONNX Runtime CPU (`~2–3 ms` p50) with Class Activation Map (CAM) heatmaps and confidence/entropy rejection thresholds (`< 0.55` confidence or `> 0.72` normalized entropy).
3. **Environmental Intelligence & Multimodal Fusion**:
   - Tetens Vapor Pressure Deficit (VPD, kPa), OLS soil drying slope, and explainable multimodal conflict detection combining live Arduino readings with tomato leaf vision screening for **Plant T-01, Zone B**.
4. **SciPy HiGHS Multi-Zone Irrigation Optimizer**:
   - Constrained linear programming (`scipy.optimize.linprog(..., method="highs")`) aligned methodologically with **FAO Irrigation and Drainage Paper 56** and the **UAE National Guideline for Efficient Irrigation**, with explicit human operator approval gates.
5. **Bilingual (English / Arabic RTL) Agronomist & Dual Farmer/Expert UI**:
   - Runs 100% offline by default grounded in live sensor readings, with optional local Ollama or OpenAI-compatible LLM integration.

---

## Verified Physical Hardware Session (`COM6`)

Captured on the team leader's Windows 11 laptop with a physical Arduino Uno running `TerraNode_UNO.ino`:

| Metric | Verified Physical Value |
|---|---|
| Device ID & Port | `terranode-uno-01` on `COM6` @ `115200 baud` |
| Serial Reliability | `34` packets received, `0` duplicates, `0` parse errors, `0` reconnects |
| Air Temperature & Humidity | `26.7 °C`, `64.0% RH` |
| Air VPD (Tetens) | `1.261 kPa` |
| Soil Moisture Raw ADC | `613` (`UNCALIBRATED` — relative % honestly withheld until 2-point calibration) |
| Live Freshness | `1 s` |

- **Reproducible Evidence Replay**: Click **Load Recorded COM6 Replay** on `/hardware-setup` (or `POST /api/serial/replay/load`) to load [`evidence/TerraNexus_AI_Physical_Evidence.json`](evidence/TerraNexus_AI_Physical_Evidence.json) under the explicit banner **`RECORDED PHYSICAL HARDWARE SESSION — COM6`** (`is_replay: true`, `connected: false` — never labeled as currently connected live hardware).

---

## Audited Tomato Disease Model Evaluation

| Evaluation Dataset | Samples | Mapped Classes | Accuracy | Macro F1 | Weighted F1 | CPU p50 Latency |
|---|---:|---:|---:|---:|---:|---:|
| **PlantVillage Held-Out** (dHash deduplicated) | 200 | 10 | **99.00%** | **0.9900** | **0.9900** | 2.04 ms |
| **PlantDoc Field Subset** (`Project-AgML/plant_doc_classification`, full `train` split) | 744 | 9 | **30.11%** | **0.2109** | **0.2512** | 2.69 ms |

### TerraNexus AI 2.0 Audited Field CV Benchmark (`n=145` Fixed Deduplicated PlantDoc Test Split)
Perceptual dHash deduplication removed `18` exact + `5` near-duplicate pairs (`744` → `721` unique clusters: `469` train / `107` val / `145` untouched test). Hyperparameter `C`, temperature scaling, and candidate winner (`Candidate C`, val Macro F1 `0.3992` vs. `D` `0.3933`, `A` `0.2157`) were selected **strictly on train/validation data**; rejection thresholds (`confidence < 0.55` or `normalized_entropy > 0.72`) were fixed a priori from Milestone 3:

| Model (`n=145` Fixed Untouched PlantDoc Test Set) | Status | Overall Field Accuracy | Macro F1 | ECE (↓) | Prediction Coverage | Selective Accuracy (Accepted Only) |
|---|---|---:|---:|---:|---:|---:|
| **A. Preserved Baseline MobileNetV2 ONNX** | Baseline | `36.55%` | `0.2713` | `0.4100` | `77.24%` | `34.82%` |
| **C. Field Transfer Head + Temp (`T=0.663`)** | **Deployed (Val-Selected)** | **`41.38%`** | **`0.3432`** | **`0.1198`** | **`30.34%`** | **`72.73%`** |
| **D. 2-View (Full+ExG) Transfer + Temp (`T=0.659`)** | Unselected Comparison | `42.07%` | `0.3536` | `0.1197` | `30.34%` | `75.00%` |

*Transparency note*: Predictions are **suspected screening classifications**, not definitive agronomic diagnoses. **Candidate C (`field_adapted_head.npz` / `field_adapted_head.json`, `T=0.663`, `use_exg_2view=false`) is the deployed production model** selected strictly on validation Macro F1 (`0.3992` vs. Candidate D `0.3933`); its held-out metrics are **`41.38%` overall field accuracy, `72.73%` selective accuracy (accepted predictions only), and `30.34%` prediction coverage**. Candidate D (`42.07%` overall / `75.00%` selective / `30.34%` coverage) is reported strictly as an unselected benchmark comparison and was never selected using the held-out test set. See [`docs/TERRANEXUS_2_0_EVIDENCE_HUB.md`](docs/TERRANEXUS_2_0_EVIDENCE_HUB.md) for the full audit.

---

## Quick Start (Windows 11 — No Docker or MQTT Required)

1. Install **Python 3.10+** and **Node.js 18+**.
2. Double-click **`SETUP_WINDOWS.bat`** (one-time: creates `backend\.venv`, installs FastAPI/PySerial/ONNX Runtime/SciPy, builds Next.js, generates local `.env` files).
3. Double-click **`START_TERRANEXUS.bat`** (launches Backend `:8000` and Frontend `:3000` and opens `http://localhost:3000`), or double-click **`LAUNCH_CALIBRATION_WIZARD.bat`** to jump straight to `http://localhost:3000/hardware-setup#wizard`.
4. Double-click **`STOP_TERRANEXUS.bat`** when finished to stop both servers and release the COM port.

### Safe Arduino Uno Firmware Update (Without Damaging Your Working `COM6` Setup)
- **Works Immediately Without Reflashing**: The TerraNexus 2.0 Calibration Wizard and reliability logger work with your **existing Milestone 3 `COM6` Arduino Uno firmware** immediately (via backend software calibration fallback and packet monitoring).
- **Optional Safe Update to Trimmed-Median ADC Firmware** (`firmware/arduino-uno/TerraNode_UNO/TerraNode_UNO.ino` — same pinout `A0` soil, `D2` DHT, `115200 baud`, zero wiring changes):
  1. Run **`STOP_TERRANEXUS.bat`** so `COM6` is completely released.
  2. Do **not** touch any wiring (`A0`, `D2`, `5V`, `GND` remain identical) and do **not** flash anything from `firmware/terrascout-*`.
  3. Open **Arduino IDE** → open `firmware/arduino-uno/TerraNode_UNO/TerraNode_UNO.ino` → verify **Board: Arduino Uno** and **Port: COM6**.
  4. Click **Verify** (must compile cleanly: `~8072 B / 25%` flash, `~323 B / 15%` SRAM), then click **Upload**.
  5. **Close Arduino IDE Serial Monitor** completely.
  6. Run **`LAUNCH_CALIBRATION_WIZARD.bat`** and verify `COM6` packets arrive with `0` parse errors.
- **Recoverable Fallback**: The verified Milestone 3 firmware and full working stack remain frozen on Git tag [`v1.0.0-milestone3`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v1.0.0-milestone3).

### Vercel Hobby Public Demonstration Mode (Frontend-Only, Zero Paid APIs)
Deploy `MohammedZaidO/TerraNexus-AI` directly on Vercel Hobby with **Root Directory: `frontend`**, **Framework: Next.js**, **Node.js: `20.x`**, and **`NEXT_PUBLIC_DEMO_MODE=vercel_static`**. Runs real browser ONNX WASM inference, client-side FAO-56 / VPD / LP math, and recorded `COM6` evidence without requiring a backend server or API keys. See [`docs/VERCEL_DEPLOYMENT_GUIDE.md`](docs/VERCEL_DEPLOYMENT_GUIDE.md).

### Linux / macOS Development
```bash
# Backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```
- **Local Sign-In**: Credentials are configured via local `.env` or auto-generated in `.terranexus-lab-secrets.env` (never committed).
- **Arduino Uno Setup**: Flash [`firmware/arduino-uno/TerraNode_UNO/TerraNode_UNO.ino`](firmware/arduino-uno/TerraNode_UNO/TerraNode_UNO.ino) at `115200 baud`, **close Arduino IDE Serial Monitor**, then connect on `http://localhost:3000/hardware-setup`.

### Automated Tests
```bash
cd backend && .venv/bin/pytest -v
cd frontend && npm run build
```

---

## Preserved Robotics Roadmap (December 19 Final Submission)

All prior **TerraScout X1** mobile rover work — ESP32 / ESP32-CAM firmware (`firmware/`), parametric OpenSCAD CAD & printable STLs (`mechanical/`), native Kotlin/Compose BLE Android app (`android/`), shared Robot Protocol v1.0 (`contracts/robot-protocol-v1.json`), and the legacy Hardware Integration Wizard — is preserved intact under **`/robot` (TerraScout Robotics — Future)** for the December 19 final submission.

---

## Evidence & Documentation

- **Milestone 3 Evidence Index**: [`MILESTONE_3_EVIDENCE.md`](MILESTONE_3_EVIDENCE.md)
- **Technical Validation Report**: [`docs/TerraNexus_AI_Validation_Report.md`](docs/TerraNexus_AI_Validation_Report.md)
- **Physical COM6 Evidence Dataset**: [`evidence/TerraNexus_AI_Physical_Evidence.json`](evidence/TerraNexus_AI_Physical_Evidence.json)
- **External-User Testing Protocol (Template)**: [`EXTERNAL_USER_TESTING.md`](EXTERNAL_USER_TESTING.md)
- **System Architecture Diagram**: [`docs/TerraNexus_AI_Architecture.svg`](docs/TerraNexus_AI_Architecture.svg)
- **API & Protocol Reference**: [`docs/API.md`](docs/API.md), [`docs/ROBOT_PROTOCOL.md`](docs/ROBOT_PROTOCOL.md)
- **Hardware & Deployment Guides**: [`docs/HARDWARE_INTEGRATION.md`](docs/HARDWARE_INTEGRATION.md), [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)

---

## Licensing & Third-Party Attribution

- **TerraNexus AI Source Code**: Released under the **MIT License** ([`LICENSE`](LICENSE)).
- **Third-Party Models, Datasets & Libraries**: See [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) for full attribution, including `neghani/plantvillage-mobilenetv2` (**Apache-2.0**), PlantVillage / PlantDoc datasets, ONNX Runtime (**MIT**), SciPy (**BSD-3-Clause**), FastAPI (**MIT**), Next.js (**MIT**), and Adafruit DHT / Unified Sensor libraries (**MIT / Apache-2.0**).
