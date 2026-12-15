// Standalone Component Test 06: Pump MOSFET / Relay Driver
// SAFETY: Plain water only. Verify flyback diode across inductive pump terminals.
#include <Arduino.h>
#include "hardware_profiles.h"
#include "drivers/esp32_drivers.h"

static terrascout::HardwareProfile prof = getActiveHardwareProfile();
static terrascout::Esp32PumpDriver pump(prof.pump_pin, prof.pump_active_high);

void setup() {
    Serial.begin(115200);
    pump.begin(); // Safe OFF at boot
    Serial.printf("[TEST 06] Pump pin=%d active_high=%d\n", prof.pump_pin, prof.pump_active_high);
}

void loop() {
    Serial.println("Pump ON (2.0s bounded pulse)");
    pump.setOn(true);
    delay(2000);
    Serial.println("Pump OFF (5.0s)");
    pump.setOn(false);
    delay(5000);
}
