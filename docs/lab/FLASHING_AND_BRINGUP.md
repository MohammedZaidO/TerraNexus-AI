# TerraScout X1 — Firmware Flashing, Bring-Up, Calibration & E-Stop Testing

## 1. Firmware Upload Instructions (PlatformIO)

### Prerequisites on Lab Laptop
```bash
pip install platformio
```

### Step 1: Configure Lab Credentials (Never Commit `secrets.h`)
```bash
cp firmware/terrascout-x1/include/secrets.h.example firmware/terrascout-x1/include/secrets.h
cp firmware/terrascout-cam/include/secrets.h.example firmware/terrascout-cam/include/secrets.h
```
Edit both `secrets.h` files with your lab Wi-Fi SSID/password and the laptop's LAN IP running Mosquitto MQTT.

### Step 2: Run Host Simulator Unit Tests First (No Hardware Needed)
```bash
cd firmware/terrascout-x1
pio test -e native -v
```
Expected: `10 test cases: 10 succeeded`.

### Step 3: Flash Primary Controller (ESP32 DevKit)
```bash
cd firmware/terrascout-x1
# Reference Profile A (TB6612FNG + DHT22):
pio run -e esp32dev -t upload -t monitor

# Reference Profile B (L298N + BME280):
pio run -e esp32dev_bme280 -t upload -t monitor
```

### Step 4: Flash Camera Controller (AI-Thinker ESP32-CAM)
1. Connect FTDI USB-UART adapter (`5V`, `GND`, `U0R -> TX`, `U0T -> RX`).
2. Jumper `IO0` to `GND` to enter flash mode, press `RST`.
3. Run:
   ```bash
   cd firmware/terrascout-cam
   pio run -e esp32cam -t upload
   ```
4. Remove the `IO0 -> GND` jumper, press `RST`, and open serial monitor (`pio device monitor -b 115200`) to note the ESP32-CAM's local IP address.

## 2. Running Standalone Component Test Sketches

Before flashing the full rover controller, test each subsystem individually using `firmware/terrascout-x1/examples/component_tests/`:
1. `01_motor_test` — Wheels elevated off bench; verify forward & pivot direction (swap motor leads if reversed).
2. `02_servo_sweep_test` — Horns detached first; verify smooth sweep and zero chassis binding.
3. `03_soil_moisture_test` — Record raw ADC in dry air and submerged in water.
4. `04_env_sensor_test` — Verify realistic room temperature and humidity (not `null`).
5. `05_ultrasonic_test` — Hold hand at 50 cm and 20 cm; verify `STOP THRESHOLD` below 35 cm.
6. `06_pump_driver_test` — Plain water cup test; verify pump stays OFF during ESP32 reset.
7. `07_estop_switch_test` — Press and release E-stop mushroom; verify `TRIGGERED` / `RELEASED`.
8. `08_mqtt_loopback_test` — Verify Wi-Fi + Mosquitto connection and `LAB_PING` event arrival.

## 3. Hardware Bring-Up Checklist (Safe Sequence)

- [ ] Visual inspection: polarity verified on battery, buck converters, and MOSFET flyback diode.
- [ ] Continuity check: confirm NO short between `+V` and `GND` on logic rail or motor rail.
- [ ] Buck #1 output measured with multimeter before connecting ESP32: `5.00V ± 0.15V`.
- [ ] Buck #2 output measured before connecting servos: `5.0V–6.0V`.
- [ ] Ultrasonic `ECHO` voltage divider verified (< 3.4V at GPIO35).
- [ ] ESP32 boots with motors **STOPPED** and pump **OFF**.
- [ ] Individual component tests 01–08 pass sequentially.

## 4. Capacitive Soil Moisture Calibration Procedure

1. Flash `03_soil_moisture_test` (or read `soil_moisture_raw` from live telemetry).
2. Wipe the capacitive probe dry and hold in open air for 30 seconds; record median `dry_raw` (typical: `2800–3400`).
3. Submerge the sensing area (up to the marked line, **never** submerge top PCB electronics) in clean water for 30 seconds; record median `wet_raw` (typical: `1000–1500`).
4. Enter `dry_raw` and `wet_raw` in:
   - Firmware: `MoistureCalibration` in `firmware/terrascout-x1/include/config.h` (re-flash), AND
   - TerraNexus AI Web App: **Soil Lab → Expert Mode → Sensor Calibration**.
5. Verify a damp demonstration soil cup reads between `30%` and `70%` and reacts consistently when water is added.

## 5. Emergency Stop Test Procedure (Mandatory Before Floor Driving)

1. Elevate rover wheels off the ground and connect to TerraNexus AI in **Physical Mode**.
2. Issue a slow `MOVE` command (`linear: 0.3`). Confirm wheels spin.
3. **Test A (Physical E-stop)**: Press the physical E-stop switch. Confirm wheels stop in `< 100 ms`, status LED flashes rapidly, and `emergency_stop: true` appears on `/status` and in TerraNexus AI.
4. Confirm sending `MOVE` or `PUMP_ON` while latched returns `REJECTED` (`ESTOP_ACTIVE`).
5. Confirm sending `RESET_ESTOP` while the physical switch is still pressed returns `REJECTED` (`ESTOP_ACTIVE`).
6. Release physical switch, send `RESET_ESTOP`, confirm `COMPLETED` and `emergency_stop: false`.
7. **Test B (Remote E-stop & Comm Loss)**: Start slow `MOVE`, disconnect Wi-Fi/broker — confirm motors stop automatically on comm loss and hold-to-drive deadman timeout (`≤ 2.0 s`).
