#include "protocol.h"
#include "config.h"

#include <ArduinoJson.h>
#include <cstdio>
#include <cstring>
#include <ctime>

namespace terrascout {

namespace {

int64_t daysFromCivil(int y, unsigned m, unsigned d) {
    y -= m <= 2;
    const int era = (y >= 0 ? y : y - 399) / 400;
    const unsigned yoe = static_cast<unsigned>(y - era * 400);
    const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return static_cast<int64_t>(era) * 146097 + static_cast<int64_t>(doe) - 719468;
}

void civilFromDays(int64_t z, int& y, unsigned& m, unsigned& d) {
    z += 719468;
    const int64_t era = (z >= 0 ? z : z - 146096) / 146097;
    const unsigned doe = static_cast<unsigned>(z - era * 146097);
    const unsigned yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    y = static_cast<int>(yoe) + static_cast<int>(era) * 400;
    const unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    const unsigned mp = (5 * doy + 2) / 153;
    d = doy - (153 * mp + 2) / 5 + 1;
    m = mp + (mp < 10 ? 3 : -9);
    y += (m <= 2);
}

template <typename T>
void setNullable(JsonDocument& doc, const char* key, const std::optional<T>& val) {
    if (val.has_value()) {
        doc[key] = *val;
    } else {
        doc[key] = nullptr;
    }
}

} // namespace

std::string formatIso8601Utc(int64_t epoch_seconds) {
    if (epoch_seconds < 0) {
        epoch_seconds = 0;
    }
    int64_t days = epoch_seconds / 86400;
    int64_t rem  = epoch_seconds % 86400;
    unsigned hh = static_cast<unsigned>(rem / 3600);
    unsigned mm = static_cast<unsigned>((rem % 3600) / 60);
    unsigned ss = static_cast<unsigned>(rem % 60);

    int year = 1970;
    unsigned month = 1, day = 1;
    civilFromDays(days, year, month, day);

    char buf[32];
    std::snprintf(buf, sizeof(buf), "%04d-%02u-%02uT%02u:%02u:%02uZ", year, month, day, hh, mm, ss);
    return std::string(buf);
}

bool parseIso8601Utc(const std::string& iso, int64_t& out_epoch) {
    if (iso.size() < 19) {
        return false;
    }
    int year = 0;
    unsigned month = 0, day = 0, hh = 0, mm = 0, ss = 0;
    if (std::sscanf(iso.c_str(), "%4d-%2u-%2uT%2u:%2u:%2u", &year, &month, &day, &hh, &mm, &ss) != 6) {
        return false;
    }
    if (month < 1 || month > 12 || day < 1 || day > 31 || hh > 23 || mm > 59 || ss > 59) {
        return false;
    }
    int64_t days = daysFromCivil(year, month, day);
    out_epoch = days * 86400 + static_cast<int64_t>(hh) * 3600 + static_cast<int64_t>(mm) * 60 + static_cast<int64_t>(ss);
    return true;
}

std::string topicTelemetry(const std::string& robot_id) {
    return "terranexus/v1/robots/" + robot_id + "/telemetry";
}
std::string topicCommands(const std::string& robot_id) {
    return "terranexus/v1/robots/" + robot_id + "/commands";
}
std::string topicAcks(const std::string& robot_id) {
    return "terranexus/v1/robots/" + robot_id + "/acks";
}
std::string topicEvents(const std::string& robot_id) {
    return "terranexus/v1/robots/" + robot_id + "/events";
}
std::string topicStatus(const std::string& robot_id) {
    return "terranexus/v1/robots/" + robot_id + "/status";
}

bool isSupportedAction(const std::string& action) {
    return action == "MOVE" ||
           action == "STOP" ||
           action == "EMERGENCY_STOP" ||
           action == "RESET_ESTOP" ||
           action == "SET_SPEED" ||
           action == "SAMPLE_SOIL" ||
           action == "READ_SENSORS" ||
           action == "PUMP_ON" ||
           action == "PUMP_OFF" ||
           action == "SET_SERVO" ||
           action == "CAPTURE_IMAGE";
}

std::string serializeTelemetry(const TelemetryFrame& f) {
    JsonDocument doc;
    doc["schema_version"] = PROTOCOL_VERSION;
    doc["robot_id"]       = f.robot_id;
    doc["timestamp"]      = f.timestamp_iso;
    doc["sequence_id"]    = f.sequence_id;
    doc["data_source"]    = f.data_source;
    doc["operating_mode"] = f.operating_mode;

    setNullable(doc, "battery_voltage", f.battery_voltage);
    setNullable(doc, "battery_percent", f.battery_percent);
    setNullable(doc, "soil_moisture_raw", f.soil_moisture_raw);
    setNullable(doc, "soil_moisture_percent", f.soil_moisture_percent);
    setNullable(doc, "air_temperature_c", f.air_temperature_c);
    setNullable(doc, "air_humidity_percent", f.air_humidity_percent);
    setNullable(doc, "soil_temperature_c", f.soil_temperature_c);
    setNullable(doc, "ec_ms_cm", f.ec_ms_cm);
    setNullable(doc, "ph", f.ph);
    setNullable(doc, "obstacle_distance_cm", f.obstacle_distance_cm);
    setNullable(doc, "latitude", f.latitude);
    setNullable(doc, "longitude", f.longitude);
    setNullable(doc, "local_x_m", f.local_x_m);
    setNullable(doc, "local_y_m", f.local_y_m);
    setNullable(doc, "zone_id", f.zone_id);
    setNullable(doc, "sample_id", f.sample_id);

    doc["pump_state"]     = f.pump_state;
    doc["emergency_stop"] = f.emergency_stop;
    doc["sensor_quality"] = f.sensor_quality;

    std::string out;
    serializeJson(doc, out);
    return out;
}

std::string serializeAck(const AckFrame& f) {
    JsonDocument doc;
    doc["schema_version"] = PROTOCOL_VERSION;
    doc["command_id"]     = f.command_id;
    doc["robot_id"]       = f.robot_id;
    doc["status"]         = f.status;
    doc["timestamp"]      = f.timestamp_iso;
    doc["message"]        = f.message;
    setNullable(doc, "error_code", f.error_code);

    if (f.result_json.has_value()) {
        JsonDocument resDoc;
        if (deserializeJson(resDoc, *f.result_json) == DeserializationError::Ok) {
            doc["result"] = resDoc.as<JsonVariant>();
        } else {
            doc["result"] = nullptr;
        }
    } else {
        doc["result"] = nullptr;
    }

    std::string out;
    serializeJson(doc, out);
    return out;
}

std::string serializeEvent(const EventFrame& f) {
    JsonDocument doc;
    doc["schema_version"] = PROTOCOL_VERSION;
    doc["event_id"]       = f.event_id;
    doc["robot_id"]       = f.robot_id;
    doc["timestamp"]      = f.timestamp_iso;
    doc["severity"]       = f.severity;
    doc["event_type"]     = f.event_type;
    doc["message"]        = f.message;

    JsonDocument payloadDoc;
    if (deserializeJson(payloadDoc, f.payload_json) == DeserializationError::Ok) {
        doc["payload"] = payloadDoc.as<JsonVariant>();
    } else {
        doc["payload"].to<JsonObject>();
    }

    std::string out;
    serializeJson(doc, out);
    return out;
}

std::string serializeStatus(const StatusFrame& f) {
    JsonDocument doc;
    doc["schema_version"]   = PROTOCOL_VERSION;
    doc["robot_id"]         = f.robot_id;
    doc["timestamp"]        = f.timestamp_iso;
    doc["connected"]        = f.connected;
    doc["operating_mode"]   = f.operating_mode;
    doc["firmware_version"] = f.firmware_version;
    doc["emergency_stop"]   = f.emergency_stop;

    std::string out;
    serializeJson(doc, out);
    return out;
}

ParsedCommand parseCommandJson(const std::string& json_payload) {
    ParsedCommand cmd;
    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, json_payload);
    if (err) {
        cmd.parse_error = std::string("Invalid JSON: ") + err.c_str();
        return cmd;
    }

    if (!doc["command_id"].is<const char*>() ||
        !doc["robot_id"].is<const char*>() ||
        !doc["issued_at"].is<const char*>() ||
        !doc["expires_at"].is<const char*>() ||
        !doc["action"].is<const char*>() ||
        !doc["parameters"].is<JsonObject>()) {
        cmd.parse_error = "Missing required CommandMessage fields.";
        return cmd;
    }

    cmd.command_id     = doc["command_id"].as<const char*>();
    cmd.robot_id       = doc["robot_id"].as<const char*>();
    cmd.issued_at_iso  = doc["issued_at"].as<const char*>();
    cmd.expires_at_iso = doc["expires_at"].as<const char*>();
    cmd.action         = doc["action"].as<const char*>();

    if (cmd.command_id.size() < 8 || cmd.command_id.size() > 64) {
        cmd.parse_error = "command_id length out of bounds (8..64).";
        return cmd;
    }
    if (!isSupportedAction(cmd.action)) {
        cmd.parse_error = "Unsupported command action: " + cmd.action;
        return cmd;
    }
    if (!parseIso8601Utc(cmd.expires_at_iso, cmd.expires_at_epoch)) {
        cmd.parse_error = "Invalid expires_at ISO-8601 timestamp.";
        return cmd;
    }

    if (doc["approval_id"].is<const char*>()) {
        std::string apr = doc["approval_id"].as<const char*>();
        if (!apr.empty()) {
            cmd.approval_id = apr;
        }
    }

    JsonObject params = doc["parameters"].as<JsonObject>();
    cmd.linear           = params["linear"] | 0.0f;
    cmd.angular          = params["angular"] | 0.0f;
    cmd.speed_limit      = params["speed_limit"] | (params["max_speed"] | DEFAULT_SPEED_LIMIT);
    cmd.duration_seconds = params["duration_seconds"] | 0.0f;
    if (cmd.duration_seconds <= 0.0f && params["duration_ms"].is<float>()) {
        cmd.duration_seconds = params["duration_ms"].as<float>() / 1000.0f;
    }
    cmd.volume_liters    = params["max_volume_liters"] | (params["volume_liters"] | 0.0f);
    cmd.angle_deg        = params["angle_deg"] | 0.0f;
    if (params["channel"].is<const char*>()) {
        cmd.channel = params["channel"].as<const char*>();
    }
    if (params["zone_id"].is<const char*>()) {
        cmd.zone_id = params["zone_id"].as<const char*>();
    }
    cmd.timed_demo = params["timed_demo"] | false;

    cmd.valid = true;
    return cmd;
}

} // namespace terrascout
