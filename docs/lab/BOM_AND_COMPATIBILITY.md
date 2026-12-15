# TerraScout X1 — Hardware Bill of Materials & Compatibility Matrix

> **Laboratory Note**: Exact component models will be confirmed during physical assembly at the university robotics laboratory. No physical component has been bench-tested yet; select matching rows below and configure `firmware/terrascout-x1/include/hardware_profiles.h` accordingly.

## 1. Hardware Bill of Materials (BOM)

| # | Subsystem | Primary Reference Component | Qty | Est. Power / Rating | Required / Optional |
|---|---|---|---:|---|---|
| 1 | Primary Controller | ESP32 DevKit (30-pin or 38-pin, WROOM-32) | 1 | 5V USB / 5V regulated VIN, 3.3V logic | Required |
| 2 | Camera Controller | AI-Thinker ESP32-CAM (OV2640) + FTDI USB-UART adapter | 1 | 5V ≥ 500 mA peak | Required |
| 3 | Locomotion Chassis | Tracked or 4WD differential-drive chassis with 2–4 DC gearmotors (6V–12V) | 1 | 6V–12V, 1–3A stall | Required |
| 4 | Motor Driver | Dual H-bridge **TB6612FNG** (1.2A cont / 3.2A peak per ch) | 1 | VM 4.5–13.5V, VCC 3.3V | Required |
| 5 | Soil Sampling Servos | **MG90S** metal-gear micro servos (or MG996R for Arm + MG90S for Scoop) | 2 (+1 aux) | 5V–6V, 1–2A peak | Required |
| 6 | Soil Moisture Sensor | Capacitive Soil Moisture Sensor v1.2 / v2.0 (3.3V compatible) | 1 | 3.3V analog out | Required |
| 7 | Environmental Sensor | **DHT22** (AM2302) with 10 kΩ pull-up or **BME280** (I2C) | 1 | 3.3V | Required |
| 8 | Obstacle Sensor | **HC-SR04** ultrasonic + 1 kΩ & 2 kΩ resistor divider on ECHO | 1 | 5V VCC, 3.3V divided ECHO | Required |
| 9 | Water Pump & Driver | 5V–12V mini submersible/diaphragm pump + N-MOSFET module (IRLZ44N / AOD4184) + 1N5819/1N4007 flyback diode | 1 | 5V–12V, 0.3–1A | Required |
| 10 | Physical Emergency Stop | Latching mushroom NC push-button switch (rated ≥ 5A for power cut or logic E-stop) | 1 | NC contact | Required |
| 11 | Battery & Power Regulators | 3S LiPo (11.1V) or 2S LiPo (7.4V) / 12V pack + **2× Buck Converters** (one 5V 3A for ESP32/ESP32-CAM, one 5V–6V 3A+ for servos) + inline fuse (5A–10A) | 1 set | Isolated logic vs actuator rails | Required |
| 12 | Soil Temperature | DS18B20 waterproof probe + 4.7 kΩ pull-up | 1 | 3.3V | Optional |
| 13 | GPS Module | u-blox NEO-6M / NEO-8M UART GPS | 1 | 3.3V / 5V, 9600 baud | Optional |
| 14 | Flow Sensor | YF-S401 or YF-S201 Hall-effect water flow sensor | 1 | 5V (level-shift pulse to 3.3V) | Optional |
| 15 | EC / pH Probes | Analog gravity EC / pH probe + transmitter board | 1 each | 3.3V / 5V conditioned ADC1 | Optional |
| 16 | Battery Voltage Divider | 40 kΩ + 10 kΩ (5:1 ratio) 1% resistors | 1 pair | Keeps 12.6V → 2.52V (<3.3V) | Optional |

## 2. Alternative Component Compatibility Matrix

| Subsystem | Primary Choice | Drop-in Lab Alternatives | Firmware Change Needed | Hardware / Electrical Caveat |
|---|---|---|---|---|
| Motor Driver | **TB6612FNG** | **L298N**, DRV8833, BTS7960 | Switch to `esp32dev_bme280` profile (`MotorDriverType::L298N`, `motor_stby = -1`) | L298N drops ~1.8–2.5V across transistors; remove 5V jumper if VM > 12V |
| Environmental Sensor | **DHT22** | **BME280** (I2C 0x76/0x77), SHT31, DHT11 | Set `env_sensor_type = EnvSensorType::BME280` in `hardware_profiles.h` | DHT11 has lower accuracy (±2°C, ±5% RH); BME280 preferred if available |
| Servos | **MG90S** (metal gear) | **SG90** (light dry sand only), **MG996R** / DS3218 (recommended for arm) | Adjust `ServoLimits` in `include/config.h`; set `servo_type` in `servo_mount_bracket.scad` | SG90 plastic gears strip easily in damp/compacted soil; MG996R needs ≥2A BEC peak |
| Ultrasonic Sensor | **HC-SR04** (5V) | **HC-SR04P** (3.3V native), **JSN-SR04T** (waterproof), VL53L0X ToF | None for HC-SR04P / JSN-SR04T (same trigger/echo driver) | Standard 5V HC-SR04 **MUST** have a 1 kΩ / 2 kΩ voltage divider on ECHO to protect ESP32 3.3V GPIO |
| Pump Driver | **Logic-level N-MOSFET** (IRLZ44N / module) | **5V Opto-isolated Relay Module** | Set `pump_active_high = false` if relay board is active-LOW | Always install a flyback diode (1N4007 / 1N5819) reversed across DC pump terminals |
| Primary MCU | **ESP32 DevKit (WROOM-32)** | ESP32-S3 DevKitC, NodeMCU-32S | Change `board = ...` in `platformio.ini` and verify ADC1 pins | Keep analog sensors strictly on **ADC1** (`GPIO32–39` on WROOM-32) because ADC2 conflicts with Wi-Fi |
