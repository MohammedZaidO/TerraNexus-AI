# TerraScout X1 — Troubleshooting Guide & End-to-End Integration Checklist

## 1. Rapid Laboratory Troubleshooting Guide

| Symptom | Most Likely Cause | Immediate Fix |
|---|---|---|
| ESP32 resets / brown-outs when moving motors or servos | Servos or motors powered from ESP32 5V/3.3V pin or missing decoupling cap | Move servos to dedicated 5V–6V 3A BEC; add 470–1000 µF capacitor across servo rail; verify common GND |
| Soil moisture always reads `null` (`FAULT`/`DEGRADED`) | Sensor wired to ADC2 pin while Wi-Fi is active, or open/shorted signal wire | Move `soil_moisture_adc_pin` to **ADC1** (`GPIO34`, `35`, `36`, or `39`); verify raw ADC is between `50` and `4050` |
| Ultrasonic distance always `null` | Missing 5V VCC on HC-SR04 or wrong divider on ECHO | Verify HC-SR04 VCC = 5V and ECHO divider (`1 kΩ / 2 kΩ` to `GPIO35`) |
| `MOVE` rejected with `COMMAND_EXPIRED` | ESP32 NTP clock not synced yet on offline LAN | Ensure `epochSecondsNow()` is synced via local NTP or lab router NTP; check `expires_at` UTC |
| `PUMP_ON` rejected with `APPROVAL_REQUIRED` | Missing `approval_id` in command JSON | Always approve irrigation through TerraNexus AI **Irrigation** page (never bypass human approval) |
| ESP32-CAM fails to connect or drops stream | Weak 5V supply (<500 mA) or PSRAM disabled | Feed clean 5V ≥ 1A to ESP32-CAM `5V` pin with 470 µF cap; lower resolution via `/control?framesize=QVGA` |
| TerraNexus AI shows "Physical Hardware Offline" | Backend still in `simulation` mode or MQTT broker IP mismatch | Switch mode to **Physical**, confirm `MQTT_BROKER_HOST` matches Mosquitto IP, verify `mosquitto_sub` sees `/status` |

## 2. End-to-End Laboratory Integration Test Checklist

Execute in order once physical assembly is complete (record real date & tester initials — never pre-fill):

| # | Test Case | Pass Criteria | Result (`PASS/FAIL`) | Notes |
|---|---|---|---|---|
| 1 | Safe Power-On | Motors stopped, pump OFF, servos stowed on boot | `[ ]` | |
| 2 | Wi-Fi & MQTT Handshake | `/status` shows `connected: true`, `operating_mode: physical` | `[ ]` | |
| 3 | Telemetry Schema Integrity | `/telemetry` passes `contracts/robot-protocol-v1.json`; missing optional sensors (`ph`, `ec_ms_cm`, `latitude`) are `null` | `[ ]` | |
| 4 | Hold-to-Drive & Deadman | Rover moves on `MOVE`, stops within `≤ 2.0 s` when button released | `[ ]` | |
| 5 | Obstacle Safety Stop | Hand/box at `< 35 cm` halts forward `MOVE` (`OBSTACLE_BLOCKED`) | `[ ]` | |
| 6 | Physical & Remote E-Stop | Both cut motion/pump immediately; `RESET_ESTOP` refused until physical switch released | `[ ]` | |
| 7 | Soil Sampling 9-State FSM | `SAMPLE_SOIL` traverses `IDLE → LOWERING → COLLECTING → LIFTING → DUMPING → SETTLING → MEASURING → COMPLETED` | `[ ]` | |
| 8 | Irrigation Approval & Bounded Pump | Human-approved `PUMP_ON` runs plain water and auto-stops at bounded duration | `[ ]` | |
| 9 | Comm-Loss Fail-Safe | Killing Mosquitto or Wi-Fi immediately stops motors and turns pump OFF | `[ ]` | |
| 10 | ESP32-CAM Live Snapshot | `/capture` relays to TerraNexus AI and runs OpenCV visible-stress screening | `[ ]` | |
| 11 | Milestone 3 Vertical Slice | Sample → Telemetry → Soil Analysis → Recommendation → Approved Irrigation → Ack → Mission History | `[ ]` | |

## 3. Outstanding Hardware Dependencies & Integration Risks

1. **Unconfirmed Lab Component Models**: Exact motor driver (TB6612FNG vs L298N), servo torque rating (SG90 vs MG90S vs MG996R), and environmental sensor (DHT22 vs BME280) must be matched to `hardware_profiles.h` on arrival.
2. **Offline LAN Clock Sync**: On a completely internet-disconnected lab router, ESP32 `configTime()` cannot reach `pool.ntp.org`; either enable NTP on the lab laptop/router or ensure `epochSecondsNow() == 0` fallback is verified during bring-up.
3. **Soil Scoop Mechanical Tuning**: `ServoLimits` and `soil_scoop.scad` geometry are parametric CAD drafts and will likely require 1–2 quick test-print iterations against the lab's exact chassis height and soil texture.
4. **Capacitive Probe Moisture Drift**: Readings depend on soil compaction and salinity; always perform two-point calibration (`dry_raw` / `wet_raw`) in the lab's actual demonstration soil before recording competition telemetry.
