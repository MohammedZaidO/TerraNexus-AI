/*
 * TerraScout X1 — 05_Environmental_Sensor_Test.ino
 * Supports DHT22 (GPIO4 + 10k pull-up) OR BME280 (I2C SDA=21, SCL=22).
 * Set USE_BME280 to 1 for BME280, or 0 for DHT22.
 *
 * Libraries: DHT sensor library (1.4.6), Adafruit BME280 Library (2.2.4)
 * Serial Monitor: 115200 baud
 */
#define USE_BME280 0

#if USE_BME280
#include <Wire.h>
#include <Adafruit_BME280.h>
Adafruit_BME280 bme;
bool bmeOk = false;
#else
#include <DHT.h>
const int PIN_DHT = 4;
DHT dht(PIN_DHT, DHT22);
#endif

void setup() {
  Serial.begin(115200);
  Serial.println("=== 05 Environmental Sensor Test ===");
#if USE_BME280
  Wire.begin(21, 22);
  bmeOk = bme.begin(0x76) || bme.begin(0x77);
  Serial.println(bmeOk ? "BME280 initialized." : "BME280 NOT FOUND (null readings).");
#else
  dht.begin();
  Serial.println("DHT22 initialized on GPIO4.");
#endif
}

void loop() {
#if USE_BME280
  if (!bmeOk) {
    Serial.println("temp=null, humidity=null (BME280 unavailable)");
  } else {
    Serial.printf("temp=%.1f C | humidity=%.1f %% | pressure=%.1f hPa\n",
                  bme.readTemperature(), bme.readHumidity(), bme.readPressure() / 100.0f);
  }
#else
  float h = dht.readHumidity();
  float t = dht.readTemperature();
  if (isnan(h) || isnan(t)) {
    Serial.println("temp=null, humidity=null (DHT22 read failed — check 10k pull-up)");
  } else {
    Serial.printf("temp=%.1f C | humidity=%.1f %%\n", t, h);
  }
#endif
  delay(2000);
}
