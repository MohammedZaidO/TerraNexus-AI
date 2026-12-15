#include "rover_controller.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace terrascout {

namespace {

float clampf(float v, float lo, float hi) {
    return std::max(lo, std::min(hi, v));
}

bool validTemp(float c) { return !std::isnan(c) && c >= -20.0f && c <= 80.0f; }
bool validHumidity(float h) { return !std::isnan(h) && h >= 0.0f && h <= 100.0f; }
bool validMoisturePct(float m) { return !std::isnan(m) && m >= 0.0f && m <= 100.0f; }
bool validDistanceCm(float d) { return !std::isnan(d) && d >= 0.0f && d <= 1000.0f; }

} // namespace

RoverController::RoverController(const std::string& robot_id,
                                 const RoverHardware& hw,
                                 const ServoLimits& servo_limits,
                                 const SamplingTiming& sampling_timing)
    : robot_id_(robot_id),
      hw_(hw),
      servo_limits_(servo_limits),
      sampling_fsm_(servo_limits, sampling_timing) {}

void RoverController::begin() {
    // Safe default outputs at boot — motors stopped, pump off, servos stowed
    if (hw_.motors) {
        hw_.motors->begin();
        hw_.motors->stop();
    }
    if (hw_.pump) {
        hw_.pump->begin();
        hw_.pump->setOn(false);
    }
    if (hw_.servos) {
        hw_.servos->begin();
        hw_.servos->stowSafe();
    }
    if (hw_.soil_moisture) hw_.soil_moisture->begin();
    if (hw_.env_sensor)    hw_.env_sensor->begin();
    if (hw_.obstacle)      hw_.obstacle->begin();
    if (hw_.gps)           hw_.gps->begin();
    if (hw_.flow)          hw_.flow->begin();
    if (hw_.battery)       hw_.battery->begin();
    if (hw_.estop_input)   hw_.estop_input->begin();
    if (hw_.status_led) {
        hw_.status_led->begin();
        hw_.status_led->setPattern(LedPattern::BOOTING);
    }

    estop_latched_     = false;
    motors_moving_     = false;
    pump_active_       = false;
    timed_demo_active_ = false;
    speed_limit_       = DEFAULT_SPEED_LIMIT;
    sampling_fsm_.resetToIdle();

    // Immediately latch E-stop if physical switch is active at boot
    if (hw_.estop_input && hw_.estop_input->isTriggered()) {
        estop_latched_ = true;
        if (hw_.status_led) hw_.status_led->setPattern(LedPattern::ESTOP);
    }
}

void RoverController::setManualZone(const std::string& zone_id) {
    if (zone_id.empty()) {
        manual_zone_id_.reset();
    } else {
        manual_zone_id_ = zone_id;
    }
}

bool RoverController::isDuplicateCommand(const std::string& command_id) const {
    for (const auto& existing : dedup_ids_) {
        if (!existing.empty() && existing == command_id) {
            return true;
        }
    }
    return false;
}

void RoverController::rememberCommand(const std::string& command_id) {
    dedup_ids_[dedup_head_] = command_id;
    dedup_head_ = static_cast<uint8_t>((dedup_head_ + 1) % DEDUP_HISTORY_SIZE);
}

void RoverController::stopMotorsImmediately() {
    if (hw_.motors) {
        hw_.motors->stop();
    }
    motors_moving_     = false;
    timed_demo_active_ = false;
}

void RoverController::turnPumpOffImmediately() {
    if (hw_.pump) {
        hw_.pump->setOn(false);
    }
    pump_active_          = false;
    pump_max_duration_ms_ = 0;
}

void RoverController::triggerEmergencyStop(const std::string& reason) {
    estop_latched_ = true;
    stopMotorsImmediately();
    turnPumpOffImmediately();
    if (sampling_fsm_.isActive()) {
        sampling_fsm_.emergencyAbort(hw_.servos);
    }
    if (hw_.status_led) {
        hw_.status_led->setPattern(LedPattern::ESTOP);
    }
    publishEvent("CRITICAL", "EMERGENCY_STOP", reason);
    publishStatusNow();
}

void RoverController::publishAck(const AckFrame& ack) {
    if (hw_.transport && hw_.transport->isConnected()) {
        // Safety rule: NEVER retain acks
        hw_.transport->publish(topicAcks(robot_id_), serializeAck(ack), false);
    }
}

void RoverController::publishEvent(const std::string& severity,
                                   const std::string& event_type,
                                   const std::string& message,
                                   const std::string& payload_json) {
    if (!hw_.transport || !hw_.transport->isConnected() || !hw_.clock) {
        return;
    }
    ++event_counter_;
    char id_buf[32];
    std::snprintf(id_buf, sizeof(id_buf), "fw-evt-%06u", static_cast<unsigned>(event_counter_));

    EventFrame ev;
    ev.event_id      = id_buf;
    ev.robot_id      = robot_id_;
    ev.timestamp_iso = formatIso8601Utc(hw_.clock->epochSecondsNow());
    ev.severity      = severity;
    ev.event_type    = event_type;
    ev.message       = message;
    ev.payload_json  = payload_json;
    hw_.transport->publish(topicEvents(robot_id_), serializeEvent(ev), false);
}

bool RoverController::publishStatusNow() {
    if (!hw_.transport || !hw_.transport->isConnected() || !hw_.clock) {
        return false;
    }
    StatusFrame st;
    st.robot_id         = robot_id_;
    st.timestamp_iso    = formatIso8601Utc(hw_.clock->epochSecondsNow());
    st.connected        = true;
    st.operating_mode   = "physical";
    st.firmware_version = FIRMWARE_VERSION;
    st.emergency_stop   = estop_latched_;
    return hw_.transport->publish(topicStatus(robot_id_), serializeStatus(st), true);
}

TelemetryFrame RoverController::buildTelemetryFrame() {
    ++sequence_id_;
    TelemetryFrame f;
    f.robot_id       = robot_id_;
    f.timestamp_iso  = hw_.clock ? formatIso8601Utc(hw_.clock->epochSecondsNow()) : "1970-01-01T00:00:00Z";
    f.sequence_id    = sequence_id_;
    f.data_source    = "physical_sensor";
    f.operating_mode = "physical";
    f.zone_id        = manual_zone_id_;
    f.sample_id      = last_sample_id_;
    f.pump_state     = (hw_.pump && hw_.pump->isOn()) ? "ON" : "OFF";
    f.emergency_stop = estop_latched_;

    int expected_core_sensors = 0;
    int valid_core_sensors = 0;

    if (hw_.battery) {
        auto b = hw_.battery->read();
        if (b.valid) {
            f.battery_voltage = b.voltage;
            f.battery_percent = b.percent;
        }
    }

    if (hw_.soil_moisture) {
        ++expected_core_sensors;
        auto m = hw_.soil_moisture->read();
        if (m.valid && m.calibrated_percent.has_value() && validMoisturePct(*m.calibrated_percent)) {
            f.soil_moisture_raw     = m.raw_adc;
            f.soil_moisture_percent = m.calibrated_percent;
            ++valid_core_sensors;
        }
    }

    if (hw_.env_sensor) {
        ++expected_core_sensors;
        auto e = hw_.env_sensor->read();
        bool temp_ok = e.air_temperature_c.has_value() && validTemp(*e.air_temperature_c);
        bool hum_ok  = e.air_humidity_percent.has_value() && validHumidity(*e.air_humidity_percent);
        if (e.valid && temp_ok && hum_ok) {
            f.air_temperature_c    = e.air_temperature_c;
            f.air_humidity_percent = e.air_humidity_percent;
            ++valid_core_sensors;
        }
    }

    if (hw_.obstacle) {
        ++expected_core_sensors;
        auto d = hw_.obstacle->readDistanceCm();
        if (d.has_value() && validDistanceCm(*d)) {
            f.obstacle_distance_cm = d;
            ++valid_core_sensors;
        }
    }

    if (hw_.gps) {
        auto g = hw_.gps->read();
        if (g.has_fix) {
            f.latitude  = g.latitude;
            f.longitude = g.longitude;
        }
    }

    // Sensor quality honesty: never claim GOOD when core sensors are faulted or missing
    if (expected_core_sensors == 0) {
        f.sensor_quality = "UNAVAILABLE";
    } else if (valid_core_sensors == 0) {
        f.sensor_quality = "FAULT";
    } else if (valid_core_sensors < expected_core_sensors) {
        f.sensor_quality = "DEGRADED";
    } else {
        f.sensor_quality = "GOOD";
    }

    return f;
}

bool RoverController::publishTelemetryNow() {
    if (!hw_.transport || !hw_.transport->isConnected()) {
        return false;
    }
    TelemetryFrame f = buildTelemetryFrame();
    return hw_.transport->publish(topicTelemetry(robot_id_), serializeTelemetry(f), false);
}

void RoverController::tick() {
    if (!hw_.clock) {
        return;
    }
    uint32_t now_ms = hw_.clock->millisNow();

    if (hw_.gps) {
        hw_.gps->poll();
    }

    // 1. Hardware E-stop switch check
    if (hw_.estop_input && hw_.estop_input->isTriggered() && !estop_latched_) {
        triggerEmergencyStop("Physical emergency stop switch triggered.");
    }

    // 2. Communication loss safety: immediately stop motors AND turn pump off
    bool connected = hw_.transport && hw_.transport->isConnected();
    if (!connected) {
        if (motors_moving_ || pump_active_ || was_connected_) {
            stopMotorsImmediately();
            turnPumpOffImmediately();
        }
        was_connected_ = false;
    } else if (!was_connected_) {
        was_connected_ = true;
        publishStatusNow();
        last_status_ms_ = now_ms;
    }

    // 3. Hold-to-drive deadman timeout (and timed demo expiry)
    if (motors_moving_) {
        if (timed_demo_active_) {
            if (now_ms >= timed_demo_end_ms_) {
                stopMotorsImmediately();
                publishEvent("INFO", "TIMED_DEMO_COMPLETED", "Open-loop timed demonstration movement finished.");
            }
        } else if ((now_ms - last_move_cmd_ms_) >= MOVE_DEADMAN_TIMEOUT_MS) {
            stopMotorsImmediately();
            publishEvent("WARNING", "DEADMAN_STOP", "Motors stopped: hold-to-drive command timeout elapsed.");
        }
    }

    // 4. Obstacle safety check while moving forward
    if (motors_moving_ && hw_.motors && hw_.obstacle) {
        float avg_speed = 0.5f * (hw_.motors->leftSpeed() + hw_.motors->rightSpeed());
        if (avg_speed > 0.01f) {
            auto dist = hw_.obstacle->readDistanceCm();
            if (dist.has_value() && *dist < OBSTACLE_STOP_DISTANCE_CM) {
                stopMotorsImmediately();
                publishEvent("WARNING", "OBSTACLE_STOP", "Forward motion halted: obstacle detected within safety stop distance.");
            }
        }
    }

    // 5. Pump runtime safety cutoff
    if (pump_active_) {
        uint32_t elapsed = now_ms - pump_started_ms_;
        uint32_t hard_cap_ms = MAX_PUMP_RUNTIME_SECONDS * 1000u;
        uint32_t effective_limit = (pump_max_duration_ms_ > 0 && pump_max_duration_ms_ < hard_cap_ms)
                                       ? pump_max_duration_ms_
                                       : hard_cap_ms;
        if (elapsed >= effective_limit) {
            turnPumpOffImmediately();
            publishEvent("INFO", "PUMP_AUTO_STOP", "Pump turned off automatically at bounded runtime limit.");
        }
    }

    // 6. Non-blocking soil sampling FSM
    if (sampling_fsm_.isActive()) {
        if (sampling_fsm_.tick(now_ms, hw_.servos, hw_.soil_moisture)) {
            if (sampling_fsm_.state() == SamplingState::COMPLETED) {
                last_sample_id_ = sampling_fsm_.sampleId();
                publishEvent("INFO", "SAMPLING_COMPLETED", "Soil sampling cycle completed.");
                publishTelemetryNow();
            } else if (sampling_fsm_.state() == SamplingState::ERROR) {
                publishEvent("WARNING", "SAMPLING_ERROR", sampling_fsm_.lastError());
            }
        }
    }

    // 7. Periodic telemetry & status heartbeats
    if (connected) {
        if ((now_ms - last_telemetry_ms_) >= TELEMETRY_INTERVAL_MS) {
            publishTelemetryNow();
            last_telemetry_ms_ = now_ms;
        }
        if ((now_ms - last_status_ms_) >= STATUS_HEARTBEAT_INTERVAL_MS) {
            publishStatusNow();
            last_status_ms_ = now_ms;
        }
    }

    // 8. Status LED pattern
    if (hw_.status_led) {
        if (estop_latched_) {
            hw_.status_led->setPattern(LedPattern::ESTOP);
        } else if (!connected) {
            hw_.status_led->setPattern(LedPattern::OFFLINE);
        } else if (sampling_fsm_.isActive()) {
            hw_.status_led->setPattern(LedPattern::SAMPLING);
        } else {
            hw_.status_led->setPattern(LedPattern::CONNECTED);
        }
        hw_.status_led->tick(now_ms);
    }
}

AckFrame RoverController::handleCommandJson(const std::string& json_payload) {
    uint32_t now_ms    = hw_.clock ? hw_.clock->millisNow() : 0;
    int64_t  now_epoch = hw_.clock ? hw_.clock->epochSecondsNow() : 0;
    std::string now_iso = formatIso8601Utc(now_epoch);

    ParsedCommand cmd = parseCommandJson(json_payload);
    if (!cmd.valid) {
        AckFrame ack;
        ack.command_id    = cmd.command_id.empty() ? "invalid" : cmd.command_id;
        ack.robot_id      = robot_id_;
        ack.status        = "REJECTED";
        ack.timestamp_iso = now_iso;
        ack.message       = cmd.parse_error;
        ack.error_code    = "INVALID_PARAMETERS";
        publishAck(ack);
        return ack;
    }

    if (cmd.robot_id != robot_id_) {
        AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                     "Command robot_id does not match this rover.", "ROBOT_ID_MISMATCH", std::nullopt};
        publishAck(ack);
        return ack;
    }

    // Deduplication check
    if (isDuplicateCommand(cmd.command_id)) {
        AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                     "Duplicate command_id ignored.", "DUPLICATE_COMMAND", std::nullopt};
        publishAck(ack);
        return ack;
    }

    // Expiration & clock-sync fail-safe check
    // EMERGENCY_STOP, STOP, PUMP_OFF always bypass TTL and clock-sync for safety.
    bool is_safety_stop = (cmd.action == "EMERGENCY_STOP" || cmd.action == "STOP" || cmd.action == "PUMP_OFF");
    bool is_read_only   = (cmd.action == "READ_SENSORS" || cmd.action == "CAPTURE_IMAGE");
    if (!is_safety_stop && !is_read_only && now_epoch <= 0) {
        rememberCommand(cmd.command_id);
        AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                     "Clock synchronization unavailable; physical actuator command refused for safety.",
                     "CLOCK_UNSYNCED", std::nullopt};
        publishAck(ack);
        return ack;
    }
    if (!is_safety_stop && now_epoch > 0 && now_epoch > cmd.expires_at_epoch) {
        rememberCommand(cmd.command_id);
        AckFrame ack{cmd.command_id, robot_id_, "EXPIRED", now_iso,
                     "Command expired before execution.", "COMMAND_EXPIRED", std::nullopt};
        publishAck(ack);
        return ack;
    }

    rememberCommand(cmd.command_id);

    // EMERGENCY_STOP
    if (cmd.action == "EMERGENCY_STOP") {
        triggerEmergencyStop("Remote EMERGENCY_STOP command received.");
        AckFrame ack{cmd.command_id, robot_id_, "COMPLETED", now_iso,
                     "Emergency stop latched. All actuators halted.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // STOP (also interrupts active sampling safely)
    if (cmd.action == "STOP") {
        stopMotorsImmediately();
        if (sampling_fsm_.isActive()) {
            sampling_fsm_.cancel(hw_.servos, "Interrupted by STOP command.");
        }
        AckFrame ack{cmd.command_id, robot_id_, "COMPLETED", now_iso,
                     "Motors stopped and active sampling halted.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // PUMP_OFF
    if (cmd.action == "PUMP_OFF") {
        turnPumpOffImmediately();
        AckFrame ack{cmd.command_id, robot_id_, "COMPLETED", now_iso,
                     "Pump turned OFF.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // RESET_ESTOP (explicit safe reset; refused if hardware E-stop switch is still triggered)
    if (cmd.action == "RESET_ESTOP") {
        if (hw_.estop_input && hw_.estop_input->isTriggered()) {
            AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                         "Cannot reset: physical E-stop switch is still engaged.", "ESTOP_ACTIVE", std::nullopt};
            publishAck(ack);
            return ack;
        }
        estop_latched_ = false;
        sampling_fsm_.resetToIdle();
        publishStatusNow();
        AckFrame ack{cmd.command_id, robot_id_, "COMPLETED", now_iso,
                     "Emergency stop latch cleared safely.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // Block all remaining actuated commands while E-stop is latched
    if (estop_latched_ && cmd.action != "READ_SENSORS") {
        AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                     "Command blocked by active emergency stop latch.", "ESTOP_ACTIVE", std::nullopt};
        publishAck(ack);
        return ack;
    }

    // SET_SPEED
    if (cmd.action == "SET_SPEED") {
        speed_limit_ = clampf(cmd.speed_limit, 0.10f, MAX_SPEED_LIMIT);
        AckFrame ack{cmd.command_id, robot_id_, "COMPLETED", now_iso,
                     "Speed limit updated.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // MOVE (differential drive with obstacle guard & deadman timer, or labeled open-loop timed demo)
    if (cmd.action == "MOVE") {
        if (sampling_fsm_.isActive()) {
            AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                         "Cannot move while soil sampling mechanism is deployed.", "SAMPLING_ACTIVE", std::nullopt};
            publishAck(ack);
            return ack;
        }
        if (cmd.linear > 0.01f && hw_.obstacle) {
            auto dist = hw_.obstacle->readDistanceCm();
            if (dist.has_value() && *dist < OBSTACLE_STOP_DISTANCE_CM) {
                stopMotorsImmediately();
                AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                             "Forward MOVE blocked by obstacle within safety distance.", "OBSTACLE_BLOCKED", std::nullopt};
                publishAck(ack);
                return ack;
            }
        }
        float lin = clampf(cmd.linear, -1.0f, 1.0f) * speed_limit_;
        float ang = clampf(cmd.angular, -1.0f, 1.0f) * speed_limit_;
        float left  = clampf(lin - ang, -MAX_SPEED_LIMIT, MAX_SPEED_LIMIT);
        float right = clampf(lin + ang, -MAX_SPEED_LIMIT, MAX_SPEED_LIMIT);

        if (hw_.motors) {
            hw_.motors->setSpeeds(left, right);
        }
        motors_moving_    = (std::fabs(left) > 0.001f || std::fabs(right) > 0.001f);
        last_move_cmd_ms_ = now_ms;

        if (cmd.timed_demo && cmd.duration_seconds > 0.0f) {
            // Bounded open-loop timed demonstration (max 10s), explicitly labeled
            float bounded_s = clampf(cmd.duration_seconds, 0.2f, 10.0f);
            timed_demo_active_ = true;
            timed_demo_end_ms_ = now_ms + static_cast<uint32_t>(bounded_s * 1000.0f);
        } else {
            timed_demo_active_ = false;
        }

        AckFrame ack{cmd.command_id, robot_id_, "COMPLETED", now_iso,
                     cmd.timed_demo ? "Open-loop timed demo movement started (not precision autonomy)."
                                    : "Differential-drive MOVE applied.",
                     std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // SAMPLE_SOIL
    if (cmd.action == "SAMPLE_SOIL") {
        stopMotorsImmediately();
        if (!cmd.zone_id.empty()) {
            setManualZone(cmd.zone_id);
        }
        ++sample_counter_;
        char sid[32];
        std::snprintf(sid, sizeof(sid), "smp-fw-%05u", static_cast<unsigned>(sample_counter_));
        if (!sampling_fsm_.start(now_ms, sid, hw_.servos)) {
            AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                         "Unable to start soil sampling (already active or servos unavailable).",
                         "SAMPLING_UNAVAILABLE", std::nullopt};
            publishAck(ack);
            return ack;
        }
        AckFrame ack{cmd.command_id, robot_id_, "ACCEPTED", now_iso,
                     std::string("Soil sampling started: ") + sid, std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // READ_SENSORS (also supports optional manual zone_id update when GPS is unavailable)
    if (cmd.action == "READ_SENSORS") {
        if (!cmd.zone_id.empty()) {
            setManualZone(cmd.zone_id);
        }
        publishTelemetryNow();
        AckFrame ack{cmd.command_id, robot_id_, "COMPLETED", now_iso,
                     "Sensor telemetry read and published.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // PUMP_ON (requires explicit human approval_id + bounded runtime)
    if (cmd.action == "PUMP_ON") {
        if (!cmd.approval_id.has_value() || cmd.approval_id->empty()) {
            AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                         "PUMP_ON requires an explicit human approval_id.", "APPROVAL_REQUIRED", std::nullopt};
            publishAck(ack);
            return ack;
        }
        if (cmd.duration_seconds <= 0.0f || cmd.duration_seconds > static_cast<float>(MAX_PUMP_RUNTIME_SECONDS)) {
            AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                         "PUMP_ON duration_seconds must be within (0, MAX_PUMP_RUNTIME_SECONDS].",
                         "INVALID_PARAMETERS", std::nullopt};
            publishAck(ack);
            return ack;
        }
        if (cmd.volume_liters > MAX_PUMP_VOLUME_LITERS) {
            AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                         "PUMP_ON volume_liters exceeds hard safety limit.", "SAFETY_LIMIT_EXCEEDED", std::nullopt};
            publishAck(ack);
            return ack;
        }
        if (hw_.flow) {
            hw_.flow->resetVolume();
        }
        if (hw_.pump) {
            hw_.pump->setOn(true);
        }
        pump_active_          = true;
        pump_started_ms_      = now_ms;
        pump_max_duration_ms_ = static_cast<uint32_t>(cmd.duration_seconds * 1000.0f);

        AckFrame ack{cmd.command_id, robot_id_, "EXECUTING", now_iso,
                     "Bounded plain-water pump started with human approval.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // SET_SERVO (clamped to safe mechanical limits)
    if (cmd.action == "SET_SERVO") {
        if (!hw_.servos) {
            AckFrame ack{cmd.command_id, robot_id_, "FAILED", now_iso,
                         "Servo driver unavailable.", "HARDWARE_UNAVAILABLE", std::nullopt};
            publishAck(ack);
            return ack;
        }
        ServoChannel ch = ServoChannel::AUX;
        uint8_t min_a = servo_limits_.aux_min_deg;
        uint8_t max_a = servo_limits_.aux_max_deg;
        if (cmd.channel == "arm") {
            ch = ServoChannel::ARM;
            min_a = servo_limits_.arm_min_deg;
            max_a = servo_limits_.arm_max_deg;
        } else if (cmd.channel == "scoop") {
            ch = ServoChannel::SCOOP;
            min_a = servo_limits_.scoop_min_deg;
            max_a = servo_limits_.scoop_max_deg;
        }
        uint8_t safe_angle = static_cast<uint8_t>(clampf(cmd.angle_deg, static_cast<float>(min_a), static_cast<float>(max_a)));
        hw_.servos->setAngle(ch, safe_angle);
        AckFrame ack{cmd.command_id, robot_id_, "COMPLETED", now_iso,
                     "Servo positioned within safe limits.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    // CAPTURE_IMAGE (handled by ESP32-CAM gateway; primary controller acknowledges trigger)
    if (cmd.action == "CAPTURE_IMAGE") {
        publishEvent("INFO", "CAPTURE_IMAGE_REQUESTED", "Camera snapshot requested; served by ESP32-CAM /capture endpoint.");
        AckFrame ack{cmd.command_id, robot_id_, "ACCEPTED", now_iso,
                     "Snapshot trigger logged; fetch JPEG from ESP32-CAM /capture.", std::nullopt, std::nullopt};
        publishAck(ack);
        return ack;
    }

    AckFrame ack{cmd.command_id, robot_id_, "REJECTED", now_iso,
                 "Unhandled action.", "INVALID_PARAMETERS", std::nullopt};
    publishAck(ack);
    return ack;
}

} // namespace terrascout
