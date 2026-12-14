#pragma once

#if defined(ARDUINO) && defined(ESP32)

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <Adafruit_BME280.h>
#include <TinyGPSPlus.h>
#include <time.h>

#include <algorithm>
#include <cmath>
#include <functional>

#include "config.h"
#include "hardware_profiles.h"
#include "hal_interfaces.h"
#include "protocol.h"

namespace terrascout {

class Esp32Clock : public IClock {
public:
    uint32_t millisNow() const override { return static_cast<uint32_t>(millis()); }
    int64_t epochSecondsNow() const override {
        time_t now = 0;
        time(&now);
        return static_cast<int64_t>(now);
    }
};

// =============================================================================
// Motor Driver (TB6612FNG or L298N via ESP32 LEDC PWM)
// =============================================================================
class Esp32MotorDriver : public IMotorDriver {
public:
    explicit Esp32MotorDriver(const HardwareProfile& prof) : prof_(prof) {}

    void begin() override {
        if (prof_.motor_l_in1 >= 0) pinMode(prof_.motor_l_in1, OUTPUT);
        if (prof_.motor_l_in2 >= 0) pinMode(prof_.motor_l_in2, OUTPUT);
        if (prof_.motor_r_in1 >= 0) pinMode(prof_.motor_r_in1, OUTPUT);
        if (prof_.motor_r_in2 >= 0) pinMode(prof_.motor_r_in2, OUTPUT);
        if (prof_.motor_stby >= 0) {
            pinMode(prof_.motor_stby, OUTPUT);
            digitalWrite(prof_.motor_stby, LOW); // Disabled at boot
        }
        if (prof_.motor_l_pwm >= 0) {
            ledcSetup(CH_LEFT, PWM_FREQ_HZ, PWM_RES_BITS);
            ledcAttachPin(prof_.motor_l_pwm, CH_LEFT);
        }
        if (prof_.motor_r_pwm >= 0) {
            ledcSetup(CH_RIGHT, PWM_FREQ_HZ, PWM_RES_BITS);
            ledcAttachPin(prof_.motor_r_pwm, CH_RIGHT);
        }
        stop();
    }

    void setSpeeds(float left, float right) override {
        left_  = std::max(-MAX_SPEED_LIMIT, std::min(MAX_SPEED_LIMIT, left));
        right_ = std::max(-MAX_SPEED_LIMIT, std::min(MAX_SPEED_LIMIT, right));

        bool moving = (std::fabs(left_) > 0.01f || std::fabs(right_) > 0.01f);
        if (prof_.motor_stby >= 0) {
            digitalWrite(prof_.motor_stby, moving ? HIGH : LOW);
        }
        applyChannel(prof_.motor_l_in1, prof_.motor_l_in2, CH_LEFT, left_);
        applyChannel(prof_.motor_r_in1, prof_.motor_r_in2, CH_RIGHT, right_);
    }

    void stop() override {
        left_  = 0.0f;
        right_ = 0.0f;
        if (prof_.motor_l_in1 >= 0) digitalWrite(prof_.motor_l_in1, LOW);
        if (prof_.motor_l_in2 >= 0) digitalWrite(prof_.motor_l_in2, LOW);
        if (prof_.motor_r_in1 >= 0) digitalWrite(prof_.motor_r_in1, LOW);
        if (prof_.motor_r_in2 >= 0) digitalWrite(prof_.motor_r_in2, LOW);
        if (prof_.motor_l_pwm >= 0) ledcWrite(CH_LEFT, 0);
        if (prof_.motor_r_pwm >= 0) ledcWrite(CH_RIGHT, 0);
        if (prof_.motor_stby >= 0)  digitalWrite(prof_.motor_stby, LOW);
    }

    float leftSpeed() const override { return left_; }
    float rightSpeed() const override { return right_; }

private:
    static constexpr uint8_t  CH_LEFT      = 0;
    static constexpr uint8_t  CH_RIGHT     = 1;
    static constexpr uint32_t PWM_FREQ_HZ  = 20000;
    static constexpr uint8_t  PWM_RES_BITS = 8;

    void applyChannel(int8_t in1, int8_t in2, uint8_t ch, float spd) {
        if (in1 < 0 || in2 < 0) return;
        if (spd > 0.01f) {
            digitalWrite(in1, HIGH);
            digitalWrite(in2, LOW);
        } else if (spd < -0.01f) {
            digitalWrite(in1, LOW);
            digitalWrite(in2, HIGH);
        } else {
            digitalWrite(in1, LOW);
            digitalWrite(in2, LOW);
        }
        uint32_t duty = static_cast<uint32_t>(std::fabs(spd) * 255.0f);
        ledcWrite(ch, std::min<uint32_t>(255, duty));
    }

    HardwareProfile prof_;
    float left_  = 0.0f;
    float right_ = 0.0f;
};

// =============================================================================
// Servo Driver (50Hz LEDC PWM, hard-clamped to ServoLimits)
// =============================================================================
class Esp32ServoDriver : public IServoDriver {
public:
    Esp32ServoDriver(const HardwareProfile& prof, const ServoLimits& limits = ServoLimits{})
        : prof_(prof), limits_(limits) {}

    void begin() override {
        attach(prof_.servo_arm_pin,   CH_ARM);
        attach(prof_.servo_scoop_pin, CH_SCOOP);
        attach(prof_.servo_aux_pin,   CH_AUX);
        stowSafe();
    }

    bool setAngle(ServoChannel channel, uint8_t angle_deg) override {
        uint8_t clamped = clampAngle(channel, angle_deg);
        angles_[static_cast<uint8_t>(channel)] = clamped;
        int8_t pin = pinFor(channel);
        if (pin < 0) return false;
        // 50Hz period = 20,000 us; map 0..180 deg -> 500..2400 us
        uint32_t us = 500 + (static_cast<uint32_t>(clamped) * 1900u) / 180u;
        uint32_t duty = (us * ((1u << PWM_RES_BITS) - 1u)) / 20000u;
        ledcWrite(chFor(channel), duty);
        return true;
    }

    uint8_t getAngle(ServoChannel channel) const override {
        return angles_[static_cast<uint8_t>(channel)];
    }

    void stowSafe() override {
        setAngle(ServoChannel::ARM,   limits_.arm_stow_deg);
        setAngle(ServoChannel::SCOOP, limits_.scoop_open_deg);
        setAngle(ServoChannel::AUX,   limits_.aux_home_deg);
    }

private:
    static constexpr uint8_t  CH_ARM       = 2;
    static constexpr uint8_t  CH_SCOOP     = 3;
    static constexpr uint8_t  CH_AUX       = 4;
    static constexpr uint32_t PWM_FREQ_HZ  = 50;
    static constexpr uint8_t  PWM_RES_BITS = 16;

    void attach(int8_t pin, uint8_t ch) {
        if (pin < 0) return;
        ledcSetup(ch, PWM_FREQ_HZ, PWM_RES_BITS);
        ledcAttachPin(pin, ch);
    }

    int8_t pinFor(ServoChannel ch) const {
        if (ch == ServoChannel::ARM)   return prof_.servo_arm_pin;
        if (ch == ServoChannel::SCOOP) return prof_.servo_scoop_pin;
        return prof_.servo_aux_pin;
    }

    uint8_t chFor(ServoChannel ch) const {
        if (ch == ServoChannel::ARM)   return CH_ARM;
        if (ch == ServoChannel::SCOOP) return CH_SCOOP;
        return CH_AUX;
    }

    uint8_t clampAngle(ServoChannel ch, uint8_t deg) const {
        if (ch == ServoChannel::ARM)
            return std::max(limits_.arm_min_deg, std::min(limits_.arm_max_deg, deg));
        if (ch == ServoChannel::SCOOP)
            return std::max(limits_.scoop_min_deg, std::min(limits_.scoop_max_deg, deg));
        return std::max(limits_.aux_min_deg, std::min(limits_.aux_max_deg, deg));
    }

    HardwareProfile prof_;
    ServoLimits     limits_;
    uint8_t         angles_[3] = {25, 35, 90};
};

// =============================================================================
// Capacitive Soil Moisture Sensor (ADC1 multisampling + validity checks)
// =============================================================================
class Esp32SoilMoistureSensor : public ISoilMoistureSensor {
public:
    Esp32SoilMoistureSensor(int8_t adc_pin, MoistureCalibration cal = MoistureCalibration{})
        : pin_(adc_pin), cal_(cal) {}

    void begin() override {
        if (pin_ >= 0) {
            analogReadResolution(12);
            pinMode(pin_, INPUT);
        }
    }

    SoilMoistureReading read() override {
        SoilMoistureReading r;
        if (pin_ < 0) return r;

        uint32_t sum = 0;
        constexpr int SAMPLES = 8;
        for (int i = 0; i < SAMPLES; ++i) {
            sum += static_cast<uint32_t>(analogRead(pin_));
        }
        float raw = static_cast<float>(sum) / static_cast<float>(SAMPLES);
        // Stuck-at-rail fault check (open/shorted probe)
        if (raw < 50.0f || raw > 4050.0f) {
            return r; // valid=false -> serialized as JSON null
        }
        float denom = (cal_.dry_raw - cal_.wet_raw);
        if (std::fabs(denom) < 1.0f) return r;
        float pct = ((cal_.dry_raw - raw) / denom) * 100.0f;
        pct = std::max(0.0f, std::min(100.0f, pct));
        r.raw_adc            = raw;
        r.calibrated_percent = pct;
        r.valid              = true;
        return r;
    }

private:
    int8_t              pin_;
    MoistureCalibration cal_;
};

// =============================================================================
// Environmental Sensor (DHT22 or BME280 selectable via HardwareProfile)
// =============================================================================
class Esp32EnvSensor : public IEnvSensor {
public:
    explicit Esp32EnvSensor(const HardwareProfile& prof)
        : prof_(prof),
          dht_(prof.dht_pin >= 0 ? static_cast<uint8_t>(prof.dht_pin) : 4, DHT22) {}

    void begin() override {
        if (prof_.env_sensor_type == EnvSensorType::DHT22 && prof_.dht_pin >= 0) {
            dht_.begin();
            ready_ = true;
        } else if (prof_.env_sensor_type == EnvSensorType::BME280 &&
                   prof_.i2c_sda_pin >= 0 && prof_.i2c_scl_pin >= 0) {
            Wire.begin(prof_.i2c_sda_pin, prof_.i2c_scl_pin);
            ready_ = bme_.begin(prof_.bme280_i2c_addr);
        }
    }

    EnvReading read() override {
        EnvReading r;
        if (!ready_) return r;

        float t = NAN, h = NAN;
        if (prof_.env_sensor_type == EnvSensorType::DHT22) {
            t = dht_.readTemperature();
            h = dht_.readHumidity();
        } else if (prof_.env_sensor_type == EnvSensorType::BME280) {
            t = bme_.readTemperature();
            h = bme_.readHumidity();
        }
        if (std::isnan(t) || std::isnan(h) || t < -20.0f || t > 80.0f || h < 0.0f || h > 100.0f) {
            return r;
        }
        r.air_temperature_c    = t;
        r.air_humidity_percent = h;
        r.valid                = true;
        return r;
    }

private:
    HardwareProfile prof_;
    DHT             dht_;
    Adafruit_BME280 bme_;
    bool            ready_ = false;
};

// =============================================================================
// Ultrasonic Obstacle Sensor (HC-SR04 with 25ms timeout guard)
// =============================================================================
class Esp32ObstacleSensor : public IObstacleSensor {
public:
    Esp32ObstacleSensor(int8_t trig_pin, int8_t echo_pin)
        : trig_(trig_pin), echo_(echo_pin) {}

    void begin() override {
        if (trig_ >= 0 && echo_ >= 0) {
            pinMode(trig_, OUTPUT);
            digitalWrite(trig_, LOW);
            pinMode(echo_, INPUT);
        }
    }

    std::optional<float> readDistanceCm() override {
        if (trig_ < 0 || echo_ < 0) return std::nullopt;
        digitalWrite(trig_, LOW);
        delayMicroseconds(2);
        digitalWrite(trig_, HIGH);
        delayMicroseconds(10);
        digitalWrite(trig_, LOW);

        unsigned long dur = pulseIn(echo_, HIGH, 25000UL); // 25ms max (~4.2m)
        if (dur == 0) return std::nullopt;
        float cm = static_cast<float>(dur) * 0.0343f * 0.5f;
        if (cm < 2.0f || cm > 450.0f) return std::nullopt;
        return cm;
    }

private:
    int8_t trig_;
    int8_t echo_;
};

// =============================================================================
// Optional GPS Sensor (UART2 + TinyGPS++)
// =============================================================================
class Esp32GpsSensor : public IGpsSensor {
public:
    Esp32GpsSensor(int8_t rx_pin, int8_t tx_pin, uint32_t baud)
        : rx_(rx_pin), tx_(tx_pin), baud_(baud) {}

    void begin() override {
        if (rx_ >= 0 && tx_ >= 0) {
            Serial2.begin(baud_, SERIAL_8N1, rx_, tx_);
            enabled_ = true;
        }
    }

    void poll() override {
        if (!enabled_) return;
        while (Serial2.available() > 0) {
            gps_.encode(static_cast<char>(Serial2.read()));
        }
    }

    GpsReading read() const override {
        GpsReading r;
        if (!enabled_) return r;
        if (gps_.location.isValid() && gps_.location.age() < 10000) {
            r.latitude  = gps_.location.lat();
            r.longitude = gps_.location.lng();
            r.has_fix   = true;
        }
        return r;
    }

private:
    int8_t              rx_;
    int8_t              tx_;
    uint32_t            baud_;
    bool                enabled_ = false;
    mutable TinyGPSPlus gps_;
};

// =============================================================================
// Optional Hall-Effect Flow Sensor (ISR pulse counter)
// =============================================================================
extern volatile uint32_t g_flow_pulse_count;
void IRAM_ATTR terrascoutFlowPulseIsr();

class Esp32FlowSensor : public IFlowSensor {
public:
    explicit Esp32FlowSensor(int8_t pin, float pulses_per_liter = 450.0f)
        : pin_(pin), ppl_(pulses_per_liter) {}

    void begin() override {
        if (pin_ >= 0) {
            pinMode(pin_, INPUT_PULLUP);
            g_flow_pulse_count = 0;
            attachInterrupt(digitalPinToInterrupt(pin_), terrascoutFlowPulseIsr, RISING);
        }
    }

    std::optional<float> readVolumeLiters() const override {
        if (pin_ < 0 || ppl_ <= 0.0f) return std::nullopt;
        return static_cast<float>(g_flow_pulse_count) / ppl_;
    }

    void resetVolume() override { g_flow_pulse_count = 0; }

private:
    int8_t pin_;
    float  ppl_;
};

// =============================================================================
// Pump MOSFET / Relay Driver (Safe default OFF)
// =============================================================================
class Esp32PumpDriver : public IPumpDriver {
public:
    Esp32PumpDriver(int8_t pin, bool active_high)
        : pin_(pin), active_high_(active_high) {}

    void begin() override {
        if (pin_ >= 0) {
            pinMode(pin_, OUTPUT);
            setOn(false);
        }
    }

    void setOn(bool on) override {
        on_ = on;
        if (pin_ >= 0) {
            bool level = active_high_ ? on : !on;
            digitalWrite(pin_, level ? HIGH : LOW);
        }
    }

    bool isOn() const override { return on_; }

private:
    int8_t pin_;
    bool   active_high_;
    bool   on_ = false;
};

// =============================================================================
// Optional Battery Voltage Monitor (ADC1 voltage divider)
// =============================================================================
class Esp32BatteryMonitor : public IBatteryMonitor {
public:
    Esp32BatteryMonitor(int8_t adc_pin, float divider_ratio)
        : pin_(adc_pin), ratio_(divider_ratio) {}

    void begin() override {
        if (pin_ >= 0) {
            analogReadResolution(12);
            pinMode(pin_, INPUT);
        }
    }

    BatteryReading read() override {
        BatteryReading r;
        if (pin_ < 0) return r;
        uint32_t mv = analogReadMilliVolts(pin_);
        float v = (static_cast<float>(mv) / 1000.0f) * ratio_;
        if (v < 3.0f || v > 30.0f) return r; // Unconnected/invalid divider
        // 3S LiPo / 12V SLA nominal mapping (9.6V..12.6V)
        float pct = ((v - 9.6f) / (12.6f - 9.6f)) * 100.0f;
        pct = std::max(0.0f, std::min(100.0f, pct));
        r.voltage = v;
        r.percent = pct;
        r.valid   = true;
        return r;
    }

private:
    int8_t pin_;
    float  ratio_;
};

// =============================================================================
// Physical Emergency Stop Switch Input
// =============================================================================
class Esp32EstopInput : public IEstopInput {
public:
    Esp32EstopInput(int8_t pin, bool active_low)
        : pin_(pin), active_low_(active_low) {}

    void begin() override {
        if (pin_ >= 0) {
            pinMode(pin_, INPUT_PULLUP);
        }
    }

    bool isTriggered() const override {
        if (pin_ < 0) return false;
        int val = digitalRead(pin_);
        return active_low_ ? (val == LOW) : (val == HIGH);
    }

private:
    int8_t pin_;
    bool   active_low_;
};

// =============================================================================
// Non-blocking Status LED
// =============================================================================
class Esp32StatusLed : public IStatusLed {
public:
    explicit Esp32StatusLed(int8_t pin) : pin_(pin) {}

    void begin() override {
        if (pin_ >= 0) {
            pinMode(pin_, OUTPUT);
            digitalWrite(pin_, LOW);
        }
    }

    void setPattern(LedPattern pattern) override { pattern_ = pattern; }

    void tick(uint32_t now_ms) override {
        if (pin_ < 0) return;
        uint32_t period_ms = 1000;
        switch (pattern_) {
            case LedPattern::BOOTING:   period_ms = 250;  break;
            case LedPattern::CONNECTED: period_ms = 2000; break;
            case LedPattern::OFFLINE:   period_ms = 800;  break;
            case LedPattern::SAMPLING:  period_ms = 400;  break;
            case LedPattern::ESTOP:     period_ms = 120;  break;
            case LedPattern::FAULT:     period_ms = 150;  break;
        }
        if ((now_ms - last_toggle_ms_) >= period_ms) {
            last_toggle_ms_ = now_ms;
            led_on_ = !led_on_;
            digitalWrite(pin_, led_on_ ? HIGH : LOW);
        }
    }

private:
    int8_t     pin_;
    LedPattern pattern_        = LedPattern::BOOTING;
    uint32_t   last_toggle_ms_ = 0;
    bool       led_on_         = false;
};

// =============================================================================
// Wi-Fi + MQTT Transport with LWT & Non-blocking Reconnect
// =============================================================================
class Esp32MqttTransport : public INetworkTransport {
public:
    using CommandCallback = std::function<void(const std::string&)>;

    Esp32MqttTransport(const std::string& robot_id,
                       const char* wifi_ssid,
                       const char* wifi_pass,
                       const char* mqtt_host,
                       uint16_t mqtt_port,
                       const char* mqtt_user,
                       const char* mqtt_pass)
        : robot_id_(robot_id),
          ssid_(wifi_ssid),
          wifi_pass_(wifi_pass),
          mqtt_host_(mqtt_host),
          mqtt_port_(mqtt_port),
          mqtt_user_(mqtt_user),
          mqtt_pass_(mqtt_pass),
          mqtt_(wifi_client_) {}

    void begin(CommandCallback on_cmd) {
        on_cmd_ = std::move(on_cmd);
        WiFi.mode(WIFI_STA);
        WiFi.setAutoReconnect(true);
        WiFi.begin(ssid_, wifi_pass_);

        mqtt_.setServer(mqtt_host_, mqtt_port_);
        mqtt_.setBufferSize(2048);
        mqtt_.setCallback([this](char* topic, uint8_t* payload, unsigned int length) {
            if (on_cmd_ && std::string(topic) == topicCommands(robot_id_)) {
                on_cmd_(std::string(reinterpret_cast<const char*>(payload), length));
            }
        });
    }

    void poll(uint32_t now_ms) {
        if (WiFi.status() != WL_CONNECTED) {
            if (now_ms - last_wifi_attempt_ms_ >= 5000) {
                last_wifi_attempt_ms_ = now_ms;
                WiFi.reconnect();
            }
            return;
        }
        if (!mqtt_.connected()) {
            if (now_ms - last_mqtt_attempt_ms_ >= 3000) {
                last_mqtt_attempt_ms_ = now_ms;
                connectMqtt();
            }
        } else {
            mqtt_.loop();
        }
    }

    bool isConnected() const override {
        return WiFi.status() == WL_CONNECTED && const_cast<PubSubClient&>(mqtt_).connected();
    }

    bool publish(const std::string& topic, const std::string& payload, bool retain) override {
        if (!isConnected()) return false;
        return mqtt_.publish(topic.c_str(), payload.c_str(), retain);
    }

private:
    void connectMqtt() {
        StatusFrame lwt;
        lwt.robot_id         = robot_id_;
        lwt.timestamp_iso    = "1970-01-01T00:00:00Z";
        lwt.connected        = false;
        lwt.operating_mode   = "physical";
        lwt.firmware_version = FIRMWARE_VERSION;
        lwt.emergency_stop   = false;
        std::string lwt_json = serializeStatus(lwt);
        std::string st_topic = topicStatus(robot_id_);
        std::string client_id = "terrascout-fw-" + robot_id_;

        bool ok = false;
        if (mqtt_user_ && mqtt_user_[0] != '\0') {
            ok = mqtt_.connect(client_id.c_str(), mqtt_user_, mqtt_pass_,
                               st_topic.c_str(), 1, true, lwt_json.c_str());
        } else {
            ok = mqtt_.connect(client_id.c_str(),
                               st_topic.c_str(), 1, true, lwt_json.c_str());
        }
        if (ok) {
            mqtt_.subscribe(topicCommands(robot_id_).c_str(), 1);
        }
    }

    std::string     robot_id_;
    const char*     ssid_;
    const char*     wifi_pass_;
    const char*     mqtt_host_;
    uint16_t        mqtt_port_;
    const char*     mqtt_user_;
    const char*     mqtt_pass_;
    WiFiClient      wifi_client_;
    PubSubClient    mqtt_;
    CommandCallback on_cmd_;
    uint32_t        last_wifi_attempt_ms_ = 0;
    uint32_t        last_mqtt_attempt_ms_ = 0;
};

} // namespace terrascout

#endif // ARDUINO && ESP32
