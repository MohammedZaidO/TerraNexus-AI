// Standalone Component Test 04: Environmental Sensor (DHT22 or BME280)
#include <Arduino.h>
#include "hardware_profiles.h"
#include "drivers/esp32_drivers.h"

static terrascout::HardwareProfile prof = getActiveHardwareProfile();
static terrascout::Esp32EnvSensor envSensor(prof);

void setup() {
    Serial.begin(115200);
    envSensor.begin();
    Serial.printf("[TEST 04] Env sensor initialized (profile=%s)\n", prof.name);
}

void loop() {
    auto r = envSensor.read();
    if (r.valid) {
        Serial.printf("air_temp=%.2f C | air_humidity=%.1f%%\n", *r.air_temperature_c, *r.air_humidity_percent);
    } else {
        Serial.println("FAULT/UNAVAILABLE (null) — check pull-up resistor / I2C address.");
    }
    delay(2000);
}
