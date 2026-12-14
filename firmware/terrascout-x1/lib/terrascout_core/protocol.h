#pragma once

#include <stdint.h>
#include <optional>
#include <string>

namespace terrascout {

struct TelemetryFrame {
    std::string robot_id;
    std::string timestamp_iso;
    uint32_t    sequence_id = 0;
    std::string data_source = "physical_sensor";
    std::string operating_mode = "physical";

    std::optional<float>  battery_voltage;
    std::optional<float>  battery_percent;
    std::optional<float>  soil_moisture_raw;
    std::optional<float>  soil_moisture_percent;
    std::optional<float>  air_temperature_c;
    std::optional<float>  air_humidity_percent;
    std::optional<float>  soil_temperature_c;
    std::optional<float>  ec_ms_cm;
    std::optional<float>  ph;
    std::optional<float>  obstacle_distance_cm;
    std::optional<double> latitude;
    std::optional<double> longitude;
    std::optional<float>  local_x_m;
    std::optional<float>  local_y_m;
    std::optional<std::string> zone_id;
    std::optional<std::string> sample_id;

    std::string pump_state = "OFF";      // OFF, ON, FAULT, UNKNOWN
    bool        emergency_stop = false;
    std::string sensor_quality = "GOOD"; // GOOD, DEGRADED, STALE, FAULT, UNAVAILABLE
};

struct ParsedCommand {
    bool        valid = false;
    std::string parse_error;

    std::string command_id;
    std::string robot_id;
    std::string issued_at_iso;
    std::string expires_at_iso;
    int64_t     expires_at_epoch = 0;
    std::string action;
    std::optional<std::string> approval_id;

    // Action-specific parameters
    float       linear = 0.0f;
    float       angular = 0.0f;
    float       speed_limit = 0.5f;
    float       duration_seconds = 0.0f;
    float       volume_liters = 0.0f;
    std::string channel;
    float       angle_deg = 0.0f;
    std::string zone_id;
    bool        timed_demo = false;
};

struct AckFrame {
    std::string command_id;
    std::string robot_id;
    std::string status; // RECEIVED, VALIDATING, ACCEPTED, EXECUTING, COMPLETED, REJECTED, EXPIRED, FAILED, CANCELLED
    std::string timestamp_iso;
    std::string message;
    std::optional<std::string> error_code;
    std::optional<std::string> result_json; // optional raw JSON object string
};

struct EventFrame {
    std::string event_id;
    std::string robot_id;
    std::string timestamp_iso;
    std::string severity; // INFO, WARNING, CRITICAL
    std::string event_type;
    std::string message;
    std::string payload_json = "{}";
};

struct StatusFrame {
    std::string robot_id;
    std::string timestamp_iso;
    bool        connected = false;
    std::string operating_mode = "physical";
    std::string firmware_version;
    bool        emergency_stop = false;
};

// Format Unix epoch seconds as UTC ISO-8601 ("YYYY-MM-DDTHH:MM:SSZ")
std::string formatIso8601Utc(int64_t epoch_seconds);

// Parse UTC ISO-8601 ("YYYY-MM-DDTHH:MM:SSZ" or with fractional/offset) to Unix epoch seconds
bool parseIso8601Utc(const std::string& iso, int64_t& out_epoch);

// Topic helpers matching contracts/robot-protocol-v1.json
std::string topicTelemetry(const std::string& robot_id);
std::string topicCommands(const std::string& robot_id);
std::string topicAcks(const std::string& robot_id);
std::string topicEvents(const std::string& robot_id);
std::string topicStatus(const std::string& robot_id);

// Strict Protocol v1.0 JSON serialization (unavailable values are ALWAYS JSON null)
std::string serializeTelemetry(const TelemetryFrame& frame);
std::string serializeAck(const AckFrame& frame);
std::string serializeEvent(const EventFrame& frame);
std::string serializeStatus(const StatusFrame& frame);

// Strict Protocol v1.0 command parser
ParsedCommand parseCommandJson(const std::string& json_payload);

bool isSupportedAction(const std::string& action);

} // namespace terrascout
