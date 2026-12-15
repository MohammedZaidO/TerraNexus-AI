# TerraNode UNO — Arduino IDE Setup & Wiring Guide (Milestone 3)

## 1. Exact Arduino IDE Setup
- **Arduino IDE**: Arduino IDE 2.x (Windows 11 / macOS / Linux)
- **Board Package**: `Arduino AVR Boards` (`arduino:avr@1.8.8` — installed by default in Arduino IDE)
- **Board Selection**: `Tools -> Board -> Arduino AVR Boards -> Arduino Uno`
- **Port**: `Tools -> Port -> COMx (Arduino Uno)` (on Windows, look for Arduino Uno or USB-SERIAL CH340 in Device Manager)
- **Serial Monitor Baud Rate**: `115200` (Newline ending)
- **Required Libraries** (`Sketch -> Include Library -> Manage Libraries`):
  1. `DHT sensor library` by Adafruit — **v1.4.6**
  2. `Adafruit Unified Sensor` by Adafruit — **v1.2.0**

> **Important:** Close the Arduino IDE Serial Monitor before connecting from TerraNexus AI's **Hardware Setup** page — Windows allows only one application to hold a COM port at a time.

---

## 2. Verified `arduino-cli` Compile Results (`arduino:avr:uno`)

| Sketch Folder (`firmware/arduino-uno/`) | Flash Used / 32,256 B | SRAM Used / 2,048 B | Status |
|---|---|---|---|
| `TerraNode_UNO` | **7,874 B (24%)** | **323 B (15%)** | Compiled |
| `01_UNO_Soil_Moisture_Test` | **3,702 B (11%)** | **200 B (9%)** | Compiled |
| `02_UNO_DHT_Sensor_Test` | **5,306 B (16%)** | **219 B (10%)** | Compiled |
| `03_UNO_LDR_Light_Test` | **2,202 B (6%)** | **188 B (9%)** | Compiled |
| `04_UNO_Relay_LED_Test` | **4,140 B (12%)** | **208 B (10%)** | Compiled |

---

## 3. Reference GPIO Wiring Table (All Configurable in `TerraNode_UNO.ino`)

| Component | Module Pin | Arduino Uno Pin | Voltage / Electrical Notes |
|---|---|---|---|
| **Soil Moisture Sensor** (Capacitive v1.2/v2.0 or Resistive) | `VCC` / `GND` / `AO` | `5V` (or `3.3V` if 3.3V-only PCB) / `GND` / **`A0`** | Verify PCB silkscreen rating before powering. Never convert uncalibrated raw ADC into VWC. |
| **DHT11** (default) or **DHT22** | `VCC` / `GND` / `DATA` | `5V` / `GND` / **`D2`** | Bare 4-pin DHT needs a `10 kΩ` pull-up resistor between `DATA` and `VCC`; 3-pin breakout modules already include it. Change `#define DHT_SENSOR_TYPE DHT22` if using DHT22. |
| **LDR Light Sensor** *(optional, set `ENABLE_LDR 1`)* | `AO` (or voltage divider midpoint) | **`A1`** | 5V → LDR → `A1` → `10 kΩ` → GND. Emits raw ADC (0–1023) only — never converted to lux/PAR without optical calibration. |
| **Water-Level Sensor** *(optional, set `ENABLE_WATER_LEVEL 1`)* | `VCC` / `GND` / `S` | `5V` / `GND` / **`A2`** | Emits raw ADC (0–1023). |
| **Status LEDs** *(optional, `ENABLE_STATUS_LEDS 1`)* | Anode via `220–330 Ω` | **`D5`** (Green), **`D6`** (Yellow), **`D7`** (Red) | Green = OK, Yellow = Uncalibrated/Degraded, Red = Fault or Dry Soil (<25%). |
| **Relay Module** *(optional, set `ENABLE_RELAY 1`)* | `VCC` / `GND` / `IN` | `5V` / `GND` / **`D8`** | Boots strictly **OFF**. Keep high-voltage/pump loads disconnected during bench testing. Bounded to `≤30 s` via `RELAY_ON:<sec>`. |

---

## 4. Recommended Bench Bring-Up Order
1. Upload `01_UNO_Soil_Moisture_Test.ino` → open Serial Monitor (`115200`) → record `DRY_RAW` (dry soil) and `WET_RAW` (moist soil).
2. Upload `02_UNO_DHT_Sensor_Test.ino` → confirm real temperature (`°C`) and humidity (`%`) without `[FAULT]`.
3. *(Optional)* Test `03_UNO_LDR_Light_Test.ino` and `04_UNO_Relay_LED_Test.ino`.
4. Upload **`TerraNode_UNO.ino`** → confirm NDJSON lines appear every 2.5 seconds at `115200` baud → **close Serial Monitor**.
5. Open TerraNexus AI → **Hardware Setup** → select your COM port → **Connect** → enter `DRY_RAW` and `WET_RAW` (or click "Capture Dry / Wet") to calibrate relative soil moisture (`0–100%`).
