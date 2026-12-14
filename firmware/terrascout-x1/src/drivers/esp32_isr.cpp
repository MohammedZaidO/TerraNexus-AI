#if defined(ARDUINO) && defined(ESP32)

#include <Arduino.h>

namespace terrascout {

volatile uint32_t g_flow_pulse_count = 0;

void IRAM_ATTR terrascoutFlowPulseIsr() {
    g_flow_pulse_count = g_flow_pulse_count + 1;
}

} // namespace terrascout

#endif
