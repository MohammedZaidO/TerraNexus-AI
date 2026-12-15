#include "sampling_fsm.h"

namespace terrascout {

const char* samplingStateName(SamplingState state) {
    switch (state) {
        case SamplingState::IDLE:       return "IDLE";
        case SamplingState::LOWERING:   return "LOWERING";
        case SamplingState::COLLECTING: return "COLLECTING";
        case SamplingState::LIFTING:    return "LIFTING";
        case SamplingState::DUMPING:    return "DUMPING";
        case SamplingState::SETTLING:   return "SETTLING";
        case SamplingState::MEASURING:  return "MEASURING";
        case SamplingState::COMPLETED:  return "COMPLETED";
        case SamplingState::ERROR:      return "ERROR";
    }
    return "ERROR";
}

SamplingStateMachine::SamplingStateMachine(const ServoLimits& limits, const SamplingTiming& timing)
    : limits_(limits), timing_(timing) {}

bool SamplingStateMachine::start(uint32_t now_ms, const std::string& sample_id, IServoDriver* servos) {
    if (isActive()) {
        return false;
    }
    if (!servos) {
        state_ = SamplingState::ERROR;
        last_error_ = "Servo driver unavailable for soil sampling.";
        return false;
    }
    sample_id_ = sample_id;
    last_error_.clear();
    measured_reading_ = SoilMoistureReading{};
    enterState(SamplingState::LOWERING, now_ms, servos);
    return true;
}

void SamplingStateMachine::cancel(IServoDriver* servos, const std::string& reason) {
    if (servos) {
        servos->stowSafe();
    }
    last_error_ = reason;
    state_ = SamplingState::ERROR;
}

void SamplingStateMachine::emergencyAbort(IServoDriver* servos) {
    if (servos) {
        servos->stowSafe();
    }
    last_error_ = "Aborted by emergency stop.";
    state_ = SamplingState::ERROR;
}

void SamplingStateMachine::resetToIdle() {
    state_ = SamplingState::IDLE;
    last_error_.clear();
}

void SamplingStateMachine::enterState(SamplingState next, uint32_t now_ms, IServoDriver* servos) {
    state_ = next;
    state_entered_ms_ = now_ms;
    if (!servos) {
        return;
    }
    switch (next) {
        case SamplingState::LOWERING:
            servos->setAngle(ServoChannel::SCOOP, limits_.scoop_open_deg);
            servos->setAngle(ServoChannel::ARM, limits_.arm_lower_deg);
            break;
        case SamplingState::COLLECTING:
            servos->setAngle(ServoChannel::SCOOP, limits_.scoop_dig_deg);
            break;
        case SamplingState::LIFTING:
            servos->setAngle(ServoChannel::ARM, limits_.arm_dump_deg);
            break;
        case SamplingState::DUMPING:
            servos->setAngle(ServoChannel::SCOOP, limits_.scoop_dump_deg);
            break;
        case SamplingState::SETTLING:
            servos->setAngle(ServoChannel::ARM, limits_.arm_stow_deg);
            servos->setAngle(ServoChannel::SCOOP, limits_.scoop_open_deg);
            break;
        case SamplingState::MEASURING:
            // Probe settles in sample chamber; reading taken on completion
            break;
        case SamplingState::COMPLETED:
            servos->stowSafe();
            break;
        case SamplingState::IDLE:
        case SamplingState::ERROR:
            servos->stowSafe();
            break;
    }
}

bool SamplingStateMachine::tick(uint32_t now_ms, IServoDriver* servos, ISoilMoistureSensor* moisture_sensor) {
    if (!isActive()) {
        return false;
    }
    uint32_t elapsed = now_ms - state_entered_ms_;
    switch (state_) {
        case SamplingState::LOWERING:
            if (elapsed >= timing_.lowering_ms) {
                enterState(SamplingState::COLLECTING, now_ms, servos);
                return true;
            }
            break;
        case SamplingState::COLLECTING:
            if (elapsed >= timing_.collecting_ms) {
                enterState(SamplingState::LIFTING, now_ms, servos);
                return true;
            }
            break;
        case SamplingState::LIFTING:
            if (elapsed >= timing_.lifting_ms) {
                enterState(SamplingState::DUMPING, now_ms, servos);
                return true;
            }
            break;
        case SamplingState::DUMPING:
            if (elapsed >= timing_.dumping_ms) {
                enterState(SamplingState::SETTLING, now_ms, servos);
                return true;
            }
            break;
        case SamplingState::SETTLING:
            if (elapsed >= timing_.settling_ms) {
                enterState(SamplingState::MEASURING, now_ms, servos);
                return true;
            }
            break;
        case SamplingState::MEASURING:
            if (elapsed >= timing_.measuring_ms) {
                if (moisture_sensor) {
                    measured_reading_ = moisture_sensor->read();
                } else {
                    measured_reading_ = SoilMoistureReading{};
                }
                if (!measured_reading_.valid) {
                    last_error_ = "Soil moisture sensor invalid or unavailable during MEASURING.";
                    enterState(SamplingState::ERROR, now_ms, servos);
                } else {
                    enterState(SamplingState::COMPLETED, now_ms, servos);
                }
                return true;
            }
            break;
        default:
            break;
    }
    return false;
}

} // namespace terrascout
