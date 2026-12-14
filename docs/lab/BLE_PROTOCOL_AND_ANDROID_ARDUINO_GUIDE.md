# TerraNexus AI — Android APK, BLE GATT Protocol v1.0 & Arduino IDE Setup Guide

> **Fastest Lab Sequence**:
> `Install TerraNexus-AI.apk` -> `Upload 01_Bluetooth_Connection_Test.ino` -> `Connect BLE (PIN 2026)` -> `Upload TerraScout_X1.ino` -> `Drive` -> `Live Sensors` -> `Sampling Arm` -> `Bounded Plain-Water Irrigation`.

---

## 1. Installable Android APK (`TerraNexus-AI.apk`)

### Installation on Android Phone (Android 8.0+ / API 26+)
1. Download `TerraNexus-AI.apk` onto your Android phone (or transfer via USB).
2. Tap `TerraNexus-AI.apk` -> if prompted, tap **Settings** -> enable **Allow from this source** -> tap **Install**.
3. Open **TerraNexus AI** and **Allow** Bluetooth permissions (`Nearby devices` on Android 12+, or `Location` on Android 8–11).
4. Keep Bluetooth **ON** on the phone. No internet, MQTT broker, or laptop is required for direct BLE control.

### Bluetooth Connection Workflow
1. Open the **BLE** tab, confirm **BLE Pairing PIN** (`2026` default — matches `BLE_PAIRING_PIN` in `TerraScout_X1.ino`), and tap **Scan TerraScout X1**.
2. Tap **Connect** next to `TerraScout-X1`.
3. The app negotiates MTU `517`, enables Telemetry & ACK notifications, and automatically sends `AUTH`.
4. Top bar turns **`Connected (BLE Auth)`** — switch to **Drive** (hold-to-drive D-pad), **Soil** (servos, automated sampling, 2-point calibration, bounded plain-water pump), or **Cam** (local Wi-Fi MJPEG).

---

## 2. Arduino IDE Setup (Exact Versions & Board Settings)

### Board Manager Setup
1. Open **Arduino IDE 2.x** -> **File -> Preferences** -> **Additional Boards Manager URLs**:
   ```text
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```
2. **Tools -> Board -> Boards Manager** -> search `esp32` -> install **`esp32` by Espressif Systems version `2.0.17`**.

### Required Libraries (**Sketch -> Include Library -> Manage Libraries**)
| Library Name | Verified Version | Used By |
|---|---:|---|
| `ArduinoJson` (by Benoit Blanchon) | `7.2.1` | `TerraScout_X1.ino` |
| `ESP32Servo` (by Kevin Harrington) | `3.0.5` | `03_Servo_Test.ino`, `TerraScout_X1.ino` |
| `DHT sensor library` (by Adafruit) | `1.4.6` | `05_Environmental_Sensor_Test.ino`, `TerraScout_X1.ino` |
| `Adafruit Unified Sensor` (by Adafruit) | `1.2.0` | Dependency of DHT / BME280 |
| `Adafruit BME280 Library` (by Adafruit) | `2.2.4` | `05_Environmental_Sensor_Test.ino`, `TerraScout_X1.ino` |

### Board & Upload Settings
- **Primary Rover (`01..07` & `TerraScout_X1.ino`)**:
  - Board: **`ESP32 Dev Module`**
  - Upload Speed: `921600` (drop to `115200` if upload fails)
  - Partition Scheme: `Default 4MB with spiffs` (or `Huge APP (3MB No OTA)` if desired)
  - Serial Monitor: **`115200` baud**
- **Camera (`TerraScout_CAM.ino`)**:
  - Board: **`AI Thinker ESP32-CAM`**
  - Upload Speed: `115200`
  - **Jumper `IO0 -> GND`**, press `RST`, click Upload; **remove `IO0 -> GND` jumper** and press `RST` to boot.
  - Default SoftAP if `WIFI_SSID` is blank: Wi-Fi **`TerraScout-CAM`** (password `terrascout2026`), MJPEG stream at **`http://192.168.4.1/stream`**.

---

## 3. Minimum Hardware Reference & Configurable GPIO Pin Table

Edit `ENABLE_*` flags at the top of `TerraScout_X1.ino` (`0` = disabled, `1` = enabled) so you can drive with **only ESP32 + motor driver + motors + Bluetooth** first, then enable each sensor as you wire it!

| Peripheral | GPIO Pin(s) | Notes |
|---|---|---|
| Left Motor (IN1 / IN2 / PWM) | `27` / `14` / `12` | TB6612FNG or L298N |
| Right Motor (IN1 / IN2 / PWM) | `19` / `18` / `23` | TB6612FNG or L298N |
| Motor Driver STBY | `13` (`-1` for L298N) | Driven HIGH on boot |
| Arm / Scoop Servos | `25` / `26` | Dedicated 5–6V 3A BEC + 1000 µF cap; `15°–165°` limits |
| Capacitive Soil Moisture | `34` (ADC1 only) | **Never use ADC2** with BLE/Wi-Fi |
| DHT22 / BME280 | `4` (+10k pull-up) / `21, 22` | Set `ENABLE_DHT22` or `ENABLE_BME280` |
| HC-SR04 Ultrasonic | `TRIG=5`, `ECHO=35` | **Mandatory 1 kΩ / 2 kΩ voltage divider** on ECHO |
| Plain-Water Pump MOSFET | `15` | Logic N-MOSFET + reverse flyback diode (`1N5819`) |
| Physical E-Stop (NC) | `32` -> GND | Hardware-independent of BLE/auth (`ENABLE_PHYSICAL_ESTOP`) |
| Status LED | `2` | Solid ON when BLE connected, blinking when advertising |

Reference diagrams: `docs/lab/diagrams/power_and_wiring_architecture.svg` and `docs/lab/diagrams/esp32_pinout_reference.svg`.

---

## 4. BLE GATT Protocol v1.0 Specification

- **Advertised Name**: `TerraScout-X1`
- **Service UUID**: `7e4a0001-5c3b-4d6e-9f2a-8b1c0d3e4f5a`
- **Command Characteristic (`WRITE` / `WRITE_NR`)**: `7e4a0002-5c3b-4d6e-9f2a-8b1c0d3e4f5a`
- **Telemetry Characteristic (`READ` / `NOTIFY`, 1 Hz)**: `7e4a0003-5c3b-4d6e-9f2a-8b1c0d3e4f5a`
- **ACK Characteristic (`NOTIFY`)**: `7e4a0004-5c3b-4d6e-9f2a-8b1c0d3e4f5a`
- **Framing & Fragmentation**: UTF-8 NDJSON (`\n`-terminated). Android negotiates MTU `517`; ESP32 reassembles chunks up to 512 B before parsing on the main loop.
- **Offline Security & Safety (No NTP Required for BLE)**:
  - PIN-authenticated BLE session (`AUTH`); unauthenticated clients can only issue `AUTH`, `READ_SENSORS`, `STOP`, `PUMP_OFF`, and `EMERGENCY_STOP`.
  - Monotonic per-session `seq` rejects replayed commands (`REPLAY_REJECTED`) and validates `ttl_ms` (`1..30000 ms`) without needing internet NTP (MQTT/HTTP clock-sync fail-safe in PlatformIO firmware remains intact).
  - Exclusive control ownership (`owner: "ble"`), immediate motor + pump stop on BLE disconnect, 2000 ms deadman timeout, `< 35 cm` obstacle forward stop, single-actuator interlocks, bounded pump runtime (`1..300 s`), and physical NC E-stop latch with explicit safe `RESET_ESTOP`.
