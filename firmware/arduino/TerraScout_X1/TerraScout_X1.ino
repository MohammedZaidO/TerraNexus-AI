/*
 * TerraScout X1 — Integrated BLE GATT Firmware (Arduino IDE)
 * Protocol v1.0 BLE Transport Adapter for TerraNexus AI Android APK
 *
 * Board Package : esp32 by Espressif Systems v2.0.17
 * Board         : ESP32 Dev Module
 * Libraries     : ArduinoJson (7.2.1), ESP32Servo (3.0.5),
 *                 DHT sensor library (1.4.6), Adafruit BME280 Library (2.2.4)
 * Serial Monitor: 115200 baud
 *
 * Minimum-hardware friendly: toggle ENABLE_* flags below to 0/1 as you wire parts.
 * Motors + BLE work immediately even with all optional sensors disabled!
 */

#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include <ArduinoJson.h>
#include <Preferences.h>

// ===================== CONFIGURABLE PERIPHERAL FLAGS =====================
#define ENABLE_SERVOS          1   // Set 0 if servos not wired yet
#define ENABLE_MOISTURE        1   // Set 0 if moisture probe not wired yet
#define ENABLE_DHT22           1   // Set 1 for DHT22 (GPIO4)
#define ENABLE_BME280          0   // Set 1 for BME280 (I2C 21/22), set ENABLE_DHT22 0
#define ENABLE_ULTRASONIC      1   // Set 0 if HC-SR04 not wired yet
#define ENABLE_PUMP            1   // Set 0 if pump MOSFET not wired yet
#define ENABLE_PHYSICAL_ESTOP  0   // Set 1 once NC mushroom E-stop is wired to GPIO32->GND
#define ENABLE_BATTERY_ADC     0   // Set 1 once battery voltage divider is wired to GPIO36

// ===================== CONFIGURABLE GPIO PIN TABLE =======================
static const int PIN_L_IN1        = 27;
static const int PIN_L_IN2        = 14;
static const int PIN_L_PWM        = 12;
static const int PIN_R_IN1        = 19;
static const int PIN_R_IN2        = 18;
static const int PIN_R_PWM        = 23;
static const int PIN_MOTOR_STBY   = 13;  // Set -1 for L298N
static const int PIN_ARM_SERVO    = 25;
static const int PIN_SCOOP_SERVO  = 26;
static const int PIN_MOISTURE_ADC = 34;  // ADC1 only!
static const int PIN_DHT_DATA     = 4;
static const int PIN_TRIG         = 5;
static const int PIN_ECHO         = 35;  // Use 1k/2k divider from 5V ECHO!
static const int PIN_PUMP_GATE    = 15;
static const int PIN_PHYS_ESTOP   = 32;  // NC switch to GND
static const int PIN_BAT_ADC      = 36;  // ADC1
static const int PIN_STATUS_LED   = 2;

// ===================== SECURITY & SAFETY CONSTANTS =======================
static const char* BLE_DEVICE_NAME   = "TerraScout-X1";
static const char* BLE_PAIRING_PIN   = "2026";  // Change for competition security
static const float MAX_SPEED         = 0.85f;
static const float OBSTACLE_STOP_CM  = 35.0f;
static const int   SERVO_MIN_DEG     = 15;
static const int   SERVO_MAX_DEG     = 165;
static const unsigned long DEADMAN_MS     = 2000UL;
static const unsigned long MAX_PUMP_S     = 300UL;
static const unsigned long MAX_CMD_TTL_MS = 30000UL;

// ===================== BLE GATT UUIDs (Protocol v1.0) ====================
#define SERVICE_UUID   "7e4a0001-5c3b-4d6e-9f2a-8b1c0d3e4f5a"
#define CHAR_CMD_UUID  "7e4a0002-5c3b-4d6e-9f2a-8b1c0d3e4f5a"
#define CHAR_TEL_UUID  "7e4a0003-5c3b-4d6e-9f2a-8b1c0d3e4f5a"
#define CHAR_ACK_UUID  "7e4a0004-5c3b-4d6e-9f2a-8b1c0d3e4f5a"

#if ENABLE_SERVOS
#include <ESP32Servo.h>
Servo armServo, scoopServo;
#endif
#if ENABLE_DHT22
#include <DHT.h>
DHT dht(PIN_DHT_DATA, DHT22);
#endif
#if ENABLE_BME280
#include <Wire.h>
#include <Adafruit_BME280.h>
Adafruit_BME280 bme;
bool bmeReady = false;
#endif

Preferences prefs;
BLECharacteristic *pTelChar = nullptr;
BLECharacteristic *pAckChar = nullptr;

// Session & safety state
volatile bool bleConnected   = false;
bool bleAuthenticated        = false;
uint32_t lastSeqAccepted     = 0;
String rxBuffer              = "";
String pendingCmdJson        = "";
portMUX_TYPE rxMux           = portMUX_INITIALIZER_UNLOCKED;

bool estopLatched            = false;
bool physicalEstopActive     = false;
float defaultSpeed           = 0.50f;
bool motorsMoving            = false;
bool movingForward           = false;
unsigned long lastDriveMs    = 0;

bool pumpActive              = false;
unsigned long pumpStopMs     = 0;

int armAngle                 = SERVO_MIN_DEG;
int scoopAngle               = SERVO_MIN_DEG;
int calDryRaw                = 3100;
int calWetRaw                = 1250;

// Sampling FSM
enum SampleState { SM_IDLE, SM_LOWERING, SM_SCOOPING, SM_MEASURING, SM_STOWING, SM_COMPLETE };
SampleState smState          = SM_IDLE;
unsigned long smStepMs       = 0;
unsigned long lastTelemetryMs = 0;

// Cached sensor readings (NaN = unavailable -> serialized as JSON null)
float cachedMoistPct         = NAN;
int   cachedMoistRaw         = -1;
float cachedTempC            = NAN;
float cachedHumPct           = NAN;
float cachedObsCm            = NAN;
float cachedBatV             = NAN;

const int PWM_CH_L = 4; // Avoid timers 0-1 used by ESP32Servo
const int PWM_CH_R = 5;

// ===================== ACTUATOR HAL HELPERS ==============================
void setMotorChannel(int in1, int in2, int ch, float spd) {
  spd = constrain(spd, -MAX_SPEED, MAX_SPEED);
  int duty = (int)(fabs(spd) * 255.0f);
  if (spd > 0.02f) {
    digitalWrite(in1, HIGH); digitalWrite(in2, LOW);
  } else if (spd < -0.02f) {
    digitalWrite(in1, LOW);  digitalWrite(in2, HIGH);
  } else {
    digitalWrite(in1, LOW);  digitalWrite(in2, LOW);
    duty = 0;
  }
  ledcWrite(ch, duty);
}

void stopMotors() {
  setMotorChannel(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, 0.0f);
  setMotorChannel(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, 0.0f);
  motorsMoving = false;
  movingForward = false;
}

void stopPump() {
#if ENABLE_PUMP
  digitalWrite(PIN_PUMP_GATE, LOW);
#endif
  pumpActive = false;
  pumpStopMs = 0;
}

void setServoSafe(const String& ch, int deg) {
  deg = constrain(deg, SERVO_MIN_DEG, SERVO_MAX_DEG);
  if (ch == "arm") {
    armAngle = deg;
#if ENABLE_SERVOS
    armServo.write(deg);
#endif
  } else if (ch == "scoop") {
    scoopAngle = deg;
#if ENABLE_SERVOS
    scoopServo.write(deg);
#endif
  }
}

void emergencyStopAll() {
  stopMotors();
  stopPump();
  smState = SM_IDLE;
  estopLatched = true;
}

// ===================== SENSOR READERS (NULL-SAFE) ========================
void refreshSensors() {
#if ENABLE_MOISTURE
  long sum = 0;
  for (int i = 0; i < 8; i++) sum += analogRead(PIN_MOISTURE_ADC);
  int raw = (int)(sum / 8);
  if (raw < 100 || raw > 4050 || calDryRaw == calWetRaw) {
    cachedMoistRaw = -1;
    cachedMoistPct = NAN;
  } else {
    cachedMoistRaw = raw;
    float pct = 100.0f * (float)(calDryRaw - raw) / (float)(calDryRaw - calWetRaw);
    cachedMoistPct = constrain(pct, 0.0f, 100.0f);
  }
#else
  cachedMoistRaw = -1;
  cachedMoistPct = NAN;
#endif

#if ENABLE_DHT22
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  cachedTempC  = isnan(t) ? NAN : t;
  cachedHumPct = isnan(h) ? NAN : h;
#elif ENABLE_BME280
  if (bmeReady) {
    cachedTempC  = bme.readTemperature();
    cachedHumPct = bme.readHumidity();
  } else {
    cachedTempC = NAN; cachedHumPct = NAN;
  }
#else
  cachedTempC = NAN; cachedHumPct = NAN;
#endif

#if ENABLE_ULTRASONIC
  digitalWrite(PIN_TRIG, LOW);  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long us = pulseIn(PIN_ECHO, HIGH, 20000UL);
  cachedObsCm = (us == 0) ? NAN : ((float)us * 0.0343f * 0.5f);
#else
  cachedObsCm = NAN;
#endif

#if ENABLE_BATTERY_ADC
  uint32_t mv = analogReadMilliVolts(PIN_BAT_ADC);
  float v = ((float)mv / 1000.0f) * 4.0f;
  cachedBatV = (v >= 3.0f && v <= 30.0f) ? v : NAN;
#else
  cachedBatV = NAN;
#endif
}

// ===================== BLE NOTIFICATIONS =================================
const char* smStateName() {
  switch (smState) {
    case SM_LOWERING:  return "LOWERING";
    case SM_SCOOPING:  return "SCOOPING";
    case SM_MEASURING: return "MEASURING";
    case SM_STOWING:   return "STOWING";
    case SM_COMPLETE:  return "COMPLETE";
    default:           return "IDLE";
  }
}

void sendAck(const String& id, const char* status, const char* msg, const char* err = nullptr) {
  if (!bleConnected || !pAckChar) return;
  JsonDocument doc;
  doc["id"]    = id;
  doc["st"]    = status;
  doc["msg"]   = msg;
  if (err) doc["err"] = err; else doc["err"] = nullptr;
  doc["up_ms"] = millis();
  String out;
  serializeJson(doc, out);
  out += "\n";
  pAckChar->setValue(out.c_str());
  pAckChar->notify();
}

void sendTelemetry() {
  if (!bleConnected || !pTelChar) return;
  JsonDocument doc;
  doc["v"]          = "1.0";
  doc["rid"]        = "terrascout-x1";
  doc["up_ms"]      = millis();
  doc["owner"]      = "ble";
  doc["auth"]       = bleAuthenticated;
  doc["estop"]      = estopLatched;
  doc["phys_estop"] = physicalEstopActive;
  doc["pump"]       = pumpActive;
  doc["sm_state"]   = smStateName();
  doc["spd"]        = defaultSpeed;
  if (isnan(cachedMoistPct)) doc["moist"]     = nullptr; else doc["moist"]     = roundf(cachedMoistPct * 10.0f) / 10.0f;
  if (cachedMoistRaw < 0)    doc["moist_raw"] = nullptr; else doc["moist_raw"] = cachedMoistRaw;
  if (isnan(cachedTempC))    doc["temp"]      = nullptr; else doc["temp"]      = roundf(cachedTempC * 10.0f) / 10.0f;
  if (isnan(cachedHumPct))   doc["hum"]       = nullptr; else doc["hum"]       = roundf(cachedHumPct * 10.0f) / 10.0f;
  if (isnan(cachedObsCm))    doc["obs_cm"]    = nullptr; else doc["obs_cm"]    = roundf(cachedObsCm * 10.0f) / 10.0f;
  if (isnan(cachedBatV))     doc["bat_v"]     = nullptr; else doc["bat_v"]     = roundf(cachedBatV * 100.0f) / 100.0f;
  doc["arm"]        = armAngle;
  doc["scoop"]      = scoopAngle;
  doc["dry_raw"]    = calDryRaw;
  doc["wet_raw"]    = calWetRaw;

  String out;
  serializeJson(doc, out);
  out += "\n";
  pTelChar->setValue(out.c_str());
  pTelChar->notify();
}

// ===================== COMMAND PROCESSOR =================================
void processCommand(const String& jsonStr) {
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, jsonStr);
  if (err) {
    sendAck("invalid", "REJECTED", "Malformed JSON command", "INVALID_JSON");
    return;
  }

  String id  = doc["id"]  | "cmd";
  String act = doc["act"] | "";
  uint32_t seq    = doc["seq"]    | 0;
  uint32_t ttl_ms = doc["ttl_ms"] | 15000;
  JsonObject p    = doc["p"];

  bool isSafetyStop = (act == "EMERGENCY_STOP" || act == "STOP" || act == "PUMP_OFF");

  // 1. Safety stops ALWAYS execute immediately regardless of auth, seq, or TTL
  if (act == "EMERGENCY_STOP") {
    emergencyStopAll();
    sendAck(id, "COMPLETED", "Emergency stop latched");
    sendTelemetry();
    return;
  }
  if (act == "STOP") {
    stopMotors();
    sendAck(id, "STOPPED", "Motors stopped");
    return;
  }
  if (act == "PUMP_OFF") {
    stopPump();
    sendAck(id, "STOPPED", "Pump stopped");
    return;
  }

  // 2. Session-relative monotonic replay & TTL validation (no NTP required!)
  if (seq > 0 && seq <= lastSeqAccepted) {
    sendAck(id, "REJECTED", "Duplicate/replayed command sequence", "REPLAY_REJECTED");
    return;
  }
  if (ttl_ms == 0 || ttl_ms > MAX_CMD_TTL_MS) {
    sendAck(id, "EXPIRED", "Invalid or expired command TTL", "COMMAND_EXPIRED");
    return;
  }
  if (seq > 0) lastSeqAccepted = seq;

  // 3. BLE session authentication
  if (act == "AUTH") {
    const char* pin = p["pin"] | "";
    if (strcmp(pin, BLE_PAIRING_PIN) == 0) {
      bleAuthenticated = true;
      sendAck(id, "COMPLETED", "BLE session authenticated");
      sendTelemetry();
    } else {
      sendAck(id, "REJECTED", "Invalid pairing PIN", "AUTH_FAILED");
    }
    return;
  }

  if (act == "READ_SENSORS") {
    refreshSensors();
    sendTelemetry();
    sendAck(id, "COMPLETED", "Sensors refreshed");
    return;
  }

  if (!bleAuthenticated) {
    sendAck(id, "REJECTED", "Authenticate with PIN first", "AUTH_REQUIRED");
    return;
  }

  // 4. E-stop reset (refused if physical NC switch is still latched!)
  if (act == "RESET_ESTOP") {
    if (physicalEstopActive) {
      sendAck(id, "REJECTED", "Release physical E-stop switch first", "PHYSICAL_ESTOP_ACTIVE");
      return;
    }
    estopLatched = false;
    sendAck(id, "COMPLETED", "Emergency stop cleared");
    sendTelemetry();
    return;
  }

  if (estopLatched || physicalEstopActive) {
    sendAck(id, "REJECTED", "Emergency stop is active", "ESTOP_ACTIVE");
    return;
  }

  // 5. Actuator commands with single-actuator safety interlocks
  if (act == "SET_SPEED") {
    defaultSpeed = constrain((float)(p["spd"] | 0.5f), 0.1f, MAX_SPEED);
    sendAck(id, "COMPLETED", "Speed updated");
    return;
  }

  if (act == "MOVE") {
    if (pumpActive || smState != SM_IDLE) {
      sendAck(id, "REJECTED", "Cannot drive while pump or sampling arm is active", "INTERLOCK_ACTIVE");
      return;
    }
    String dir = p["dir"] | "stop";
    float spd  = constrain((float)(p["spd"] | defaultSpeed), 0.1f, MAX_SPEED);
    if (dir == "forward" && !isnan(cachedObsCm) && cachedObsCm < OBSTACLE_STOP_CM) {
      stopMotors();
      sendAck(id, "REJECTED", "Obstacle within 35 cm — forward blocked", "OBSTACLE_STOP");
      return;
    }
    if (dir == "forward") {
      setMotorChannel(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, spd);
      setMotorChannel(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, spd);
      motorsMoving = true; movingForward = true; lastDriveMs = millis();
    } else if (dir == "reverse") {
      setMotorChannel(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, -spd);
      setMotorChannel(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, -spd);
      motorsMoving = true; movingForward = false; lastDriveMs = millis();
    } else if (dir == "left") {
      setMotorChannel(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, -spd * 0.85f);
      setMotorChannel(PIN_R_IN1, PIN_R_IN2, PWM_CH_R,  spd * 0.85f);
      motorsMoving = true; movingForward = false; lastDriveMs = millis();
    } else if (dir == "right") {
      setMotorChannel(PIN_L_IN1, PIN_L_IN2, PWM_CH_L,  spd * 0.85f);
      setMotorChannel(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, -spd * 0.85f);
      motorsMoving = true; movingForward = false; lastDriveMs = millis();
    } else {
      stopMotors();
    }
    sendAck(id, "EXECUTING", "Move command applied");
    return;
  }

  if (act == "SET_SERVO") {
    if (motorsMoving || pumpActive) {
      sendAck(id, "REJECTED", "Stop motors/pump before moving servo", "INTERLOCK_ACTIVE");
      return;
    }
    String ch = p["ch"] | "arm";
    int deg   = p["deg"] | 90;
    setServoSafe(ch, deg);
    sendAck(id, "COMPLETED", "Servo positioned");
    sendTelemetry();
    return;
  }

  if (act == "SAMPLE_SOIL") {
    if (motorsMoving || pumpActive) {
      sendAck(id, "REJECTED", "Stop motors/pump before soil sampling", "INTERLOCK_ACTIVE");
      return;
    }
    smState = SM_LOWERING;
    smStepMs = millis();
    setServoSafe("arm", 130);
    sendAck(id, "EXECUTING", "Automated soil sampling started");
    sendTelemetry();
    return;
  }

  if (act == "CALIBRATE_MOISTURE") {
    int d = p["dry_raw"] | calDryRaw;
    int w = p["wet_raw"] | calWetRaw;
    if (d <= w || d < 200 || w < 100 || d > 4095) {
      sendAck(id, "REJECTED", "Invalid calibration points (require dry_raw > wet_raw)", "INVALID_CAL");
      return;
    }
    calDryRaw = d; calWetRaw = w;
    prefs.begin("terrascout", false);
    prefs.putInt("dry_raw", calDryRaw);
    prefs.putInt("wet_raw", calWetRaw);
    prefs.end();
    refreshSensors();
    sendAck(id, "COMPLETED", "Moisture calibration saved to NVS");
    sendTelemetry();
    return;
  }

  if (act == "PUMP_ON") {
    if (motorsMoving || smState != SM_IDLE) {
      sendAck(id, "REJECTED", "Stop motors/sampling before running pump", "INTERLOCK_ACTIVE");
      return;
    }
    unsigned long durS = p["dur_s"] | 3;
    if (durS < 1 || durS > MAX_PUMP_S) {
      sendAck(id, "REJECTED", "Pump duration out of bounds (1..300s)", "PUMP_BOUNDS");
      return;
    }
    pumpActive = true;
    pumpStopMs = millis() + (durS * 1000UL);
#if ENABLE_PUMP
    digitalWrite(PIN_PUMP_GATE, HIGH);
#endif
    sendAck(id, "EXECUTING", "Plain-water pump active (bounded)");
    sendTelemetry();
    return;
  }

  sendAck(id, "REJECTED", "Unknown command action", "UNKNOWN_ACTION");
}

// ===================== BLE CALLBACKS =====================================
class RoverServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer* pServer) override {
    bleConnected = true;
    bleAuthenticated = false;
    lastSeqAccepted = 0;
    Serial.println("[BLE] Client connected — awaiting PIN AUTH.");
  }
  void onDisconnect(BLEServer* pServer) override {
    bleConnected = false;
    bleAuthenticated = false;
    stopMotors();
    stopPump();
    smState = SM_IDLE;
    Serial.println("[BLE] Client disconnected — motors & pump STOPPED. Re-advertising.");
    pServer->startAdvertising();
  }
};

class RoverCmdCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* pChar) override {
    std::string val = pChar->getValue();
    if (val.empty()) return;
    portENTER_CRITICAL(&rxMux);
    rxBuffer += String(val.c_str());
    int nl = rxBuffer.indexOf('\n');
    if (nl >= 0) {
      pendingCmdJson = rxBuffer.substring(0, nl);
      rxBuffer = rxBuffer.substring(nl + 1);
    } else if (rxBuffer.startsWith("{") && rxBuffer.endsWith("}")) {
      pendingCmdJson = rxBuffer;
      rxBuffer = "";
    }
    if (rxBuffer.length() > 512) rxBuffer = "";
    portEXIT_CRITICAL(&rxMux);
  }
};

// ===================== SETUP & LOOP ======================================
void setup() {
  Serial.begin(115200);
  delay(200);

  // Safe boot outputs first
  pinMode(PIN_L_IN1, OUTPUT); pinMode(PIN_L_IN2, OUTPUT);
  pinMode(PIN_R_IN1, OUTPUT); pinMode(PIN_R_IN2, OUTPUT);
  if (PIN_MOTOR_STBY >= 0) { pinMode(PIN_MOTOR_STBY, OUTPUT); digitalWrite(PIN_MOTOR_STBY, HIGH); }
  ledcSetup(PWM_CH_L, 20000, 8); ledcAttachPin(PIN_L_PWM, PWM_CH_L);
  ledcSetup(PWM_CH_R, 20000, 8); ledcAttachPin(PIN_R_PWM, PWM_CH_R);
  stopMotors();

#if ENABLE_PUMP
  pinMode(PIN_PUMP_GATE, OUTPUT);
  digitalWrite(PIN_PUMP_GATE, LOW);
#endif
#if ENABLE_PHYSICAL_ESTOP
  pinMode(PIN_PHYS_ESTOP, INPUT_PULLUP);
#endif
  pinMode(PIN_STATUS_LED, OUTPUT);

  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);

  // Load saved moisture calibration
  prefs.begin("terrascout", true);
  calDryRaw = prefs.getInt("dry_raw", 3100);
  calWetRaw = prefs.getInt("wet_raw", 1250);
  prefs.end();

#if ENABLE_SERVOS
  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  armServo.setPeriodHertz(50);   armServo.attach(PIN_ARM_SERVO, 500, 2400);
  scoopServo.setPeriodHertz(50); scoopServo.attach(PIN_SCOOP_SERVO, 500, 2400);
  armServo.write(SERVO_MIN_DEG);
  scoopServo.write(SERVO_MIN_DEG);
#endif
#if ENABLE_DHT22
  dht.begin();
#endif
#if ENABLE_BME280
  Wire.begin(21, 22);
  bmeReady = bme.begin(0x76) || bme.begin(0x77);
#endif
#if ENABLE_ULTRASONIC
  pinMode(PIN_TRIG, OUTPUT); pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);
#endif

  // Initialize BLE GATT Server
  BLEDevice::init(BLE_DEVICE_NAME);
  BLEDevice::setMTU(517);
  BLEServer *pServer = BLEDevice::createServer();
  pServer->setCallbacks(new RoverServerCallbacks());

  BLEService *pService = pServer->createService(SERVICE_UUID);
  BLECharacteristic *pCmd = pService->createCharacteristic(
      CHAR_CMD_UUID, BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR);
  pCmd->setCallbacks(new RoverCmdCallbacks());

  pTelChar = pService->createCharacteristic(
      CHAR_TEL_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
  pTelChar->addDescriptor(new BLE2902());

  pAckChar = pService->createCharacteristic(
      CHAR_ACK_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  pAckChar->addDescriptor(new BLE2902());

  pService->start();
  BLEAdvertising *pAdv = BLEDevice::getAdvertising();
  pAdv->addServiceUUID(SERVICE_UUID);
  pAdv->setScanResponse(true);
  pAdv->start();

  Serial.println("=== TerraScout X1 BLE GATT Firmware v1.0 Ready ===");
  Serial.println("Advertising as TerraScout-X1 (PIN: 2026)");
}

void loop() {
  unsigned long now = millis();

  // 1. Hardware physical E-stop check (independent of BLE/auth)
#if ENABLE_PHYSICAL_ESTOP
  bool rawSwitchOpen = (digitalRead(PIN_PHYS_ESTOP) == HIGH); // NC opens -> HIGH
  physicalEstopActive = rawSwitchOpen;
  if (physicalEstopActive) {
    emergencyStopAll();
  }
#endif

  // 2. Deadman timeout on drive motors
  if (motorsMoving && (now - lastDriveMs >= DEADMAN_MS)) {
    stopMotors();
  }

  // 3. Forward obstacle auto-stop
  if (motorsMoving && movingForward && !isnan(cachedObsCm) && cachedObsCm < OBSTACLE_STOP_CM) {
    stopMotors();
  }

  // 4. Pump hard runtime cutoff
  if (pumpActive && now >= pumpStopMs) {
    stopPump();
    sendTelemetry();
  }

  // 5. Non-blocking automated soil sampling FSM
  if (smState != SM_IDLE && smState != SM_COMPLETE) {
    if (smState == SM_LOWERING && now - smStepMs >= 1200) {
      smState = SM_SCOOPING; smStepMs = now;
      setServoSafe("scoop", 125);
    } else if (smState == SM_SCOOPING && now - smStepMs >= 1200) {
      smState = SM_MEASURING; smStepMs = now;
      refreshSensors();
    } else if (smState == SM_MEASURING && now - smStepMs >= 1500) {
      smState = SM_STOWING; smStepMs = now;
      setServoSafe("scoop", SERVO_MIN_DEG);
      setServoSafe("arm", SERVO_MIN_DEG);
    } else if (smState == SM_STOWING && now - smStepMs >= 1200) {
      smState = SM_COMPLETE; smStepMs = now;
      sendTelemetry();
      smState = SM_IDLE;
    }
  }

  // 6. Process queued BLE command safely on main loop
  String cmdToRun = "";
  portENTER_CRITICAL(&rxMux);
  if (pendingCmdJson.length() > 0) {
    cmdToRun = pendingCmdJson;
    pendingCmdJson = "";
  }
  portEXIT_CRITICAL(&rxMux);
  if (cmdToRun.length() > 0) {
    processCommand(cmdToRun);
  }

  // 7. Periodic sensor refresh & BLE telemetry notification (1 Hz)
  if (now - lastTelemetryMs >= 1000) {
    lastTelemetryMs = now;
    refreshSensors();
    digitalWrite(PIN_STATUS_LED, bleConnected ? HIGH : !digitalRead(PIN_STATUS_LED));
    sendTelemetry();
  }
}
