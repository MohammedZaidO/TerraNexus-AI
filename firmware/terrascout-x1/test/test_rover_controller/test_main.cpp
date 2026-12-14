#include <unity.h>

#include <ArduinoJson.h>
#include <cmath>
#include <optional>
#include <string>
#include <vector>

#include "config.h"
#include "hal_interfaces.h"
#include "protocol.h"
#include "rover_controller.h"

using namespace terrascout;

namespace {

class MockClock : public IClock {
public:
    uint32_t ms = 1000;
    int64_t  epoch = 1797200000; // 2026-12-14 UTC
    uint32_t millisNow() const override { return ms; }
    int64_t  epochSecondsNow() const override { return epoch; }
    void advanceMs(uint32_t delta_ms) {
        ms += delta_ms;
        epoch += static_cast<int64_t>(delta_ms / 1000);
    }
};

class MockMotors : public IMotorDriver {
public:
    float l = 0.9f, r = 0.9f; // intentionally non-zero before begin() to verify safe boot
    bool stopped_called = false;
    void begin() override { stop(); }
    void setSpeeds(float left, float right) override { l = left; r = right; }
    void stop() override { l = 0.0f; r = 0.0f; stopped_called = true; }
    float leftSpeed() const override { return l; }
    float rightSpeed() const override { return r; }
};

class MockServos : public IServoDriver {
public:
    uint8_t angles[3] = {0, 0, 0};
    bool stowed = false;
    void begin() override { stowSafe(); }
    bool setAngle(ServoChannel ch, uint8_t deg) override {
        angles[static_cast<uint8_t>(ch)] = deg;
        return true;
    }
    uint8_t getAngle(ServoChannel ch) const override {
        return angles[static_cast<uint8_t>(ch)];
    }
    void stowSafe() override {
        angles[0] = 25; angles[1] = 35; angles[2] = 90;
        stowed = true;
    }
};

class MockSoilMoisture : public ISoilMoistureSensor {
public:
    bool healthy = true;
    float raw = 2400.0f;
    float pct = 40.0f;
    void begin() override {}
    SoilMoistureReading read() override {
        SoilMoistureReading r;
        if (!healthy) return r;
        r.raw_adc = raw;
        r.calibrated_percent = pct;
        r.valid = true;
        return r;
    }
};

class MockEnv : public IEnvSensor {
public:
    bool healthy = true;
    float temp = 31.5f;
    float hum = 42.0f;
    void begin() override {}
    EnvReading read() override {
        EnvReading r;
        if (!healthy) return r;
        r.air_temperature_c = temp;
        r.air_humidity_percent = hum;
        r.valid = true;
        return r;
    }
};

class MockObstacle : public IObstacleSensor {
public:
    bool healthy = true;
    float dist_cm = 120.0f;
    void begin() override {}
    std::optional<float> readDistanceCm() override {
        if (!healthy) return std::nullopt;
        return dist_cm;
    }
};

class MockPump : public IPumpDriver {
public:
    bool on = true; // intentionally ON before begin() to verify safe boot
    void begin() override { setOn(false); }
    void setOn(bool state) override { on = state; }
    bool isOn() const override { return on; }
};

class MockEstop : public IEstopInput {
public:
    bool triggered = false;
    void begin() override {}
    bool isTriggered() const override { return triggered; }
};

class MockTransport : public INetworkTransport {
public:
    bool connected = true;
    struct Msg { std::string topic; std::string payload; bool retain; };
    std::vector<Msg> published;
    bool isConnected() const override { return connected; }
    bool publish(const std::string& topic, const std::string& payload, bool retain) override {
        if (!connected) return false;
        published.push_back({topic, payload, retain});
        return true;
    }
};

struct TestRig {
    MockClock        clock;
    MockMotors       motors;
    MockServos       servos;
    MockSoilMoisture moisture;
    MockEnv          env;
    MockObstacle     obstacle;
    MockPump         pump;
    MockEstop        estop;
    MockTransport    transport;
    RoverController* ctrl = nullptr;

    TestRig() {
        RoverHardware hw;
        hw.clock         = &clock;
        hw.motors        = &motors;
        hw.servos        = &servos;
        hw.soil_moisture = &moisture;
        hw.env_sensor    = &env;
        hw.obstacle      = &obstacle;
        hw.pump          = &pump;
        hw.estop_input   = &estop;
        hw.transport     = &transport;
        ctrl = new RoverController("terrascout-x1", hw);
        ctrl->begin();
    }
    ~TestRig() { delete ctrl; }

    std::string makeCmd(const std::string& id,
                        const std::string& action,
                        const std::string& params_json = "{}",
                        int64_t ttl_s = 15,
                        const std::string& approval = "") {
        std::string issued  = formatIso8601Utc(clock.epoch);
        std::string expires = formatIso8601Utc(clock.epoch + ttl_s);
        std::string apr_json = approval.empty() ? "null" : ("\"" + approval + "\"");
        return "{\"command_id\":\"" + id +
               "\",\"robot_id\":\"terrascout-x1\",\"issued_at\":\"" + issued +
               "\",\"expires_at\":\"" + expires +
               "\",\"action\":\"" + action +
               "\",\"parameters\":" + params_json +
               ",\"approval_id\":" + apr_json + "}";
    }
};

} // namespace

// 1. Safe reboot / boot defaults
void test_safe_reboot_defaults() {
    TestRig rig;
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.leftSpeed());
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.rightSpeed());
    TEST_ASSERT_FALSE(rig.pump.isOn());
    TEST_ASSERT_TRUE(rig.servos.stowed);
    TEST_ASSERT_FALSE(rig.ctrl->isEmergencyStopLatched());
}

// 2. Movement commands, deadman timeout, obstacle stop, and labeled timed demo
void test_movement_commands_deadman_and_obstacle() {
    TestRig rig;
    auto ack = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-move-0001", "MOVE", "{\"linear\":0.8,\"angular\":0.0}"));
    TEST_ASSERT_EQUAL_STRING("COMPLETED", ack.status.c_str());
    TEST_ASSERT_TRUE(rig.motors.leftSpeed() > 0.1f);
    TEST_ASSERT_TRUE(rig.motors.rightSpeed() > 0.1f);

    // Hold-to-drive deadman timeout stops motors after MOVE_DEADMAN_TIMEOUT_MS
    rig.clock.advanceMs(MOVE_DEADMAN_TIMEOUT_MS + 100);
    rig.ctrl->tick();
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.leftSpeed());
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.rightSpeed());

    // Obstacle blocks forward MOVE
    rig.obstacle.dist_cm = 18.0f;
    auto blocked = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-move-0002", "MOVE", "{\"linear\":0.6,\"angular\":0.0}"));
    TEST_ASSERT_EQUAL_STRING("REJECTED", blocked.status.c_str());
    TEST_ASSERT_EQUAL_STRING("OBSTACLE_BLOCKED", blocked.error_code->c_str());
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.leftSpeed());
}

// 3. Invalid commands
void test_invalid_commands() {
    TestRig rig;
    auto bad_json = rig.ctrl->handleCommandJson("{not-json");
    TEST_ASSERT_EQUAL_STRING("REJECTED", bad_json.status.c_str());

    auto bad_action = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-inv-0001", "FLY_AWAY"));
    TEST_ASSERT_EQUAL_STRING("REJECTED", bad_action.status.c_str());

    // PUMP_ON without human approval_id must be rejected
    auto no_apr = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-inv-0002", "PUMP_ON", "{\"duration_seconds\":10}"));
    TEST_ASSERT_EQUAL_STRING("REJECTED", no_apr.status.c_str());
    TEST_ASSERT_EQUAL_STRING("APPROVAL_REQUIRED", no_apr.error_code->c_str());
    TEST_ASSERT_FALSE(rig.pump.isOn());
}

// 4. Expired commands (and EMERGENCY_STOP bypasses TTL)
void test_expired_commands() {
    TestRig rig;
    auto exp = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-exp-0001", "MOVE", "{\"linear\":0.5}", -30));
    TEST_ASSERT_EQUAL_STRING("EXPIRED", exp.status.c_str());
    TEST_ASSERT_EQUAL_STRING("COMMAND_EXPIRED", exp.error_code->c_str());
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.leftSpeed());

    auto estop = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-exp-0002", "EMERGENCY_STOP", "{}", -120));
    TEST_ASSERT_EQUAL_STRING("COMPLETED", estop.status.c_str());
    TEST_ASSERT_TRUE(rig.ctrl->isEmergencyStopLatched());
}

// 5. Duplicate commands
void test_duplicate_commands() {
    TestRig rig;
    std::string raw = rig.makeCmd("cmd-dup-0001", "SET_SPEED", "{\"speed_limit\":0.6}");
    auto first = rig.ctrl->handleCommandJson(raw);
    TEST_ASSERT_EQUAL_STRING("COMPLETED", first.status.c_str());

    auto second = rig.ctrl->handleCommandJson(raw);
    TEST_ASSERT_EQUAL_STRING("REJECTED", second.status.c_str());
    TEST_ASSERT_EQUAL_STRING("DUPLICATE_COMMAND", second.error_code->c_str());
}

// 6. Sampling state machine (all 9 states + manual STOP interruption)
void test_sampling_state_machine() {
    TestRig rig;
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::IDLE), static_cast<int>(rig.ctrl->samplingState()));

    auto ack = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-smp-0001", "SAMPLE_SOIL", "{\"zone_id\":\"zone-a\"}"));
    TEST_ASSERT_EQUAL_STRING("ACCEPTED", ack.status.c_str());
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::LOWERING), static_cast<int>(rig.ctrl->samplingState()));

    SamplingTiming t;
    rig.clock.advanceMs(t.lowering_ms);   rig.ctrl->tick();
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::COLLECTING), static_cast<int>(rig.ctrl->samplingState()));
    rig.clock.advanceMs(t.collecting_ms); rig.ctrl->tick();
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::LIFTING), static_cast<int>(rig.ctrl->samplingState()));
    rig.clock.advanceMs(t.lifting_ms);    rig.ctrl->tick();
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::DUMPING), static_cast<int>(rig.ctrl->samplingState()));
    rig.clock.advanceMs(t.dumping_ms);    rig.ctrl->tick();
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::SETTLING), static_cast<int>(rig.ctrl->samplingState()));
    rig.clock.advanceMs(t.settling_ms);   rig.ctrl->tick();
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::MEASURING), static_cast<int>(rig.ctrl->samplingState()));
    rig.clock.advanceMs(t.measuring_ms);  rig.ctrl->tick();
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::COMPLETED), static_cast<int>(rig.ctrl->samplingState()));

    // Start a second sample and manually interrupt via STOP -> ERROR
    rig.ctrl->handleCommandJson(rig.makeCmd("cmd-smp-0002", "SAMPLE_SOIL", "{}"));
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::LOWERING), static_cast<int>(rig.ctrl->samplingState()));
    rig.ctrl->handleCommandJson(rig.makeCmd("cmd-smp-0003", "STOP", "{}"));
    TEST_ASSERT_EQUAL(static_cast<int>(SamplingState::ERROR), static_cast<int>(rig.ctrl->samplingState()));
}

// 7. Sensor failures emit JSON null and DEGRADED / FAULT
void test_sensor_failures() {
    TestRig rig;
    rig.moisture.healthy = false;
    TelemetryFrame deg = rig.ctrl->buildTelemetryFrame();
    TEST_ASSERT_FALSE(deg.soil_moisture_raw.has_value());
    TEST_ASSERT_FALSE(deg.soil_moisture_percent.has_value());
    TEST_ASSERT_EQUAL_STRING("DEGRADED", deg.sensor_quality.c_str());

    std::string json = serializeTelemetry(deg);
    JsonDocument doc;
    TEST_ASSERT_TRUE(deserializeJson(doc, json) == DeserializationError::Ok);
    TEST_ASSERT_TRUE(doc["soil_moisture_raw"].isNull());
    TEST_ASSERT_TRUE(doc["soil_moisture_percent"].isNull());
    TEST_ASSERT_TRUE(doc["ph"].isNull());
    TEST_ASSERT_TRUE(doc["ec_ms_cm"].isNull());

    rig.env.healthy = false;
    rig.obstacle.healthy = false;
    TelemetryFrame fault = rig.ctrl->buildTelemetryFrame();
    TEST_ASSERT_EQUAL_STRING("FAULT", fault.sensor_quality.c_str());
}

// 8. Network disconnection stops motors and turns pump off
void test_network_disconnection() {
    TestRig rig;
    rig.ctrl->handleCommandJson(rig.makeCmd("cmd-net-0001", "MOVE", "{\"linear\":0.5}"));
    rig.ctrl->handleCommandJson(rig.makeCmd("cmd-net-0002", "PUMP_ON", "{\"duration_seconds\":30}", 15, "APR-001"));
    TEST_ASSERT_TRUE(rig.motors.leftSpeed() > 0.1f);
    TEST_ASSERT_TRUE(rig.pump.isOn());

    rig.transport.connected = false;
    rig.ctrl->tick();
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.leftSpeed());
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.rightSpeed());
    TEST_ASSERT_FALSE(rig.pump.isOn());
}

// 9. Emergency stop latch & explicit safe reset
void test_emergency_stop() {
    TestRig rig;
    rig.ctrl->handleCommandJson(rig.makeCmd("cmd-es-0001", "MOVE", "{\"linear\":0.6}"));
    rig.estop.triggered = true;
    rig.ctrl->tick();
    TEST_ASSERT_TRUE(rig.ctrl->isEmergencyStopLatched());
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.leftSpeed());

    // Reset refused while physical E-stop is still engaged
    auto ref = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-es-0002", "RESET_ESTOP"));
    TEST_ASSERT_EQUAL_STRING("REJECTED", ref.status.c_str());

    // Release physical switch and reset safely
    rig.estop.triggered = false;
    auto ok = rig.ctrl->handleCommandJson(rig.makeCmd("cmd-es-0003", "RESET_ESTOP"));
    TEST_ASSERT_EQUAL_STRING("COMPLETED", ok.status.c_str());
    TEST_ASSERT_FALSE(rig.ctrl->isEmergencyStopLatched());
}

// 10. Pump timeout auto-shutoff
void test_pump_timeout() {
    TestRig rig;
    auto ack = rig.ctrl->handleCommandJson(
        rig.makeCmd("cmd-pmp-0001", "PUMP_ON", "{\"duration_seconds\":5,\"volume_liters\":1.5}", 15, "APR-PUMP-1"));
    TEST_ASSERT_EQUAL_STRING("EXECUTING", ack.status.c_str());
    TEST_ASSERT_TRUE(rig.pump.isOn());

    rig.clock.advanceMs(5100);
    rig.ctrl->tick();
    TEST_ASSERT_FALSE(rig.pump.isOn());
    TEST_ASSERT_FALSE(rig.ctrl->isPumpActive());
}

// 11. Unsynced clock fail-safe: physical actuator commands refused, safety stops still allowed
void test_unsynced_clock_blocks_actuators() {
    TestRig rig;
    rig.clock.epoch = 0; // Simulate offline LAN with no NTP / RTC sync

    auto move_ack = rig.ctrl->handleCommandJson(
        rig.makeCmd("clk-move-1", "MOVE", "{\"direction\":\"forward\",\"speed\":0.4}"));
    TEST_ASSERT_EQUAL_STRING("REJECTED", move_ack.status.c_str());
    TEST_ASSERT_TRUE(move_ack.error_code.has_value());
    TEST_ASSERT_EQUAL_STRING("CLOCK_UNSYNCED", move_ack.error_code->c_str());
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.leftSpeed());
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, rig.motors.rightSpeed());

    auto pump_ack = rig.ctrl->handleCommandJson(
        rig.makeCmd("clk-pump-1", "PUMP_ON", "{\"duration_seconds\":5,\"max_volume_liters\":1.0}", 15, "apr-clk"));
    TEST_ASSERT_EQUAL_STRING("REJECTED", pump_ack.status.c_str());
    TEST_ASSERT_FALSE(rig.pump.isOn());

    // Read-only sensor refresh and safety E-stop must still work without clock sync
    auto read_ack = rig.ctrl->handleCommandJson(rig.makeCmd("clk-read-1", "READ_SENSORS"));
    TEST_ASSERT_EQUAL_STRING("COMPLETED", read_ack.status.c_str());

    auto estop_ack = rig.ctrl->handleCommandJson(rig.makeCmd("clk-estop-1", "EMERGENCY_STOP"));
    TEST_ASSERT_EQUAL_STRING("COMPLETED", estop_ack.status.c_str());
    TEST_ASSERT_TRUE(rig.ctrl->isEmergencyStopLatched());
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_safe_reboot_defaults);
    RUN_TEST(test_movement_commands_deadman_and_obstacle);
    RUN_TEST(test_invalid_commands);
    RUN_TEST(test_expired_commands);
    RUN_TEST(test_duplicate_commands);
    RUN_TEST(test_sampling_state_machine);
    RUN_TEST(test_sensor_failures);
    RUN_TEST(test_network_disconnection);
    RUN_TEST(test_emergency_stop);
    RUN_TEST(test_pump_timeout);
    RUN_TEST(test_unsynced_clock_blocks_actuators);
    return UNITY_END();
}
