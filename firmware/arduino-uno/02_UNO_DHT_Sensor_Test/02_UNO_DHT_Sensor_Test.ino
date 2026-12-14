/*
 * 02_UNO_DHT_Sensor_Test.ino — Standalone DHT11/DHT22 Bench Test (Arduino Uno)
 * Libraries: DHT sensor library (1.4.6), Adafruit Unified Sensor (1.2.0)
 * Wiring:
 *   VCC  -> 5V
 *   GND  -> GND
 *   DATA -> D2 (add 10 kOhm pull-up resistor between DATA and VCC if using a bare 4-pin sensor)
 * Serial Monitor: 115200 baud
 */

#include <Arduino.h>
#include <DHT.h>

#define PIN_DHT         2
#define DHT_SENSOR_TYPE DHT11  // Change to DHT22 if using a white AM2302/DHT22 module

static DHT dht(PIN_DHT, DHT_SENSOR_TYPE);

void setup() {
  Serial.begin(115200);
  dht.begin();
  Serial.println(F("=== TerraNode UNO: 02 DHT Temperature & Humidity Test ==="));
}

void loop() {
  float h = dht.readHumidity();
  float t = dht.readTemperature();

  if (isnan(h) || isnan(t)) {
    Serial.println(F("[FAULT] DHT read failed — check VCC, GND, D2 wiring, and DHT11 vs DHT22 setting."));
  } else {
    Serial.print(F("air_temperature_c="));
    Serial.print(t, 1);
    Serial.print(F("  air_humidity_percent="));
    Serial.println(h, 1);
  }
  delay(2500); // Respect DHT hardware minimum interval
}
