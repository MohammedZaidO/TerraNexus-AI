/*
 * 03_UNO_LDR_Light_Test.ino — Standalone LDR Relative Light Test (Arduino Uno)
 * Wiring (LDR voltage divider):
 *   5V -> LDR -> A1 -> 10 kOhm resistor -> GND
 *   (Or 3-pin LDR module: VCC->5V, GND->GND, AO->A1)
 * Note: Reports RAW ADC (0-1023) only. Never converted to lux/PAR without optical calibration.
 * Serial Monitor: 115200 baud
 */

#include <Arduino.h>

#define PIN_LDR A1

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LDR, INPUT);
  Serial.println(F("=== TerraNode UNO: 03 LDR Relative Light Test ==="));
}

void loop() {
  int raw = analogRead(PIN_LDR);
  Serial.print(F("light_raw="));
  Serial.print(raw);
  Serial.println(F(" (relative ADC 0-1023, uncalibrated)"));
  delay(1000);
}
