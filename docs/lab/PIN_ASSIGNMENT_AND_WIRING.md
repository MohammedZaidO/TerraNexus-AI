# TerraScout X1 — Pin Assignment Worksheet, Wiring Diagrams & Power Architecture

## 1. Configurable Pin Assignment Worksheet

Fill in the **Confirmed Lab Pin** column during assembly and update `PROFILE_CUSTOM` (or select `esp32dev` / `esp32dev_bme280`) in `firmware/terrascout-x1/include/hardware_profiles.h`. Set any uninstalled peripheral to `-1` (`PIN_UNASSIGNED`).

| Signal | Ref Profile A (`esp32dev`) | Ref Profile B (`esp32dev_bme280`) | Confirmed Lab Pin | Notes / Restrictions |
|---|---:|---:|---|---|
| `motor_l_in1` | GPIO 26 | GPIO 26 | `____` | Output |
| `motor_l_in2` | GPIO 27 | GPIO 27 | `____` | Output |
| `motor_l_pwm` | GPIO 25 | GPIO 25 | `____` | LEDC Ch 0 (20 kHz) |
| `motor_r_in1` | GPIO 14 | GPIO 14 | `____` | Output |
| `motor_r_in2` | GPIO 12 | GPIO 12 | `____` | Avoid pulling HIGH at boot (strapping pin) |
| `motor_r_pwm` | GPIO 13 | GPIO 13 | `____` | LEDC Ch 1 (20 kHz) |
| `motor_stby` | GPIO 33 | `-1` (L298N) | `____` | TB6612FNG STBY (LOW at boot) |
| `servo_arm_pin` | GPIO 18 | GPIO 18 | `____` | LEDC Ch 2 (50 Hz) — external 5V-6V BEC power |
| `servo_scoop_pin` | GPIO 19 | GPIO 19 | `____` | LEDC Ch 3 (50 Hz) — external 5V-6V BEC power |
| `servo_aux_pin` | GPIO 23 | GPIO 23 | `____` | Optional nozzle servo |
| `soil_moisture_adc_pin` | GPIO 34 | GPIO 34 | `____` | **ADC1 input-only** (Wi-Fi safe) |
| `dht_pin` | GPIO 4 | `-1` | `____` | 10 kΩ pull-up to 3.3V |
| `i2c_sda_pin` / `i2c_scl_pin` | 21 / 22 | 21 / 22 | `____ / ____` | BME280 (`0x76` or `0x77`) |
| `ultrasonic_trig_pin` | GPIO 5 | GPIO 5 | `____` | Output |
| `ultrasonic_echo_pin` | GPIO 35 | GPIO 35 | `____` | **Input-only — 5V→3.3V divider REQUIRED** |
| `gps_rx_pin` / `gps_tx_pin` | 16 / 17 | 16 / 17 | `____ / ____` | UART2 (9600 baud) |
| `flow_sensor_pin` | `-1` | `-1` | `____` | Optional ISR pulse input (3.3V max) |
| `pump_pin` | GPIO 15 | GPIO 15 | `____` | MOSFET gate / relay IN (safe LOW at boot) |
| `estop_pin` | GPIO 32 | GPIO 32 | `____` | `INPUT_PULLUP`, NC switch to GND (active LOW) |
| `battery_adc_pin` | GPIO 36 | GPIO 36 | `____` | **ADC1** via 5:1 voltage divider (40kΩ / 10kΩ) |
| `status_led_pin` | GPIO 2 | GPIO 2 | `____` | Onboard ESP32 blue LED |

## 2. Power Architecture & Protection Rules

```text
                    +-------------------------------------------+
                    |   Battery Pack (3S LiPo 11.1V or 12V)     |
                    |     +---[ 10A Inline Blade Fuse ]---+     |
                    |     |   [ Master Power Switch ]     |     |
                    +-----+-------------------------------+-----+
                                          |
          +-------------------------------+-------------------------------+
          |                               |                               |
          v                               v                               v
  [ Buck #1: 5V / 3A ]            [ Buck #2: 5V-6V / 3A+ ]        [ Actuator Rail (VM) ]
  (Clean Logic Rail)              (Dedicated Servo BEC)           (Direct 7.4V-12V)
          |                               |                               |
    +-----+-----+                   +-----+-----+                   +-----+-----+
    |           |                   |           |                   |           |
    v           v                   v           v                   v           v
 [ESP32]   [ESP32-CAM]         [Arm Servo] [Scoop Servo]      [Motor Driver] [Pump MOSFET]
 (5V VIN)  (5V + 470uF)        (+1000uF)                      (TB6612/L298N) (+Flyback Diode)
    |           |                   |           |                   |           |
    +-----------+-------------------+-----------+-------------------+-----------+
                                          |
                           === STAR COMMON GROUND (GND) ===
```

### Mandatory Electrical Safety Rules
1. **NEVER power motors, pumps, or multiple servos from ESP32 3.3V or 5V pins.** Servo stall spikes (>1.5A) brown-out the ESP32 and corrupt Wi-Fi/MQTT.
2. **Common Ground**: Connect GND of the battery, Buck #1, Buck #2, ESP32, ESP32-CAM, motor driver, and pump MOSFET at a single star ground bus.
3. **Bulk Decoupling Capacitors**: Place a **470–1000 µF electrolytic capacitor** across the 5V servo rail and a **470 µF capacitor** near ESP32-CAM 5V/GND to prevent brown-out resets during Wi-Fi TX bursts.
4. **Inductive Flyback Protection**: Place a reverse-biased diode (`1N5819` or `1N4007`, cathode to `+V`, anode to MOSFET drain) directly across the water pump terminals.
5. **Ultrasonic ECHO Voltage Divider**: Standard HC-SR04 outputs 5V on `ECHO`. Wire `ECHO -> 1 kΩ -> GPIO35 -> 2 kΩ -> GND` (scales 5V to 3.33V).
6. **Hardware E-Stop Option**: For maximum safety, wire a double-pole mushroom E-stop so Pole 1 cuts actuator power (`VM` + servo BEC) and Pole 2 pulls `GPIO32` (`estop_pin`) to notify firmware immediately.

## 3. Reference Profile A Wiring Summary (TB6612FNG + DHT22)

- **TB6612FNG**: `VM` → Battery `+`, `VCC` → ESP32 `3V3`, `GND` → Star GND, `STBY` → `GPIO33`, `AIN1/AIN2/PWMA` → `GPIO26/27/25`, `BIN1/BIN2/PWMB` → `GPIO14/12/13`, `AO1/AO2` → Left motor(s), `BO1/BO2` → Right motor(s).
- **DHT22**: `VCC` → `3V3`, `DATA` → `GPIO4` (with 10 kΩ resistor to `3V3`), `GND` → GND.
- **Capacitive Soil Moisture**: `VCC` → `3V3`, `AOUT` → `GPIO34`, `GND` → GND.
- **Pump MOSFET**: Gate → `GPIO15` (with 10 kΩ pull-down to GND so pump stays OFF during ESP32 reset), Source → GND, Drain → Pump `(-)`, Pump `(+)` → Battery/5V rail + flyback diode across pump.
