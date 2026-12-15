# TerraScout X1 — Concise Laboratory Bring-Up Guide

> **Safety First**: Elevate drive wheels off the bench before any motor test. Never power motors, servos, or the pump from ESP32 pins. Wire a single **Star Common GND** across all boards and buck converters.

## 1. Reference Architecture & Pinout Diagrams
- Power, Star-Ground & Safety Architecture: `docs/lab/diagrams/power_and_wiring_architecture.svg`
- ESP32 DevKit GPIO Pinout (Profile A & B): `docs/lab/diagrams/esp32_pinout_reference.svg`

## 2. Select Your Wiring Profile
Edit `firmware/terrascout-x1/include/hardware_profiles.h` if any lab pin differs (set uninstalled sensors to `-1` / `PIN_UNASSIGNED`):
- **Profile A (`-e esp32dev`)**: TB6612FNG motor driver + DHT22 (`GPIO4` + 10 kΩ pull-up) + Capacitive Moisture (`GPIO34`) + HC-SR04 (`TRIG=5`, `ECHO=35` via 1k/2k divider) + Servos (`25/26`) + Pump MOSFET (`GPIO15`) + E-Stop NC (`GPIO32`).
- **Profile B (`-e esp32dev_bme280`)**: L298N motor driver (`STBY=-1`) + BME280 (`I2C GPIO21/22`) + same safety/actuator pins.

## 3. Individual Component Bench Test Order (Before Full Firmware)
Run standalone PlatformIO sketches from `firmware/terrascout-x1/` one subsystem at a time:
```powershell
cd firmware\terrascout-x1
pio run -e test_estop       -t upload -t monitor   # 1. Verify physical NC mushroom E-Stop trips immediately
pio run -e test_moisture    -t upload -t monitor   # 2. Record dry-air & clean-water ADC1 raw values
pio run -e test_dht22       -t upload -t monitor   # 3. Verify air temp & humidity (or BME280 I2C)
pio run -e test_ultrasonic  -t upload -t monitor   # 4. Verify <35 cm obstacle detection (with 1k/2k divider!)
pio run -e test_servos      -t upload -t monitor   # 5. Sweep arm & scoop 15..165 deg with dedicated 5-6V BEC
pio run -e test_motors      -t upload -t monitor   # 6. Wheels elevated! Verify FWD/REV/LEFT/RIGHT directions
pio run -e test_pump        -t upload -t monitor   # 7. Plain water into cup, verify MOSFET + flyback diode
pio run -e test_mqtt        -t upload -t monitor   # 8. Verify Wi-Fi + Mosquitto broker connectivity
```

## 4. Full Firmware Flash & Hardware Wizard Verification
1. Copy `secrets.h.example` -> `secrets.h` in both `firmware/terrascout-x1/include/` and `firmware/terrascout-cam/include/` and enter your lab Wi-Fi, laptop LAN IP, and `ROBOT_DEVICE_TOKEN`.
2. Flash primary rover: `.\scripts\lab\flash-robot.ps1 -Profile esp32dev -Port COM4 -Monitor`
3. Flash camera (jumper `IO0 -> GND`, press `RST`, remove jumper after upload): `.\scripts\lab\flash-camera.ps1 -Port COM5 -Monitor`
4. Open `http://localhost:3000/hardware-setup` as **Operator**, generate a 6-digit pairing code, and complete steps 1–8 in single-actuator order.
5. **Clock-Sync Note**: Physical actuator commands require NTP/RTC clock sync (`now_epoch > 0`) so command expiry is enforced; if running on an isolated offline router without internet NTP, enable the router's local NTP server or Windows W32Time NTP server so the ESP32 syncs time before physical actuation (`EMERGENCY_STOP`, `STOP`, `PUMP_OFF`, and `READ_SENSORS` always work even without clock sync).
