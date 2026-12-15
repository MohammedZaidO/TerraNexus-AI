#pragma once

#include <stdint.h>
#include <string>

#include "config.h"
#include "hal_interfaces.h"

namespace terrascout {

enum class SamplingState : uint8_t {
    IDLE       = 0,
    LOWERING   = 1,
    COLLECTING = 2,
    LIFTING    = 3,
    DUMPING    = 4,
    SETTLING   = 5,
    MEASURING  = 6,
    COMPLETED  = 7,
    ERROR      = 8,
};

const char* samplingStateName(SamplingState state);

class SamplingStateMachine {
public:
    SamplingStateMachine(const ServoLimits& limits = ServoLimits{},
                         const SamplingTiming& timing = SamplingTiming{});

    bool start(uint32_t now_ms, const std::string& sample_id, IServoDriver* servos);
    void cancel(IServoDriver* servos, const std::string& reason);
    void emergencyAbort(IServoDriver* servos);
    void resetToIdle();

    // Non-blocking periodic tick; returns true when state transitions
    bool tick(uint32_t now_ms, IServoDriver* servos, ISoilMoistureSensor* moisture_sensor);

    SamplingState state() const { return state_; }
    bool isActive() const {
        return state_ != SamplingState::IDLE &&
               state_ != SamplingState::COMPLETED &&
               state_ != SamplingState::ERROR;
    }
    const std::string& sampleId() const { return sample_id_; }
    const std::string& lastError() const { return last_error_; }
    const SoilMoistureReading& measuredReading() const { return measured_reading_; }

private:
    void enterState(SamplingState next, uint32_t now_ms, IServoDriver* servos);

    ServoLimits          limits_;
    SamplingTiming       timing_;
    SamplingState        state_ = SamplingState::IDLE;
    uint32_t             state_entered_ms_ = 0;
    std::string          sample_id_;
    std::string          last_error_;
    SoilMoistureReading  measured_reading_{};
};

} // namespace terrascout
