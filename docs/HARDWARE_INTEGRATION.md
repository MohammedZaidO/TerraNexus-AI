# TerraScout X1 — Hardware Integration Guide

## 1. Switching from Simulation to Physical Hardware

1. Start the Mosquitto MQTT broker (`docker compose --profile full up -d mosquitto`) or point ESP32/Raspberry Pi to the backend HTTP ingest endpoint `POST /api/robot/telemetry/ingest`.
2. In the TerraNexus AI header or Robot Control page, click **Physical Hardware** (calls `POST /api/robot/mode` with `{"operating_mode": "physical"}`). No frontend rebuild is required.
3. Verify the connection pill changes from **Offline** to **Connected** once TerraScout X1 publishes its first valid v1.0 telemetry frame.

## 2. ESP32 / Raspberry Pi Firmware Checklist

- Publish telemetry JSON strictly matching `contracts/robot-protocol-v1.json` (`schema_version: "1.0"`, `data_source: "physical_sensor"`, `operating_mode: "physical"`).
- Send `null` for any unconnected probe (e.g., `ph: null` if no pH electrode is wired). Never send `0` for missing sensors.
- Subscribe to `terranexus/v1/robots/terrascout-x1/commands` with QoS 1.
- Implement a local hardware deadman watchdog: if no `MOVE` command arrives for 2.0 seconds, halt drive motors automatically.
- Enforce a local hardware maximum pump runtime (<= 300 s) and physical E-stop relay cut-off independent of software.
- Publish MQTT Last Will & Testament (LWT) on `terranexus/v1/robots/terrascout-x1/status` (`retain=true`, `connected=false`).

## 3. Soil Probe Calibration Procedure

1. Hold the capacitive soil probe dry in open air; record raw ADC count (`dry_raw`, e.g., ~3200).
2. Submerge the sensing area (not electronics) in water or saturated Al Dhafra sandy loam; record raw ADC count (`wet_raw`, e.g., ~1200).
3. Switch the UI to **Expert Mode → Soil Lab → Two-Point Calibration** and save `dry_raw` and `wet_raw`.
