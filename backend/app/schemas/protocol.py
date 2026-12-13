from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


DataSource = Literal["physical_sensor", "simulated", "manual_entry"]
OperatingMode = Literal["simulation", "physical"]
PumpState = Literal["OFF", "ON", "FAULT", "UNKNOWN"]
SensorQuality = Literal["GOOD", "DEGRADED", "STALE", "FAULT", "UNAVAILABLE"]
CommandAction = Literal[
    "MOVE",
    "STOP",
    "EMERGENCY_STOP",
    "RESET_ESTOP",
    "SET_SPEED",
    "SAMPLE_SOIL",
    "READ_SENSORS",
    "PUMP_ON",
    "PUMP_OFF",
    "SET_SERVO",
    "CAPTURE_IMAGE",
]
AckStatus = Literal[
    "RECEIVED",
    "VALIDATING",
    "ACCEPTED",
    "EXECUTING",
    "COMPLETED",
    "REJECTED",
    "EXPIRED",
    "FAILED",
    "CANCELLED",
]


class TelemetryMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    robot_id: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime
    sequence_id: int = Field(..., ge=0)
    data_source: DataSource
    operating_mode: OperatingMode
    battery_voltage: float | None = Field(default=None, ge=0, le=60)
    battery_percent: float | None = Field(default=None, ge=0, le=100)
    soil_moisture_raw: float | None = Field(default=None, ge=0, le=4095)
    soil_moisture_percent: float | None = Field(default=None, ge=0, le=100)
    air_temperature_c: float | None = Field(default=None, ge=-20, le=80)
    air_humidity_percent: float | None = Field(default=None, ge=0, le=100)
    soil_temperature_c: float | None = Field(default=None, ge=-20, le=80)
    ec_ms_cm: float | None = Field(default=None, ge=0, le=30)
    ph: float | None = Field(default=None, ge=0, le=14)
    obstacle_distance_cm: float | None = Field(default=None, ge=0, le=1000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    local_x_m: float | None = None
    local_y_m: float | None = None
    zone_id: str | None = None
    sample_id: str | None = None
    pump_state: PumpState = "OFF"
    emergency_stop: bool = False
    sensor_quality: SensorQuality = "GOOD"


class CommandMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command_id: str = Field(..., min_length=8, max_length=64)
    robot_id: str = Field(..., min_length=1, max_length=64)
    issued_at: datetime
    expires_at: datetime
    action: CommandAction
    parameters: dict[str, Any] = Field(default_factory=dict)
    approval_id: str | None = None


class AckMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    command_id: str
    robot_id: str
    status: AckStatus
    timestamp: datetime
    message: str
    error_code: str | None = None
    result: dict[str, Any] | None = None


class StatusMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    robot_id: str
    timestamp: datetime
    connected: bool
    operating_mode: OperatingMode
    firmware_version: str
    emergency_stop: bool
