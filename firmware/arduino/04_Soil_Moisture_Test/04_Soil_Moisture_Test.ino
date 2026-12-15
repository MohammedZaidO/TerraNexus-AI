/*
 * TerraScout X1 — 04_Soil_Moisture_Test.ino
 * Reads capacitive soil moisture sensor on ADC1 (GPIO34) — NEVER use ADC2 with Wi-Fi/BLE!
 * Record dry_raw (in air) and wet_raw (in clean water) for two-point calibration.
 *
 * Serial Monitor: 115200 baud
 */
const int PIN_MOISTURE_ADC = 34; // ADC1_CH6 (input only)
int dryRaw = 3100;
int wetRaw = 1250;

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
  Serial.println("=== 04 Capacitive Soil Moisture Test (GPIO34 / ADC1) ===");
}

void loop() {
  long sum = 0;
  for (int i = 0; i < 16; i++) {
    sum += analogRead(PIN_MOISTURE_ADC);
    delay(5);
  }
  int raw = sum / 16;
  if (raw < 100 || raw > 4050) {
    Serial.printf("raw=%d -> SENSOR FAULT / UNCONNECTED (null)\n", raw);
  } else {
    float pct = 100.0f * (float)(dryRaw - raw) / (float)(dryRaw - wetRaw);
    pct = constrain(pct, 0.0f, 100.0f);
    Serial.printf("raw=%d | calibrated_moisture=%.1f%% (dry=%d, wet=%d)\n", raw, pct, dryRaw, wetRaw);
  }
  delay(1000);
}
