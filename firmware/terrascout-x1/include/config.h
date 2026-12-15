#pragma once

#include <stdint.h>

// =============================================================================
// TerraScout X1 — Firmware Configuration & Safety Bounds
// =============================================================================
// Matches contracts/robot-protocol-v1.json and backend/app/core/config.py.

namespace terrascout {

static constexpr const char* PROTOCOL_VERSION = "1.0";
static constexpr const char* FIRMWARE_VERSION = "1.0.0-lab";
static constexpr const char* DEFAULT_ROBOT_ID = "terrascout-x1";

// Safety limits (deterministic, enforced locally in firmware)
static constexpr float    MAX_SPEED_LIMIT              = 0.85f;
static constexpr float    DEFAULT_SPEED_LIMIT          = 0.50f;
static constexpr uint32_t MOVE_DEADMAN_TIMEOUT_MS      = 2000;
static constexpr uint32_t COMM_LOSS_TIMEOUT_MS         = 5000;
static constexpr float    OBSTACLE_STOP_DISTANCE_CM    = 35.0f;
static constexpr uint32_t MAX_PUMP_RUNTIME_SECONDS     = 300;
static constexpr float    MAX_PUMP_VOLUME_LITERS       = 150.0f;
static constexpr uint32_t DEFAULT_COMMAND_TTL_SECONDS  = 15;
static constexpr uint32_t TELEMETRY_INTERVAL_MS        = 2000;
static constexpr uint32_t STATUS_HEARTBEAT_INTERVAL_MS = 10000;
static constexpr uint32_t WATCHDOG_TIMEOUT_SECONDS     = 10;

// Command deduplication ring buffer capacity
static constexpr uint8_t  DEDUP_HISTORY_SIZE           = 48;

// Servo mechanical limits (adjustable per lab calibration — never exceed physical stops)
struct ServoLimits {
    uint8_t arm_min_deg   = 15;
    uint8_t arm_max_deg   = 145;
    uint8_t arm_stow_deg  = 25;
    uint8_t arm_lower_deg = 130;
    uint8_t arm_dump_deg  = 40;

    uint8_t scoop_min_deg   = 10;
    uint8_t scoop_max_deg   = 150;
    uint8_t scoop_open_deg  = 35;
    uint8_t scoop_dig_deg   = 125;
    uint8_t scoop_dump_deg  = 20;

    uint8_t aux_min_deg     = 15;
    uint8_t aux_max_deg     = 165;
    uint8_t aux_home_deg    = 90;
};

// Capacitive soil moisture two-point calibration defaults (recalibrate in lab!)
struct MoistureCalibration {
    float dry_raw = 3200.0f;
    float wet_raw = 1200.0f;
};

// Sampling FSM stage durations (non-blocking)
struct SamplingTiming {
    uint32_t lowering_ms   = 1500;
    uint32_t collecting_ms = 2000;
    uint32_t lifting_ms    = 1500;
    uint32_t dumping_ms    = 1500;
    uint32_t settling_ms   = 2000;
    uint32_t measuring_ms  = 2500;
};

} // namespace terrascout
