# TerraNexus AI

**Stationary Multimodal Agricultural Intelligence Platform** for arid-zone precision farming in **Al Dhafra, UAE**, built by **Team The Elites** for **Tatweer Hackathon Edition 2 — Environment Track**.

![TerraNexus AI System Architecture](docs/TerraNexus_AI_Architecture.svg)

---

## Demonstration Video

> **[WATCH ON YOUTUBE — INSERT YOUTUBE URL HERE](https://youtu.be/YOUR_YOUTUBE_VIDEO_ID)**
>
> *Replace `https://youtu.be/YOUR_YOUTUBE_VIDEO_ID` above with the published YouTube link once upload finishes.*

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

*Transparency note*: Predictions are **suspected screening classifications**, not definitive agronomic diagnoses. The gap between PlantVillage (controlled lab leaves) and PlantDoc (unconstrained field photos, `Target_Spot` absent) is explicitly surfaced on `/research` and motivates confidence/entropy rejection plus multimodal environmental verification.

---

## Quick Start (Windows 11 — No Docker or MQTT Required)

1. Install **Python 3.10+** and **Node.js 18+**.
2. Double-click **`SETUP_WINDOWS.bat`** (one-time: creates `backend\.venv`, installs FastAPI/PySerial/ONNX Runtime/SciPy, builds Next.js, generates local `.env` files).
3. Double-click **`START_TERRANEXUS.bat`** (launches Backend `:8000` and Frontend `:3000` and opens `http://localhost:3000`).
4. Double-click **`STOP_TERRANEXUS.bat`** when finished to stop both servers and release the COM port.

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

All prior **TerraScout X1** mobile rover work — ESP32 / ESP32-CAM firmware (`firmware/`), parametric OpenSCAD CAD & printable STLs (`hardware/cad/`), native Kotlin/Compose BLE Android app (`android/`), shared Robot Protocol v1.0 (`contracts/robot-protocol-v1.json`), and the legacy Hardware Integration Wizard — is preserved intact under **`/robot` (TerraScout Robotics — Future)** for the December 19 final submission.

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
