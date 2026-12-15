# TerraNexus AI — Milestone 3 Submission, API Configuration & 3-Minute Demo Walkthrough

> **Competition**: Tatweer Hackathon Edition 2 — Environment Track (Al Dhafra, UAE)  
> **Working Core**: Stationary Multimodal Agricultural Intelligence System (Arduino Uno + DHT + Analog Soil Moisture + Laptop Webcam + CPU ONNX Tomato Disease ML + Multimodal Evidence Fusion + SciPy Multi-Zone Irrigation Optimizer).  
> **Preserved Robotics Module**: TerraScout X1 ESP32 / ESP32-CAM / BLE Android APK (`firmware/terrascout-x1/`, `firmware/terrascout-cam/`, `firmware/arduino/`, `android/`, `mechanical/`) is preserved intact as an optional future inspection module.

---

## 1. Optional AI Assistant API Configuration (Core Works 100% Free & Offline)

**Zero paid APIs are required.** Every core feature — Arduino Uno USB serial ingestion, VPD & soil analytics, CPU ONNX Tomato Disease inference + CAM heatmap, multimodal evidence fusion, SciPy irrigation optimization, Plant Digital Twin, and the bilingual English/Arabic rule-grounded AI Agronomist — runs **100% locally and offline without any API key**.

If you optionally want natural-language LLM phrasing in the AI Agronomist (`/assistant`), the backend supports any **OpenAI-compatible endpoint** via three environment variables in `.env` (root) and `backend/.env`:

| Option | Provider Name | Official API-Key / Install URL | Exact `.env` Variables | Expected Cost & Free-Tier Limits |
|---|---|---|---|---|
| **Offline Default (Recommended)** | Built-in Deterministic Bilingual Agronomist | None required | Leave `LLM_BASE_URL` and `LLM_API_KEY` blank | **$0 / 100% offline** — grounded directly in live Uno readings & inspection history |
| **Free Local LLM** | Ollama (Local Open-Weight) | `https://ollama.com/download` | `LLM_BASE_URL=http://127.0.0.1:11434/v1`<br>`LLM_API_KEY=ollama`<br>`LLM_MODEL=llama3.1:8b` | **$0 / unlimited local** (needs ~6 GB RAM for 8B model; use `llama3.2:3b` on 8 GB laptops) |
| **Optional Cloud LLM** | OpenAI API | `https://platform.openai.com/api-keys` | `LLM_BASE_URL=https://api.openai.com/v1`<br>`LLM_API_KEY=<your-key>`<br>`LLM_MODEL=gpt-4o-mini` | Pay-as-you-go (no permanent free tier; `gpt-4o-mini` is ~$0.15 / 1M input tokens) |

**Exact `.env` File Locations** (both are `.gitignore`d — never commit keys and never place keys in `frontend/`):
- `<repo-root>\.env`
- `<repo-root>\backend\.env`

**Setup Steps (only if enabling an optional LLM):**
1. Edit `backend\.env`, fill `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL`.
2. Restart via `STOP_TERRANEXUS.bat` then `START_TERRANEXUS.bat`.
3. If the endpoint is unreachable or unconfigured, TerraNexus automatically falls back to the offline bilingual agronomist without errors.

---

## 2. Step-by-Step Physical Demonstration Guide (Windows 11 Laptop)

1. **Extract ZIP** (`TerraNexus-AI-Milestone3-Windows-Ready.zip`) to a short path such as `C:\TerraNexus-AI\`.
2. **One-time setup**: Double-click `SETUP_WINDOWS.bat` (creates `backend\.venv`, installs PySerial + ONNX Runtime CPU + SciPy + FastAPI, builds Next.js).
3. **Wire & flash Arduino Uno** (USB unplugged while wiring): Soil Moisture `AO -> A0`, DHT11/DHT22 `DATA -> D2`, `VCC -> 5V`, `GND -> GND`. Upload `firmware/arduino-uno/TerraNode_UNO/TerraNode_UNO.ino` in Arduino IDE (`Board: Arduino Uno`, `115200` baud).
4. **Verify in Arduino Serial Monitor**, then **CLOSE the Arduino Serial Monitor** (Windows allows only one app to own a COM port).
5. **Start TerraNexus**: Double-click `START_TERRANEXUS.bat`. Wait ~5 s until `http://localhost:3000` opens.
6. **Sign in**: Operator account `operator` / `terranexus-lab-op` (or Viewer read-only `viewer` / `terranexus-lab-vw`).
7. **Connect Uno (`/hardware-setup`)**: Select your `COMx` port (or `Auto-Detect Arduino Uno`), select Zone `zone-b` and Plant `T-01`, click **Connect**, verify **LIVE USB (FRESH)** badge and raw NDJSON lines in **Raw Serial Diagnostics**.
8. **Calibrate Soil**: Hold probe in dry soil -> click **Use Current** under Dry Raw ADC; move probe into moist soil -> click **Use Current** under Moist Raw ADC -> click **Save Calibration to Uno + Backend**. Observe relative moisture % jump cleanly from dry to moist.
9. **Run Real Tomato Disease Vision (`/plant-health`)**: Click **Start Webcam** (or upload a tomato leaf image), assign `Plant ID = T-01`, click **Capture & Run Real ONNX Inference**. Inspect the predicted tomato class, confidence, uncertainty status, CAM heatmap overlay, and multimodal evidence-fusion card combining live Uno soil + VPD.
10. **Review Irrigation Proposal (`/irrigation`)**: Run the **SciPy Multi-Zone Water Allocation Optimizer**, compare Threshold vs Equal vs Optimized allocation under a water budget (clearly labeled as an irrigation proposal, not physical pump actuation unless an optional relay is wired).
11. **Inspect Plant Digital Twin (`/twin`) & Bilingual Assistant (`/assistant`)**: Toggle **English / العربية (RTL)** and **Farmer / Expert** modes.
12. **Show Scientific Honesty (`/research`)**: Display actual PlantVillage held-out metrics (99.0% acc / 0.9900 Macro F1 / 2.04 ms CPU p50), independent PlantDoc field metrics (68.33% acc / 0.1453 Macro F1 quantifying domain shift), 10×10 confusion matrix, and pending field experiments.

---

## 3. Three-Minute Screen-Recording Walkthrough Script

| Timestamp | Screen / Route | What to Show & Say |
|---|---|---|
| **0:00 – 0:25** | `http://localhost:3000` (Login + Farm Overview) | Introduce TerraNexus AI for Al Dhafra tomato growers. Log in as `operator`, show **Farmer vs Expert** toggle and **English / Arabic RTL** switch. |
| **0:25 – 1:05** | `/hardware-setup` (TerraNode UNO USB Gateway) | Show Arduino Uno plugged into laptop USB (Serial Monitor closed). Select `COMx`, click **Connect**, show **LIVE USB (FRESH)** badge, real DHT temperature/humidity + VPD, and **Raw Serial Diagnostics** streaming live JSON. Dip soil probe from dry cup to moist cup to show real-time raw ADC & calibrated relative % change. |
| **1:05 – 1:50** | `/plant-health` (Live AI Vision + CAM + Multimodal) | Open laptop webcam (or upload a tomato leaf photo), select Plant `T-01`, run real CPU ONNX inference. Highlight suspected disease class, confidence/uncertainty guard, **CAM explainability heatmap**, and the **Multimodal Evidence Fusion** card combining leaf vision + live Uno soil moisture + Air VPD (noting conflicts/missing inputs transparently). |
| **1:50 – 2:25** | `/irrigation` & `/twin` | Run the **SciPy HiGHS Multi-Zone Optimizer** under a constrained water budget (400 L) showing Threshold vs Equal vs Optimized proposals, then show `T-01` updated on the manual Plant Digital Twin grid. |
| **2:25 – 3:00** | `/research` & `/assistant` | Show **Research & Validation** with real PlantVillage (99.0% F1) vs independent PlantDoc field (68.33% acc) domain-shift metrics, ask the bilingual AI Agronomist a quick question grounded in live Uno data, and mention TerraScout X1 preserved as a future robotic inspection module. |

---

## 4. External-User Testing Guide

Use the structured blank template in `docs/EXTERNAL_USER_TESTING_TEMPLATE.md` with **at least 2 real external testers** (e.g., a classmate, lab assistant, or family member who did not build the app):
1. Give them the running laptop at `http://localhost:3000` without coaching.
2. Ask them to complete 4 tasks: (a) switch to Arabic or Farmer mode, (b) check live Uno soil/VPD readings, (c) scan/upload a tomato leaf for Plant `T-01`, and (d) interpret the irrigation proposal.
3. Record actual completion time, confusion points, and verbatim quotes in `docs/EXTERNAL_USER_TESTING_TEMPLATE.md` — **never fabricate tester rows**.

---

## 5. Milestone 3 Submission Description (Copy-Paste Template)

> **Project**: TerraNexus AI — Stationary Multimodal Agricultural Intelligence Platform (Al Dhafra, UAE)  
> **Track**: Tatweer Hackathon Edition 2 — Environment Track  
>
> **Summary**: Following faculty engineering feedback, TerraNexus AI delivers a practical, reproducible stationary agricultural intelligence core tailored for UAE tomato cultivation while preserving our TerraScout X1 robotics stack as an optional future inspection module. An Arduino Uno (`TerraNode_UNO.ino`) streams validated 115200-baud JSON telemetry (analog soil moisture + DHT temperature/humidity) over USB to a PySerial gateway persisted in SQLite with strict isolation between real hardware data and simulated telemetry. A laptop webcam or image upload feeds a real CPU-only ONNX MobileNetV2 tomato disease classifier (`neghani/plantvillage-mobilenetv2`, Apache-2.0) with Class Activation Map (CAM) explainability overlays and confidence/entropy uncertainty rejection. An explainable multimodal evidence-fusion engine combines leaf vision with real-time soil moisture, Air VPD, and growth stage, while a SciPy HiGHS linear optimizer compares threshold, equal-split, and constrained multi-zone irrigation proposals.  
>
> **Measured Validation (CPU-Only, Zero Fabricated Metrics)**:
> - Arduino Uno firmware (`arduino:avr:uno`): 5/5 sketches compiled (`TerraNode_UNO`: 7,874 B / 24% Flash, 323 B / 15% SRAM).
> - Tomato CV/ML held-out PlantVillage (`n=200`, dHash deduplicated): **99.0% accuracy, 0.9900 Macro F1, 2.04 ms p50 CPU latency**.
> - Independent PlantDoc field benchmark (`n=120`): **68.33% accuracy, 0.1453 Macro F1** (transparently documenting lab-to-field domain shift).
> - Automated test suite: **19/19 backend Pytest passed**, **15/15 Next.js production routes built**.  
>
> **Physical Bench Evidence & External User Feedback (Fill After Today's Bench Run)**:
> - Physical Arduino Uno bench photos / 3-minute screen recording link: `[INSERT YOUR RECORDING LINK HERE]`
> - External Tester 1 feedback: `[INSERT GENUINE TESTER 1 OBSERVATIONS & QUOTE HERE]`
> - External Tester 2 feedback: `[INSERT GENUINE TESTER 2 OBSERVATIONS & QUOTE HERE]`
