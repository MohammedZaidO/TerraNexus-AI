// Standalone Component Test 01: Differential-Drive Motor Driver (TB6612FNG / L298N)
// SAFETY: Elevate wheels/tracks off the bench before powering motor supply!
#include <Arduino.h>
#include "hardware_profiles.h"
#include "drivers/esp32_drivers.h"

static terrascout::HardwareProfile prof = getActiveHardwareProfile();
static terrascout::Esp32MotorDriver motors(prof);

void setup() {
    Serial.begin(115200);
    motors.begin();
    Serial.printf("[TEST 01] Motor driver initialized (profile=%s). Wheels MUST be off ground.\n", prof.name);
}

void loop() {
    Serial.println("Forward 30% (1.5s)");
    motors.setSpeeds(0.30f, 0.30f);
    delay(1500);
    motors.stop();
    delay(1000);

    Serial.println("Pivot left 30% (1.0s)");
    motors.setSpeeds(-0.30f, 0.30f);
    delay(1000);
    motors.stop();
    delay(2000);
}
