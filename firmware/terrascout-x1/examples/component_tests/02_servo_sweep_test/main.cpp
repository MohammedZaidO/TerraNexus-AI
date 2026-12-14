// Standalone Component Test 02: Soil Sampling Arm & Scoop Servos
// SAFETY: Power servos from external 5V-6V BEC with shared GND, NEVER from ESP32 pins!
#include <Arduino.h>
#include "hardware_profiles.h"
#include "drivers/esp32_drivers.h"

static terrascout::HardwareProfile prof = getActiveHardwareProfile();
static terrascout::Esp32ServoDriver servos(prof);

void setup() {
    Serial.begin(115200);
    servos.begin();
    Serial.println("[TEST 02] Servo driver initialized. Stowed at safe home angles.");
}

void loop() {
    Serial.println("Arm -> 45 deg, Scoop -> 45 deg");
    servos.setAngle(terrascout::ServoChannel::ARM, 45);
    servos.setAngle(terrascout::ServoChannel::SCOOP, 45);
    delay(1500);

    Serial.println("Arm -> 110 deg, Scoop -> 110 deg");
    servos.setAngle(terrascout::ServoChannel::ARM, 110);
    servos.setAngle(terrascout::ServoChannel::SCOOP, 110);
    delay(1500);

    Serial.println("Stowing safe");
    servos.stowSafe();
    delay(2000);
}
