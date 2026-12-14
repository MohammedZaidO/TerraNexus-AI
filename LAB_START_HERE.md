# LAB START HERE — TerraNexus AI & TerraScout X1 Integration Handoff

> **Honesty & Safety Notice**: All software, authentication, protocol v1.0, native firmware mocks, ESP32/ESP32-CAM compilations, and OpenSCAD STL exports have been verified on the engineering workstation. **Physical robot assembly, live ESP32 flashing, and real-soil calibration have NOT yet been executed on physical laboratory components** and must be verified using the checklists below upon arrival at the robotics lab.

---

## 1. Exact Installation & Startup Commands (Windows Lab Laptop)

### One-Click PowerShell Setup (Recommended)
Open **PowerShell** in the repository root (`TerraNexus-AI\`):
```powershell
# 1. Verify Python, Node, PlatformIO, COM ports, and config files:
.\scripts\lab\check-system.ps1

# 2. Start Backend (8000), Frontend (3000), and optional local Mosquitto MQTT (1883):
.\scripts\lab\start-lab.ps1 -WithMosquitto

# (Once ESP32-CAM boots and prints its IP, e.g. 192.168.4.55, restart with camera relay:)
.\scripts\lab\start-lab.ps1 -WithMosquitto -CamIp 192.168.4.55

# 3. Stop all lab services cleanly:
.\scripts\lab\stop-lab.ps1
```

### Manual Alternatives (If PowerShell Execution Policy Blocks Scripts)
```powershell
# Terminal 1 — FastAPI Backend:
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2 — Next.js Frontend PWA:
cd frontend
npm install
npm run build
npm run start -- -H 0.0.0.0 -p 3000

# Terminal 3 — Optional Local Mosquitto MQTT Broker:
docker compose --profile full up -d mosquitto
# OR native Mosquitto: mosquitto -p 1883 -v
```

### Accessing TerraNexus AI & Credentials
- **Local URL**: `http://localhost:3000` (Lab LAN tablet/phone: `http://<LAPTOP_LAN_IP>:3000`)
- **Hardware Integration Wizard**: `http://localhost:3000/hardware-setup`
- **Credentials**: Configure `OPERATOR_PASSWORD`, `VIEWER_PASSWORD`, `ROBOT_DEVICE_TOKEN`, and `AUTH_SECRET_KEY` in `.env` (copy from `.env.example`). If left blank on first boot, secure random lab credentials are auto-generated once into `backend\.terranexus-lab-secrets.env` (`chmod 600`, gitignored). **Never commit `.env`, `.terranexus-lab-secrets.env`, or `secrets.h`.**
  - **Operator** (`operator`): Full access to robot controls, irrigation approvals, calibration, and Hardware Wizard.
  - **Viewer** (`viewer`): Read-only access to dashboards, telemetry, WebSocket stream, and camera snapshots.
  - **Robot Device** (`X-TerraScout-Device-Token` header): Strictly isolated to device ingest, pairing verify, camera ingest, and pending command polling.

---

## 2. Hardware Inventory & Compatibility Summary

Full BOM & drop-in compatibility matrix: `docs/lab/BOM_AND_COMPATIBILITY.md`.

| Subsystem | Reference Profile A (`esp32dev`) | Reference Profile B (`esp32dev_bme280`) | Required? |
|---|---|---|---|
| Primary MCU | ESP32 DevKit (WROOM-32) | ESP32 DevKit (WROOM-32) | Required |
| Camera MCU | AI-Thinker ESP32-CAM (OV2640) | AI-Thinker ESP32-CAM (OV2640) | Required |
| Motor Driver | TB6612FNG | L298N (`motor_stby = -1`) | Required |
| Sampling Servos | 2× MG90S (or MG996R arm + MG90S scoop) | Same | Required |
| Soil Moisture | Capacitive v1.2/v2.0 (ADC1 `GPIO34`) | Same | Required |
| Env Sensor | DHT22 (`GPIO4` + 10 kΩ pull-up) | BME280 (I2C `GPIO21/22`) | Required |
| Obstacle Sensor | HC-SR04 (`TRIG=5`, `ECHO=35` via 1k/2k divider) | Same | Required |
| Water Pump | 5V–12V pump + N-MOSFET + flyback diode (`GPIO15`) | Same | Required |
| Physical E-Stop | Latching NC mushroom switch (`GPIO32` to GND) | Same | Required |
| Power | 2× Buck Converters (5V 3A logic + 5–6V 3A servo BEC) + star GND | Same | Required |

---

## 3. Recommended Reference Wiring & Configurable Pins

Full worksheet & power diagram: `docs/lab/PIN_ASSIGNMENT_AND_WIRING.md`.
Edit `firmware/terrascout-x1/include/hardware_profiles.h` (`PROFILE_CUSTOM`) if lab pins differ; set uninstalled peripherals to `-1` (`PIN_UNASSIGNED`).
- **Critical Electrical Rules**:
  1. **Never** power motors, pump, or multiple servos from ESP32 pins — use the dedicated 5V–6V 3A servo BEC + 470–1000 µF decoupling capacitor.
  2. Share a **star common GND** across battery, both buck converters, ESP32, ESP32-CAM, motor driver, and pump MOSFET.
  3. Install a **1 kΩ / 2 kΩ voltage divider** on HC-SR04 `ECHO` before `GPIO35` (protects 3.3V ESP32 input).
  4. Keep all analog probes on **ADC1 (`GPIO32–39`)** — ADC2 conflicts with ESP32 Wi-Fi.
  5. Wire a **reverse flyback diode** (`1N5819`/`1N4007`) directly across the DC pump terminals.

---

## 4. Printable 3D Mechanical Package (`mechanical/stl/`)

All 5 priority parts are exported as watertight STL meshes from `mechanical/openscad/*.scad` (unvalidated CAD drafts — verify fit on lab chassis before final assembly).

*Slicer assumptions for print time estimates: FDM 0.4 mm nozzle, 0.20 mm layer height, 20% gyroid infill, 3 perimeters, 50 mm/s print speed, PLA or PETG.*

| Priority | STL File | Approx. Dimensions (L×W×H mm) | Hardware / Screws | Servo Compatibility | Print Orientation | Est. Print Time |
|---:|---|---|---|---|---|---:|
| 1 | `mechanical/stl/soil_scoop.stl` | ~68 × 46 × 32 | 2× M2×6mm horn screws | MG90S / SG90 / MG996R horn | Flat bottom down (no supports) | ~45 min |
| 2 | `mechanical/stl/servo_mount_bracket.scad` -> `.stl` | ~52 × 36 × 38 | 4× M3×10mm + nuts, 2× M2.5 servo screws | MG90S / SG90 (`servo_type` param for MG996R) | Base flange flat on bed | ~35 min |
| 3 | `mechanical/stl/sample_chamber.stl` | ~64 × 54 × 58 | 4× M3×10mm chassis screws | Holds capacitive probe vertically | Base flat on bed (light tree support on drain) | ~85 min |
| 4 | `mechanical/stl/esp32cam_mount_bracket.stl` | ~42 × 26 × 45 | 2× M3×10mm + zip-ties | N/A (AI-Thinker OV2640, 20° tilt) | Side on bed (minimal supports) | ~30 min |
| 5 | `mechanical/stl/sensor_holder.stl` | ~52 × 24 × 31 | 2× M3×10mm + nuts | N/A (HC-SR04 + DHT22/BME280) | Base flange flat on bed | ~35 min |

---

## 5. Firmware Upload Commands

```powershell
# 1. Copy credential templates (never commit secrets.h):
copy firmware\terrascout-x1\include\secrets.h.example firmware\terrascout-x1\include\secrets.h
copy firmware\terrascout-cam\include\secrets.h.example firmware\terrascout-cam\include\secrets.h
# Edit both files with your lab Wi-Fi SSID/password, laptop LAN IP, and ROBOT_DEVICE_TOKEN.

# 2. Flash ESP32 DevKit (Profile A = esp32dev, Profile B = esp32dev_bme280):
.\scripts\lab\flash-robot.ps1 -Profile esp32dev -Port COM4 -Monitor

# 3. Flash ESP32-CAM (jumper IO0 -> GND before pressing RST, remove after upload):
.\scripts\lab\flash-camera.ps1 -Port COM5 -Monitor
```
Manual PlatformIO alternative: `cd firmware\terrascout-x1 && pio run -e esp32dev -t upload -t monitor`.

---

## 6. Connection, Pairing & Calibration Procedure

1. Open `http://localhost:3000/hardware-setup` and sign in as **Operator**.
2. Click **Generate 6-Digit Pairing Code (5 min)** and confirm robot MQTT/HTTP connectivity.
3. Run the **Hardware Integration Wizard** in strict single-actuator order (interlock prevents simultaneous motor/servo/pump activation):
   - **Camera Connection**: Confirm live authenticated JPEG frame.
   - **Motor Direction Test** (wheels elevated): Verify Forward / Reverse / Pivot Left / Pivot Right, then click **Stop All Actuators**.
   - **Servo Positioning & Limits**: Sweep Arm & Scoop within `15°–165°` and verify zero binding; click **Stop All Actuators**.
   - **Soil Moisture Calibration**: Record dry-air `dry_raw` (~2800–3400) and clean-water `wet_raw` (~1000–1500), click **Save Calibration** (also update `config.h` for onboard firmware consistency).
   - **Environmental & Safety Check**: Verify Air Temp, Humidity, Ultrasonic `< 35 cm` stop, and Battery (`null` shown honestly for uninstalled probes).
   - **Bounded Plain-Water Pump Test**: Run 3 s / 0.5 L plain water into a cup.
   - **Emergency Stop Verification**: Trigger both remote E-STOP and physical mushroom E-STOP; verify motors & pump stop immediately and `RESET_ESTOP` is refused while the physical switch is latched.

---

## 7. Troubleshooting Quick Reference

Full table: `docs/lab/TROUBLESHOOTING_AND_INTEGRATION.md`.
- **ESP32 brown-out on servo/motor move** -> Move servos to dedicated 5–6V 3A BEC + 1000 µF cap.
- **Moisture reads `null`** -> Confirm probe is on **ADC1** (`GPIO34`), never ADC2.
- **`401` on device ingest** -> Verify `X-TerraScout-Device-Token` matches `ROBOT_DEVICE_TOKEN` in `.env`.
- **`409` on Hardware Wizard** -> Click **Stop All Actuators** before testing a different actuator.

---

## 8. End-to-End Hackathon Demonstration Sequence (5 Minutes)

1. **Command Center (`/`)**: Show Operator role, EN/AR RTL toggle, Farmer/Expert modes, and live TerraScout X1 status.
2. **Robot Control (`/robot`) & Hardware Wizard (`/hardware-setup`)**: Demonstrate hold-to-drive safety, obstacle `< 35 cm` stop, live camera snapshot, and physical E-stop latch/reset.
3. **Soil Lab (`/soil`)**: Navigate to Zone A, run 9-state `SAMPLE_SOIL` sequence, show persisted telemetry (`ph: null` disclosed honestly).
4. **Intelligent Irrigation (`/irrigation`)**: Review physics-guided water balance & Al Dhafra heat/salinity notes -> **Approve & Run Bounded Plain-Water Irrigation** -> show `[COMPLETED]` ACK.
5. **Plant Health (`/plant-health`), Digital Twin (`/twin`), AI Assistant (`/assistant`)**: Capture & analyze leaf image (disclosing visible-stress screening limits), view updated zone moisture on Digital Twin, and ask bilingual EN/AR advice.

---

## 9. External-User Testing Instructions

Use `docs/EXTERNAL_USER_TESTING_TEMPLATE.md` to record real farmer/judge sessions (do not pre-fill blank rows). Give external testers a **Viewer** account for read-only observation or supervised **Operator** access in Simulation mode.
