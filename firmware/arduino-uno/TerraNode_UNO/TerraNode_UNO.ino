/*
 * TerraNode_UNO.ino — TerraNexus AI Stationary Agricultural Intelligence Node
 * Target Board : Arduino Uno (ATmega328P, 32 KB Flash, 2 KB SRAM)
 * Serial Baud  : 115200 (Newline-Delimited JSON, zero dynamic heap allocation)
 *
 * Libraries required in Arduino IDE Library Manager:
 *   - DHT sensor library by Adafruit (v1.4.6)
 *   - Adafruit Unified Sensor (v1.2.0)
 *
 * Reference Pinout (all configurable below):
 *   A0 -> Soil moisture sensor analog output (3.3V or 5V — verify module rating)
 *   D2 -> DHT11 / DHT22 DATA pin (with 10 kOhm pull-up to VCC if bare sensor)
 *   A1 -> Optional LDR voltage divider output (set ENABLE_LDR 1 when wired)
 *   A2 -> Optional water-level sensor analog output (set ENABLE_WATER_LEVEL 1 when wired)
 *   D5 -> Optional Green status LED (OK, via 220-330 Ohm resistor)
 *   D6 -> Optional Yellow status LED (Uncalibrated / Degraded / Warning, via 220-330 Ohm resistor)
 *   D7 -> Optional Red status LED (Fault / Dry Alert, via 220-330 Ohm resistor)
 *   D8 -> Optional Relay module IN pin (set ENABLE_RELAY 1 only when wired; boots OFF)
 */

#include <Arduino.h>
#include <EEPROM.h>
#include <DHT.h>

// ===================== USER CONFIGURATION =====================
#define DEVICE_ID            "terranode-uno-01"
#define SCHEMA_VERSION       "2.0-uno"
#define SERIAL_BAUD          115200

// Sensor type: DHT11 or DHT22
#define DHT_SENSOR_TYPE      DHT11

// Pin assignments
#define PIN_SOIL_MOISTURE    A0
#define PIN_DHT              2
#define PIN_LDR              A1
#define PIN_WATER_LEVEL      A2
#define PIN_LED_GREEN        5
#define PIN_LED_YELLOW       6
#define PIN_LED_RED          7
#define PIN_RELAY            8

// Optional module flags (0 = disabled -> emits JSON null; 1 = enabled)
#define ENABLE_LDR           0
#define ENABLE_WATER_LEVEL   0
#define ENABLE_STATUS_LEDS   1
#define ENABLE_RELAY         0

// Relay polarity: 1 = active-LOW (most 5V opto-isolated relay boards), 0 = active-HIGH
#define RELAY_ACTIVE_LOW     1
#define MAX_RELAY_SECONDS    30UL

// Sampling interval: >= 2000 ms to respect DHT11/DHT22 hardware timing
#define SAMPLE_INTERVAL_MS   2500UL
#define ADC_SAMPLES          8

// EEPROM calibration storage
#define EEPROM_MAGIC         0x544EU
#define EEPROM_ADDR          0

struct CalibrationData {
  uint16_t magic;
  int16_t dry_raw;
  int16_t wet_raw;
  uint8_t valid;
};

// ===================== GLOBALS (STATIC, NO HEAP) =====================
static DHT dht(PIN_DHT, DHT_SENSOR_TYPE);
static CalibrationData calData = { 0, -1, -1, 0 };
static uint32_t sequenceId = 0;
static unsigned long lastSampleMs = 0;
static unsigned long relayOffAtMs = 0;
static bool relayActive = false;
static char cmdBuf[40];
static uint8_t cmdLen = 0;

// ===================== HARDWARE HELPERS =====================
static void setRelayState(bool on) {
#if ENABLE_RELAY
  relayActive = on;
  if (RELAY_ACTIVE_LOW) {
    digitalWrite(PIN_RELAY, on ? LOW : HIGH);
  } else {
    digitalWrite(PIN_RELAY, on ? HIGH : LOW);
  }
#else
  (void)on;
  relayActive = false;
#endif
}

static void setStatusLeds(bool green, bool yellow, bool red) {
#if ENABLE_STATUS_LEDS
  digitalWrite(PIN_LED_GREEN, green ? HIGH : LOW);
  digitalWrite(PIN_LED_YELLOW, yellow ? HIGH : LOW);
  digitalWrite(PIN_LED_RED, red ? HIGH : LOW);
#else
  (void)green; (void)yellow; (void)red;
#endif
}

static int readAveragedAdc(uint8_t pin) {
  int buf[ADC_SAMPLES];
  for (uint8_t i = 0; i < ADC_SAMPLES; i++) {
    buf[i] = analogRead(pin);
    delayMicroseconds(250);
  }
  // Insertion sort (tiny static buffer, zero heap) for trimmed-median spike rejection
  for (uint8_t i = 1; i < ADC_SAMPLES; i++) {
    int key = buf[i];
    int8_t j = (int8_t)i - 1;
    while (j >= 0 && buf[j] > key) {
      buf[j + 1] = buf[j];
      j--;
    }
    buf[j + 1] = key;
  }
  if (ADC_SAMPLES >= 4) {
    long sum = 0;
    uint8_t start = ADC_SAMPLES / 4;
    uint8_t end = ADC_SAMPLES - start;
    for (uint8_t i = start; i < end; i++) {
      sum += buf[i];
    }
    return (int)(sum / (end - start));
  }
  return buf[ADC_SAMPLES / 2];
}

static void loadCalibration() {
  EEPROM.get(EEPROM_ADDR, calData);
  if (calData.magic != EEPROM_MAGIC || calData.dry_raw < 0 || calData.dry_raw > 1023 ||
      calData.wet_raw < 0 || calData.wet_raw > 1023 || calData.dry_raw == calData.wet_raw) {
    calData.magic = EEPROM_MAGIC;
    calData.dry_raw = -1;
    calData.wet_raw = -1;
    calData.valid = 0;
  }
}

static void saveCalibration() {
  calData.magic = EEPROM_MAGIC;
  calData.valid = (calData.dry_raw >= 0 && calData.wet_raw >= 0 && calData.dry_raw != calData.wet_raw) ? 1 : 0;
  EEPROM.put(EEPROM_ADDR, calData);
}

static void printFloatOrNull(float val, bool valid, uint8_t decimals) {
  if (!valid || isnan(val) || isinf(val)) {
    Serial.print(F("null"));
  } else {
    Serial.print(val, decimals);
  }
}

static void printAck(const __FlashStringHelper* status, const __FlashStringHelper* msg) {
  Serial.print(F("{\"schema_version\":\""));
  Serial.print(F(SCHEMA_VERSION));
  Serial.print(F("\",\"type\":\"ack\",\"device_id\":\""));
  Serial.print(F(DEVICE_ID));
  Serial.print(F("\",\"status\":\""));
  Serial.print(status);
  Serial.print(F("\",\"message\":\""));
  Serial.print(msg);
  Serial.print(F("\",\"calibrated\":"));
  Serial.print(calData.valid ? F("true") : F("false"));
  Serial.print(F(",\"dry_raw\":"));
  if (calData.dry_raw >= 0) Serial.print(calData.dry_raw); else Serial.print(F("null"));
  Serial.print(F(",\"wet_raw\":"));
  if (calData.wet_raw >= 0) Serial.print(calData.wet_raw); else Serial.print(F("null"));
  Serial.println(F("}"));
}

// ===================== SERIAL COMMAND PARSER =====================
static void handleCommand(char* line) {
  while (*line == ' ' || *line == '\t') line++;
  if (*line == '\0') return;

  if (strcmp(line, "PING") == 0) {
    printAck(F("OK"), F("PONG"));
    return;
  }
  if (strncmp(line, "CAL_DRY", 7) == 0) {
    int val = (line[7] == ':') ? atoi(line + 8) : readAveragedAdc(PIN_SOIL_MOISTURE);
    if (val >= 0 && val <= 1023) {
      calData.dry_raw = (int16_t)val;
      saveCalibration();
      printAck(F("OK"), F("DRY_SAVED"));
    } else {
      printAck(F("ERROR"), F("INVALID_ADC"));
    }
    return;
  }
  if (strncmp(line, "CAL_WET", 7) == 0) {
    int val = (line[7] == ':') ? atoi(line + 8) : readAveragedAdc(PIN_SOIL_MOISTURE);
    if (val >= 0 && val <= 1023) {
      calData.wet_raw = (int16_t)val;
      saveCalibration();
      printAck(F("OK"), F("WET_SAVED"));
    } else {
      printAck(F("ERROR"), F("INVALID_ADC"));
    }
    return;
  }
  if (strcmp(line, "CAL_RESET") == 0) {
    calData.dry_raw = -1;
    calData.wet_raw = -1;
    calData.valid = 0;
    saveCalibration();
    printAck(F("OK"), F("CAL_CLEARED"));
    return;
  }
  if (strcmp(line, "RELAY_OFF") == 0) {
    setRelayState(false);
    relayOffAtMs = 0;
    printAck(F("OK"), F("RELAY_OFF"));
    return;
  }
  if (strncmp(line, "RELAY_ON:", 9) == 0) {
#if ENABLE_RELAY
    unsigned long sec = (unsigned long)atol(line + 9);
    if (sec < 1UL) sec = 1UL;
    if (sec > MAX_RELAY_SECONDS) sec = MAX_RELAY_SECONDS;
    setRelayState(true);
    relayOffAtMs = millis() + (sec * 1000UL);
    printAck(F("OK"), F("RELAY_ON"));
#else
    printAck(F("REJECTED"), F("RELAY_DISABLED"));
#endif
    return;
  }
  printAck(F("ERROR"), F("UNKNOWN_CMD"));
}

static void pollSerialCommands() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      cmdBuf[cmdLen] = '\0';
      handleCommand(cmdBuf);
      cmdLen = 0;
    } else if (cmdLen < sizeof(cmdBuf) - 1) {
      cmdBuf[cmdLen++] = c;
    } else {
      cmdLen = 0; // discard oversized line safely
    }
  }
}

// ===================== TELEMETRY EMISSION =====================
static void emitTelemetry() {
  sequenceId++;
  unsigned long nowMs = millis();

  int soilRaw = readAveragedAdc(PIN_SOIL_MOISTURE);
  bool soilCalibrated = (calData.valid == 1 && calData.dry_raw != calData.wet_raw);
  float soilPct = NAN;
  if (soilCalibrated) {
    float pct = ((float)(calData.dry_raw - soilRaw) / (float)(calData.dry_raw - calData.wet_raw)) * 100.0f;
    if (pct < 0.0f) pct = 0.0f;
    if (pct > 100.0f) pct = 100.0f;
    soilPct = pct;
  }

  float humidity = dht.readHumidity();
  float tempC = dht.readTemperature();
  bool dhtOk = (!isnan(humidity) && !isnan(tempC) && tempC > -40.0f && tempC < 85.0f && humidity >= 0.0f && humidity <= 100.0f);

#if ENABLE_LDR
  int lightRaw = readAveragedAdc(PIN_LDR);
#endif
#if ENABLE_WATER_LEVEL
  int waterRaw = readAveragedAdc(PIN_WATER_LEVEL);
#endif

  const __FlashStringHelper* quality;
  if (!dhtOk) {
    quality = F("DEGRADED");
    setStatusLeds(false, true, true);
  } else if (!soilCalibrated) {
    quality = F("UNCALIBRATED");
    setStatusLeds(false, true, false);
  } else if (soilPct < 25.0f) {
    quality = F("OK");
    setStatusLeds(false, false, true);
  } else {
    quality = F("OK");
    setStatusLeds(true, false, false);
  }

  Serial.print(F("{\"schema_version\":\""));
  Serial.print(F(SCHEMA_VERSION));
  Serial.print(F("\",\"device_id\":\""));
  Serial.print(F(DEVICE_ID));
  Serial.print(F("\",\"sequence_id\":"));
  Serial.print(sequenceId);
  Serial.print(F(",\"uptime_ms\":"));
  Serial.print(nowMs);
  Serial.print(F(",\"soil_moisture_raw\":"));
  Serial.print(soilRaw);
  Serial.print(F(",\"soil_moisture_percent\":"));
  printFloatOrNull(soilPct, soilCalibrated, 1);
  Serial.print(F(",\"air_temperature_c\":"));
  printFloatOrNull(tempC, dhtOk, 1);
  Serial.print(F(",\"air_humidity_percent\":"));
  printFloatOrNull(humidity, dhtOk, 1);
  Serial.print(F(",\"light_raw\":"));
#if ENABLE_LDR
  Serial.print(lightRaw);
#else
  Serial.print(F("null"));
#endif
  Serial.print(F(",\"water_level_raw\":"));
#if ENABLE_WATER_LEVEL
  Serial.print(waterRaw);
#else
  Serial.print(F("null"));
#endif
  Serial.print(F(",\"sensor_quality\":\""));
  Serial.print(quality);
  Serial.println(F("\"}"));
}

// ===================== SETUP & LOOP =====================
void setup() {
  // Safe boot: force relay OFF before anything else
#if ENABLE_RELAY
  pinMode(PIN_RELAY, OUTPUT);
  setRelayState(false);
#endif

#if ENABLE_STATUS_LEDS
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_YELLOW, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  setStatusLeds(false, true, false);
#endif

  pinMode(PIN_SOIL_MOISTURE, INPUT);
#if ENABLE_LDR
  pinMode(PIN_LDR, INPUT);
#endif
#if ENABLE_WATER_LEVEL
  pinMode(PIN_WATER_LEVEL, INPUT);
#endif

  Serial.begin(SERIAL_BAUD);
  dht.begin();
  loadCalibration();

  // Brief startup notification (valid JSON so gateway ignores/logs cleanly)
  printAck(F("BOOT"), F("TERRANODE_UNO_READY"));
  lastSampleMs = millis();
}

void loop() {
  pollSerialCommands();

  unsigned long nowMs = millis();
  if (relayActive && relayOffAtMs > 0 && (long)(nowMs - relayOffAtMs) >= 0) {
    setRelayState(false);
    relayOffAtMs = 0;
    printAck(F("OK"), F("RELAY_TIMEOUT_OFF"));
  }

  if ((unsigned long)(nowMs - lastSampleMs) >= SAMPLE_INTERVAL_MS) {
    lastSampleMs = nowMs;
    emitTelemetry();
  }
}
