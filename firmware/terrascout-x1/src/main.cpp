#if defined(ARDUINO) && defined(ESP32)

#include <Arduino.h>
#include <esp_task_wdt.h>
#include <time.h>

#include "config.h"
#include "hardware_profiles.h"
#include "rover_controller.h"
#include "drivers/esp32_drivers.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.h.example"
#endif

using namespace terrascout;

static HardwareProfile         g_profile = getActiveHardwareProfile();
static Esp32Clock              g_clock;
static Esp32MotorDriver        g_motors(g_profile);
static Esp32ServoDriver        g_servos(g_profile);
static Esp32SoilMoistureSensor g_moisture(g_profile.soil_moisture_adc_pin);
static Esp32EnvSensor          g_env(g_profile);
static Esp32ObstacleSensor     g_obstacle(g_profile.ultrasonic_trig_pin, g_profile.ultrasonic_echo_pin);
static Esp32GpsSensor          g_gps(g_profile.gps_rx_pin, g_profile.gps_tx_pin, g_profile.gps_baud);
static Esp32FlowSensor         g_flow(g_profile.flow_sensor_pin);
static Esp32PumpDriver         g_pump(g_profile.pump_pin, g_profile.pump_active_high);
static Esp32BatteryMonitor     g_battery(g_profile.battery_adc_pin, g_profile.battery_divider_ratio);
static Esp32EstopInput         g_estop(g_profile.estop_pin, g_profile.estop_active_low);
static Esp32StatusLed          g_led(g_profile.status_led_pin);
static Esp32MqttTransport      g_transport(
    TERRASCOUT_ROBOT_ID,
    TERRASCOUT_WIFI_SSID,
    TERRASCOUT_WIFI_PASSWORD,
    TERRASCOUT_MQTT_HOST,
    TERRASCOUT_MQTT_PORT,
    TERRASCOUT_MQTT_USER,
    TERRASCOUT_MQTT_PASSWORD
);

static RoverController* g_controller = nullptr;

void setup() {
    Serial.begin(115200);
    Serial.printf("\n[TerraScout X1] Booting firmware %s (profile=%s, protocol=%s)\n",
                  FIRMWARE_VERSION, g_profile.name, PROTOCOL_VERSION);

    // Hardware task watchdog for automatic recovery from stalls
    esp_task_wdt_init(WATCHDOG_TIMEOUT_SECONDS, true);
    esp_task_wdt_add(nullptr);

    RoverHardware hw;
    hw.clock         = &g_clock;
    hw.motors        = &g_motors;
    hw.servos        = &g_servos;
    hw.soil_moisture = &g_moisture;
    hw.env_sensor    = &g_env;
    hw.obstacle      = &g_obstacle;
    hw.gps           = &g_gps;
    hw.flow          = &g_flow;
    hw.pump          = &g_pump;
    hw.battery       = &g_battery;
    hw.estop_input   = &g_estop;
    hw.status_led    = &g_led;
    hw.transport     = &g_transport;

    static RoverController controller(TERRASCOUT_ROBOT_ID, hw);
    g_controller = &controller;
    g_controller->begin(); // Motors stopped, pump OFF, servos stowed

    configTime(0, 0, "pool.ntp.org", "time.nist.gov");

    g_transport.begin([](const std::string& payload) {
        if (g_controller) {
            g_controller->handleCommandJson(payload);
        }
    });
}

void loop() {
    esp_task_wdt_reset();
    g_transport.poll(g_clock.millisNow());
    if (g_controller) {
        g_controller->tick();
    }
    delay(5); // Short yield for Wi-Fi/FreeRTOS tasks (non-blocking)
}

#endif // ARDUINO && ESP32
