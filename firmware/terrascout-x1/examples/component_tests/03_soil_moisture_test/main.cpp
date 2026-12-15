// Standalone Component Test 03: Capacitive Soil Moisture Sensor (ADC1)
#include <Arduino.h>
#include "hardware_profiles.h"
#include "drivers/esp32_drivers.h"

static terrascout::HardwareProfile prof = getActiveHardwareProfile();
static terrascout::Esp32SoilMoistureSensor sensor(prof.soil_moisture_adc_pin);

void setup() {
    Serial.begin(115200);
    sensor.begin();
    Serial.printf("[TEST 03] Soil moisture ADC pin=%d\n", prof.soil_moisture_adc_pin);
}

void loop() {
    auto r = sensor.read();
    if (r.valid) {
        Serial.printf("raw_adc=%.1f | calibrated=%.1f%%\n", *r.raw_adc, *r.calibrated_percent);
    } else {
        Serial.println("FAULT/UNAVAILABLE (null) — check probe wiring or rail short.");
    }
    delay(1000);
}
