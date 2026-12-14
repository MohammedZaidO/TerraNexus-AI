/*
 * 04_UNO_Relay_LED_Test.ino — Standalone Status LED & Optional Relay Test (Arduino Uno)
 * Wiring:
 *   D5 -> 220-330 Ohm -> Green LED -> GND
 *   D6 -> 220-330 Ohm -> Yellow LED -> GND
 *   D7 -> 220-330 Ohm -> Red LED -> GND
 *   D8 -> Relay IN (optional; keep pump/load disconnected during bench test!)
 * Serial Monitor: 115200 baud
 */

#include <Arduino.h>

#define PIN_LED_GREEN    5
#define PIN_LED_YELLOW   6
#define PIN_LED_RED      7
#define PIN_RELAY        8
#define RELAY_ACTIVE_LOW 1

static void setRelay(bool on) {
  digitalWrite(PIN_RELAY, (RELAY_ACTIVE_LOW ? !on : on) ? HIGH : LOW);
}

void setup() {
  pinMode(PIN_RELAY, OUTPUT);
  setRelay(false); // Safe boot OFF

  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_YELLOW, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);

  Serial.begin(115200);
  Serial.println(F("=== TerraNode UNO: 04 Status LED & Relay Bench Test ==="));
  Serial.println(F("Type 'ON' to pulse relay for 2s, 'OFF' to force OFF, 'LED' to cycle LEDs."));
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "LED") {
      digitalWrite(PIN_LED_GREEN, HIGH); delay(400); digitalWrite(PIN_LED_GREEN, LOW);
      digitalWrite(PIN_LED_YELLOW, HIGH); delay(400); digitalWrite(PIN_LED_YELLOW, LOW);
      digitalWrite(PIN_LED_RED, HIGH); delay(400); digitalWrite(PIN_LED_RED, LOW);
      Serial.println(F("LED cycle complete."));
    } else if (cmd == "ON") {
      Serial.println(F("Relay ON for 2 seconds..."));
      setRelay(true);
      delay(2000);
      setRelay(false);
      Serial.println(F("Relay OFF."));
    } else if (cmd == "OFF") {
      setRelay(false);
      Serial.println(F("Relay forced OFF."));
    }
  }
}
