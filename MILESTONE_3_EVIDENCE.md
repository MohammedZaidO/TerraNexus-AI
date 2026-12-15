# TerraNexus AI — Milestone 3 Evidence & Repository Package

**Team:** The Elites | **Track:** Environment | **Event:** Tatweer Hackathon Edition 2 (Al Dhafra, UAE)  
**Tagline:** *Every drop matters. Every plant understood.*  
**Official Demonstration Video:** [https://youtu.be/XFVKTUw3sGo](https://youtu.be/XFVKTUw3sGo)  
**Branch / Release:** `main` (merged [PR #1](https://github.com/MohammedZaidO/TerraNexus-AI/pull/1), [PR #2](https://github.com/MohammedZaidO/TerraNexus-AI/pull/2), [PR #4](https://github.com/MohammedZaidO/TerraNexus-AI/pull/4), [PR #5](https://github.com/MohammedZaidO/TerraNexus-AI/pull/5)) — tagged `v1.0.0-milestone3`

---

## 1. Executive Summary

TerraNexus AI is a locally runnable, bilingual (English / Arabic RTL) multimodal agricultural intelligence and predictive water-management platform designed for arid farms in Al Dhafra. Following academic supervisor feedback, Team The Elites transitioned the working core from mobile robotic soil sampling to **TerraNode UNO** — a stationary Arduino Uno USB sensing node integrated with local CPU ONNX tomato disease screening, explainable multimodal evidence fusion, and SciPy HiGHS water allocation optimization — while preserving **TerraScout X1** robotics (`/robot`) as an optional future inspection module.

---

## 2. Verified Physical Hardware Evidence (`COM6`, `115200` baud)

Captured on the team leader's Windows 11 laptop running `firmware/arduino-uno/TerraNode_UNO/TerraNode_UNO.ino`:

- **Device ID:** `terranode-uno-01` | **Protocol:** `2.0-uno` | **Zone / Plant:** Zone B — Tomatoes (`T-01`)
- **Reliability:** **34 received packets**, **0 duplicate packets**, **0 parsing errors**, **0 reconnects**, **1.0 s freshness**
- **Snapshot Reading:** Temperature **26.7°C**, Relative Humidity **64%**, Soil Raw ADC **613**, Air VPD **1.261 kPa**, Calibration **UNCALIBRATED** (`soil_moisture_percent: null` — never fabricated)
- **Sequential Capture (Seq 17–21):** ADC `591 -> 559 -> 528 -> 605 -> 612`, Temp `30.1 -> 32.5°C`, RH `85 -> 88%`
- **Raw NDJSON Evidence File:** `evidence/TerraNexus_AI_Physical_Evidence.json`
- **Reproducible Replay Mode:** Click **Load Recorded COM6 Evidence** on `/hardware-setup` to replay these genuine recorded observations under the explicit banner **`RECORDED PHYSICAL HARDWARE SESSION — COM6`** (never labeled as currently connected live hardware).

---

## 3. Deliverable Artifacts Included in This Repository

| Deliverable | Path | Status |
|---|---|---|
| **1080p Demonstration Video** | `docs/video/TerraNexus_AI_Milestone3_Demo_1080p.mp4` | Generated (1920×1080 H.264 MP4 + voiceover + subtitles) |
| **English Subtitles (SRT)** | `docs/video/TerraNexus_AI_Demo_Subtitles.srt` | Generated & time-synced |
| **Voiceover Script** | `docs/video/TerraNexus_AI_Voiceover_Script.md` | Complete 10-scene script |
| **Reproducible Video Scripts** | `scripts/video/build_demo_video.py`, `scripts/video/append_physical_footage.py` | Included |
| **Physical Hardware Evidence JSON** | `evidence/TerraNexus_AI_Physical_Evidence.json` | Genuine COM6 captures |
| **Technical Validation Report** | `docs/TerraNexus_AI_Validation_Report.md` | Complete (FAO-56 & UAE Guideline referenced) |
| **System Architecture Diagram** | `docs/TerraNexus_AI_Architecture.svg` | Vector SVG |
| **External User Testing Template** | `EXTERNAL_USER_TESTING.md` | Ready for real tester feedback (zero fabricated results) |
| **Arduino Uno Firmware (5 sketches)** | `firmware/arduino-uno/` | 5/5 compiled (`arduino:avr:uno`) |
| **CPU ONNX Tomato Model + Audit** | `backend/ml/models/tomato_mobilenetv2.onnx`, `evaluation_report.json` | Apache-2.0 (`neghani/plantvillage-mobilenetv2`), audited on PlantVillage & PlantDoc |

---

## 4. Quick Local Launch (Windows 11 — No Paid Cloud AI Required)

1. Extract the source ZIP (e.g., `C:\TerraNexus-AI\`).
2. Run **`SETUP_WINDOWS.bat`** once (creates `backend\.venv`, installs Python & Node dependencies, builds Next.js, creates local `.env`).
3. Run **`START_TERRANEXUS.bat`** (starts FastAPI on `:8000` and Next.js on `:3000`).
4. Sign in at `http://localhost:3000` (`operator` / configured local password) -> open `/hardware-setup` -> connect your Arduino Uno COM port (or click **Load Recorded COM6 Evidence**).
5. Run **`STOP_TERRANEXUS.bat`** when finished to stop servers and release the COM port.

---

## 5. Honest Verification Boundaries

- **Verified:** Physical Arduino Uno COM6 telemetry on Windows 11, 5/5 Uno sketches compiled, 19/19 backend pytest tests, 15/15 Next.js routes, ONNX CPU inference + CAM heatmaps, PlantVillage (99.0% acc / 0.9900 F1, n=200) & full PlantDoc field audit (30.11% acc / 0.2109 macro F1, n=744), and controlled SciPy HiGHS simulated comparisons.
- **Not Claimed / Future Work:** Gravimetric VWC soil calibration, measured real-world field water savings, physical automated valve/pump actuation, wireless solar LoRaWAN mesh, and physical TerraScout X1 rover field trials.
