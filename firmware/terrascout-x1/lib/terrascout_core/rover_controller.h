#pragma once

#include <stdint.h>
#include <array>
#include <optional>
#include <string>

#include "config.h"
#include "hal_interfaces.h"
#include "protocol.h"
#include "sampling_fsm.h"

namespace terrascout {

class RoverController {
public:
    RoverController(const std::string& robot_id,
                    const RoverHardware& hw,
                    const ServoLimits& servo_limits = ServoLimits{},
                    const SamplingTiming& sampling_timing = SamplingTiming{});

    // Safe boot initialization: motors stopped, pump off, servos stowed
    void begin();

    // Non-blocking periodic loop
    void tick();

    // Handle incoming MQTT command payload (Protocol v1.0 JSON)
    AckFrame handleCommandJson(const std::string& json_payload);

    // Build and publish a TelemetryFrame immediately
    TelemetryFrame buildTelemetryFrame();
    bool publishTelemetryNow();
    bool publishStatusNow();

    // Manual farm zone assignment when GPS is unavailable
    void setManualZone(const std::string& zone_id);
    std::optional<std::string> currentZone() const { return manual_zone_id_; }

    // State getters for diagnostics and tests
    bool isEmergencyStopLatched() const { return estop_latched_; }
    float speedLimit() const { return speed_limit_; }
    uint32_t sequenceId() const { return sequence_id_; }
    SamplingState samplingState() const { return sampling_fsm_.state(); }
    bool isPumpActive() const { return pump_active_; }
    bool isTimedDemoActive() const { return timed_demo_active_; }

private:
    bool isDuplicateCommand(const std::string& command_id) const;
    void rememberCommand(const std::string& command_id);

    void triggerEmergencyStop(const std::string& reason);
    void stopMotorsImmediately();
    void turnPumpOffImmediately();

    void publishAck(const AckFrame& ack);
    void publishEvent(const std::string& severity,
                      const std::string& event_type,
                      const std::string& message,
                      const std::string& payload_json = "{}");

    std::string          robot_id_;
    RoverHardware        hw_;
    ServoLimits          servo_limits_;
    SamplingStateMachine sampling_fsm_;

    bool                 estop_latched_       = false;
    float                speed_limit_         = DEFAULT_SPEED_LIMIT;
    uint32_t             sequence_id_         = 0;
    uint32_t             event_counter_       = 0;
    uint32_t             sample_counter_      = 0;

    // Hold-to-drive deadman & comm-loss timers
    bool                 motors_moving_       = false;
    uint32_t             last_move_cmd_ms_    = 0;
    bool                 was_connected_       = false;
    uint32_t             last_telemetry_ms_   = 0;
    uint32_t             last_status_ms_      = 0;

    // Pump runtime guard
    bool                 pump_active_         = false;
    uint32_t             pump_started_ms_     = 0;
    uint32_t             pump_max_duration_ms_= 0;

    // Optional open-loop timed demonstration movement (never claimed as accurate autonomy)
    bool                 timed_demo_active_   = false;
    uint32_t             timed_demo_end_ms_   = 0;

    std::optional<std::string> manual_zone_id_;
    std::optional<std::string> last_sample_id_;

    // Deduplication ring buffer
    std::array<std::string, DEDUP_HISTORY_SIZE> dedup_ids_{};
    uint8_t              dedup_head_          = 0;
};

} // namespace terrascout
