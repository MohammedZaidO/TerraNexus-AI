/*
 * 01_UNO_Soil_Moisture_Test.ino — Standalone Soil Moisture Bench Test (Arduino Uno)
 * Wiring:
 *   VCC -> 5V (or 3.3V if your module is 3.3V-only — check PCB label!)
 *   GND -> GND
 *   AO  -> A0
 * Serial Monitor: 115200 baud
 * Use this sketch to record DRY_RAW (probe in dry air/dry soil) and WET_RAW (probe in moist soil/cup of water).
 */

#include <Arduino.h>

#define PIN_SOIL_MOISTURE A0
#define ADC_SAMPLES       8

void setup() {
  Serial.begin(115200);
  pinMode(PIN_SOIL_MOISTURE, INPUT);
  Serial.println(F("=== TerraNode UNO: 01 Soil Moisture Test ==="));
  Serial.println(F("Record DRY_RAW in dry soil, then WET_RAW in moist soil."));
}

void loop() {
  long sum = 0;
  for (uint8_t i = 0; i < ADC_SAMPLES; i++) {
    sum += analogRead(PIN_SOIL_MOISTURE);
    delay(5);
  }
  int raw = (int)(sum / ADC_SAMPLES);
  float volts = raw * (5.0f / 1023.0f);

  Serial.print(F("soil_moisture_raw="));
  Serial.print(raw);
  Serial.print(F("  voltage_v="));
  Serial.println(volts, 2);
  delay(1000);
}
