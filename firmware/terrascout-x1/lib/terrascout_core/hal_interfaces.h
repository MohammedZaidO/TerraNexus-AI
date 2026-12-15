#pragma once

#include <stdint.h>
#include <optional>
#include <string>

namespace terrascout {

struct EnvReading {
    std::optional<float> air_temperature_c;
    std::optional<float> air_humidity_percent;
    bool valid = false;
};

struct SoilMoistureReading {
    std::optional<float> raw_adc;
    std::optional<float> calibrated_percent;
    bool valid = false;
};

struct GpsReading {
    std::optional<double> latitude;
    std::optional<double> longitude;
    bool has_fix = false;
};

struct BatteryReading {
    std::optional<float> voltage;
    std::optional<float> percent;
    bool valid = false;
};

enum class ServoChannel : uint8_t {
    ARM   = 0,
    SCOOP = 1,
    AUX   = 2,
};

enum class LedPattern : uint8_t {
    BOOTING   = 0,
    CONNECTED = 1,
    OFFLINE   = 2,
    SAMPLING  = 3,
    ESTOP     = 4,
    FAULT     = 5,
};

class IClock {
public:
    virtual ~IClock() = default;
    virtual uint32_t millisNow() const = 0;
    virtual int64_t  epochSecondsNow() const = 0;
};

class IMotorDriver {
public:
    virtual ~IMotorDriver() = default;
    virtual void begin() = 0;
    // Left and right normalized speeds in [-1.0, 1.0]. Always safe-stopped at boot.
    virtual void setSpeeds(float left, float right) = 0;
    virtual void stop() = 0;
    virtual float leftSpeed() const = 0;
    virtual float rightSpeed() const = 0;
};

class IServoDriver {
public:
    virtual ~IServoDriver() = default;
    virtual void begin() = 0;
    virtual bool setAngle(ServoChannel channel, uint8_t angle_deg) = 0;
    virtual uint8_t getAngle(ServoChannel channel) const = 0;
    virtual void stowSafe() = 0;
};

class ISoilMoistureSensor {
public:
    virtual ~ISoilMoistureSensor() = default;
    virtual void begin() = 0;
    virtual SoilMoistureReading read() = 0;
};

class IEnvSensor {
public:
    virtual ~IEnvSensor() = default;
    virtual void begin() = 0;
    virtual EnvReading read() = 0;
};

class IObstacleSensor {
public:
    virtual ~IObstacleSensor() = default;
    virtual void begin() = 0;
    virtual std::optional<float> readDistanceCm() = 0;
};

class IGpsSensor {
public:
    virtual ~IGpsSensor() = default;
    virtual void begin() = 0;
    virtual void poll() = 0;
    virtual GpsReading read() const = 0;
};

class IFlowSensor {
public:
    virtual ~IFlowSensor() = default;
    virtual void begin() = 0;
    virtual std::optional<float> readVolumeLiters() const = 0;
    virtual void resetVolume() = 0;
};

class IPumpDriver {
public:
    virtual ~IPumpDriver() = default;
    virtual void begin() = 0;
    virtual void setOn(bool on) = 0;
    virtual bool isOn() const = 0;
};

class IBatteryMonitor {
public:
    virtual ~IBatteryMonitor() = default;
    virtual void begin() = 0;
    virtual BatteryReading read() = 0;
};

class IEstopInput {
public:
    virtual ~IEstopInput() = default;
    virtual void begin() = 0;
    virtual bool isTriggered() const = 0;
};

class IStatusLed {
public:
    virtual ~IStatusLed() = default;
    virtual void begin() = 0;
    virtual void setPattern(LedPattern pattern) = 0;
    virtual void tick(uint32_t now_ms) = 0;
};

class INetworkTransport {
public:
    virtual ~INetworkTransport() = default;
    virtual bool isConnected() const = 0;
    virtual bool publish(const std::string& topic, const std::string& payload, bool retain) = 0;
};

struct RoverHardware {
    IClock*              clock          = nullptr;
    IMotorDriver*        motors         = nullptr;
    IServoDriver*        servos         = nullptr;
    ISoilMoistureSensor* soil_moisture  = nullptr;
    IEnvSensor*          env_sensor     = nullptr;
    IObstacleSensor*     obstacle       = nullptr;
    IGpsSensor*          gps            = nullptr; // optional
    IFlowSensor*         flow           = nullptr; // optional
    IPumpDriver*         pump           = nullptr;
    IBatteryMonitor*     battery        = nullptr; // optional
    IEstopInput*         estop_input    = nullptr; // optional
    IStatusLed*          status_led     = nullptr; // optional
    INetworkTransport*   transport      = nullptr;
};

} // namespace terrascout
