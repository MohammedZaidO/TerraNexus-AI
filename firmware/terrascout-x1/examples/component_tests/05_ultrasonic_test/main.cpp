// Standalone Component Test 05: Ultrasonic Obstacle Sensor (HC-SR04)
// SAFETY: Use a 5V->3.3V resistor voltage divider on ECHO pin before connecting to ESP32!
#include <Arduino.h>
#include "hardware_profiles.h"
#include "drivers/esp32_drivers.h"

static terrascout::HardwareProfile prof = getActiveHardwareProfile();
static terrascout::Esp32ObstacleSensor obstacle(prof.ultrasonic_trig_pin, prof.ultrasonic_echo_pin);

void setup() {
    Serial.begin(115200);
    obstacle.begin();
    Serial.printf("[TEST 05] Ultrasonic trig=%d echo=%d\n", prof.ultrasonic_trig_pin, prof.ultrasonic_echo_pin);
}

void loop() {
    auto d = obstacle.readDistanceCm();
    if (d.has_value()) {
        Serial.printf("distance=%.1f cm (%s)\n", *d, (*d < 35.0f ? "STOP THRESHOLD" : "CLEAR"));
    } else {
        Serial.println("distance=null (out of range or timeout)");
    }
    delay(500);
}
