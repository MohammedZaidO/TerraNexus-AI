/*
 * TerraScout X1 — 07_Water_Pump_Test.ino
 * Plain-water bounded pump bench test (GPIO15 -> Logic N-MOSFET Gate + Flyback Diode).
 * Hard-capped to 5 seconds per test pulse.
 *
 * Serial Monitor: 115200 baud
 */
const int PIN_PUMP = 15;
const unsigned long MAX_TEST_MS = 5000UL;
bool pumpOn = false;
unsigned long pumpStopMs = 0;

void setup() {
  Serial.begin(115200);
  pinMode(PIN_PUMP, OUTPUT);
  digitalWrite(PIN_PUMP, LOW); // Safe boot OFF
  Serial.println("=== 07 Plain-Water Pump Test (GPIO15) ===");
  Serial.println("Send 'p' in Serial Monitor for a 3-second plain-water pulse, 's' to STOP.");
}

void loop() {
  if (Serial.available()) {
    char c = tolower(Serial.read());
    if (c == 'p' && !pumpOn) {
      pumpOn = true;
      pumpStopMs = millis() + min(3000UL, MAX_TEST_MS);
      digitalWrite(PIN_PUMP, HIGH);
      Serial.println("[PUMP] ON (3s bounded pulse)");
    } else if (c == 's') {
      pumpOn = false;
      digitalWrite(PIN_PUMP, LOW);
      Serial.println("[PUMP] STOPPED");
    }
  }
  if (pumpOn && millis() >= pumpStopMs) {
    pumpOn = false;
    digitalWrite(PIN_PUMP, LOW);
    Serial.println("[PUMP] AUTO-STOPPED (timeout reached)");
  }
}
