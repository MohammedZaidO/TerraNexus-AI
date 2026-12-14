# TerraNexus AI — Milestone 3 Live Demonstration Guide (Dec 15, 2026)

## Prerequisites (Windows 11 CPU-Only Laptop, 8 GB RAM)
1. Plug the **Arduino Uno** (flashed with `TerraNode_UNO.ino`) into a USB port.
2. Close Arduino IDE Serial Monitor so the Python gateway can own the COM port.
3. Start TerraNexus locally in PowerShell:
   ```powershell
   .\scripts\lab\start-lab.ps1
   ```
   Open `http://localhost:3000` and sign in as Operator (`operator` / password from `.env` or `backend\.terranexus-lab-secrets.env`).

## 12-Step Working Core Demonstration Flow
1. **Connect Arduino Uno**: Open **Hardware Setup** (`/hardware-setup`) → select COM port (or Auto-Detect) → click **Connect**.
2. **Verify Live Sensors**: Confirm real `soil_moisture_raw`, `air_temperature_c`, `air_humidity_percent`, and computed `Air VPD (kPa)` update every 2.5 seconds (`LIVE USB`).
3. **Compare Dry vs Moist Soil**: Hold probe in dry soil → click **Use Current** for Dry Raw ADC; insert probe into moist tomato potting soil → click **Use Current** for Moist Raw ADC → click **Save Calibration to Uno + Backend**. Observe relative moisture (`0–100%`) respond live.
4. **Open Laptop/USB Camera**: Navigate to **Live AI Vision** (`/plant-health`) → select Plant ID (`T-01`) → click **Start Webcam** (or **Upload Tomato Leaf Image**).
5. **Run Real ONNX Disease Inference**: Click **Capture & Run AI Inference**. Verify ~2–30 ms CPU inference latency, suspected tomato disease class, confidence %, entropy uncertainty check, and **CAM Explainability Heatmap**.
6. **Review Multimodal Crop Health Fusion**: Inspect Supporting Evidence, Conflicting Observations, Missing Inputs, and bilingual (EN/AR) recommendation combining the leaf prediction with live Arduino Uno soil/climate readings.
7. **Check Plant-Level Digital Twin**: Open **Farm Digital Twin** (`/twin`) → confirm `T-01` displays the recorded vision result and manual prototype location provenance.
8. **Review Predictive Irrigation & SciPy Optimizer**: Open **Water Intelligence** (`/irrigation`) → run the **SciPy HiGHS Constrained Multi-Zone Optimizer** comparing Threshold vs Equal Split vs Optimized allocation under a water budget → review/approve an irrigation proposal (plain-water simulation or optional LED/relay indicator).
9. **Query Bilingual AI Agronomist**: Open **AI Agronomist** (`/assistant`) in English or Arabic RTL → ask about Zone B tomato health/irrigation and confirm it cites live Uno readings and FAO/UAE guidelines.
10. **Present Scientific Validation**: Open **Research & Validation** (`/research`) → show actual PlantVillage held-out metrics (`99.0%` Acc / `0.990` Macro F1 / 10×10 confusion matrix), honest PlantDoc field domain-shift evaluation (`68.3%` Acc), CPU latency, and pending field experiments.
11. **External User Testing**: Conduct sessions with **two real external testers** (Farmer Mode + Arabic/English toggle) and record honest feedback in `docs/EXTERNAL_USER_TESTING_TEMPLATE.md`.
