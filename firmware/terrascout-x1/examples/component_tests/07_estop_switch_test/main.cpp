// Standalone Component Test 07: Physical Emergency Stop Switch
#include <Arduino.h>
#include "hardware_profiles.h"
#include "drivers/esp32_drivers.h"

static terrascout::HardwareProfile prof = getActiveHardwareProfile();
static terrascout::Esp32EstopInput estop(prof.estop_pin, prof.estop_active_low);

void setup() {
    Serial.begin(115200);
    estop.begin();
    Serial.printf("[TEST 07] E-stop pin=%d active_low=%d\n", prof.estop_pin, prof.estop_active_low);
}

void loop() {
    Serial.printf("E-STOP state: %s\n", estop.isTriggered() ? "TRIGGERED (HALT)" : "RELEASED (OK)");
    delay(300);
}
