// Standalone Component Test 08: Wi-Fi + MQTT Broker Connectivity Check
#include <Arduino.h>
#include "drivers/esp32_drivers.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.h.example"
#endif

static terrascout::Esp32MqttTransport transport(
    TERRASCOUT_ROBOT_ID,
    TERRASCOUT_WIFI_SSID,
    TERRASCOUT_WIFI_PASSWORD,
    TERRASCOUT_MQTT_HOST,
    TERRASCOUT_MQTT_PORT,
    TERRASCOUT_MQTT_USER,
    TERRASCOUT_MQTT_PASSWORD
);

static uint32_t last_pub = 0;

void setup() {
    Serial.begin(115200);
    transport.begin([](const std::string& payload) {
        Serial.printf("[TEST 08] Received command: %s\n", payload.c_str());
    });
    Serial.println("[TEST 08] Connecting Wi-Fi + MQTT...");
}

void loop() {
    uint32_t now = millis();
    transport.poll(now);
    if (transport.isConnected() && now - last_pub >= 5000) {
        last_pub = now;
        bool ok = transport.publish(
            terrascout::topicEvents(TERRASCOUT_ROBOT_ID),
            "{\"schema_version\":\"1.0\",\"event_id\":\"lab-ping\",\"robot_id\":\"terrascout-x1\","
            "\"timestamp\":\"2026-12-14T00:00:00Z\",\"severity\":\"INFO\","
            "\"event_type\":\"LAB_PING\",\"message\":\"MQTT loopback ok\",\"payload\":{}}",
            false
        );
        Serial.printf("[TEST 08] Published LAB_PING: %s\n", ok ? "OK" : "FAIL");
    }
    delay(10);
}
