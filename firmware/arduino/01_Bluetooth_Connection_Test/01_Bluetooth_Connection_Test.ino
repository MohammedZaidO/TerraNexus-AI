/*
 * TerraScout X1 — 01_Bluetooth_Connection_Test.ino
 * Verifies ESP32 BLE GATT advertising ("TerraScout-X1") and round-trip
 * Command -> ACK + Telemetry notifications with the TerraNexus AI Android APK.
 *
 * Board: ESP32 Dev Module (esp32 by Espressif Systems v2.0.17)
 * Serial Monitor: 115200 baud
 */
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

#define SERVICE_UUID   "7e4a0001-5c3b-4d6e-9f2a-8b1c0d3e4f5a"
#define CHAR_CMD_UUID  "7e4a0002-5c3b-4d6e-9f2a-8b1c0d3e4f5a"
#define CHAR_TEL_UUID  "7e4a0003-5c3b-4d6e-9f2a-8b1c0d3e4f5a"
#define CHAR_ACK_UUID  "7e4a0004-5c3b-4d6e-9f2a-8b1c0d3e4f5a"

BLECharacteristic *pTelChar = nullptr;
BLECharacteristic *pAckChar = nullptr;
bool clientConnected = false;
unsigned long lastTelemetryMs = 0;

class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer *pServer) override {
    clientConnected = true;
    Serial.println("[BLE] Android APK connected.");
  }
  void onDisconnect(BLEServer *pServer) override {
    clientConnected = false;
    Serial.println("[BLE] Disconnected — restarting advertising.");
    pServer->startAdvertising();
  }
};

class CmdCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *pChar) override {
    std::string rx = pChar->getValue();
    Serial.print("[BLE RX] ");
    Serial.println(rx.c_str());
    if (pAckChar && clientConnected) {
      String ack = "{\"id\":\"ble-test\",\"st\":\"COMPLETED\",\"msg\":\"Echo OK\",\"err\":null,\"up_ms\":" + String(millis()) + "}\n";
      pAckChar->setValue(ack.c_str());
      pAckChar->notify();
    }
  }
};

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("=== TerraScout X1: 01 Bluetooth Connection Test ===");

  BLEDevice::init("TerraScout-X1");
  BLEDevice::setMTU(517);
  BLEServer *pServer = BLEDevice::createServer();
  pServer->setCallbacks(new ServerCallbacks());

  BLEService *pService = pServer->createService(SERVICE_UUID);
  BLECharacteristic *pCmd = pService->createCharacteristic(
      CHAR_CMD_UUID, BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR);
  pCmd->setCallbacks(new CmdCallbacks());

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
  Serial.println("[BLE] Advertising as TerraScout-X1. Open TerraNexus AI APK and tap Scan.");
}

void loop() {
  if (clientConnected && millis() - lastTelemetryMs >= 1000) {
    lastTelemetryMs = millis();
    String tel = "{\"v\":\"1.0\",\"rid\":\"terrascout-x1\",\"up_ms\":" + String(millis()) +
                 ",\"owner\":\"ble\",\"auth\":true,\"estop\":false,\"phys_estop\":false,"
                 "\"pump\":false,\"sm_state\":\"IDLE\",\"spd\":0.5,"
                 "\"moist\":null,\"moist_raw\":null,\"temp\":null,\"hum\":null,"
                 "\"obs_cm\":null,\"bat_v\":null,\"arm\":15,\"scoop\":15,"
                 "\"dry_raw\":3100,\"wet_raw\":1250}\n";
    pTelChar->setValue(tel.c_str());
    pTelChar->notify();
    Serial.println("[BLE TX] Telemetry heartbeat sent.");
  }
}
