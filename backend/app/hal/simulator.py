from datetime import datetime, timezone
import math
import uuid
from typing import Any
import cv2
import numpy as np

from app.core.config import settings
from app.hal.base import RobotAdapter
from app.schemas.protocol import AckMessage, CommandMessage, StatusMessage, TelemetryMessage


ZONE_BOUNDS = {
    "zone-a": {"x_min": 2, "x_max": 22, "y_min": 2, "y_max": 22, "moisture": 24.5, "ec": 3.4, "soil_temp": 31.2, "stress": "chlorosis"},
    "zone-b": {"x_min": 26, "x_max": 46, "y_min": 2, "y_max": 22, "moisture": 38.0, "ec": 2.1, "soil_temp": 28.4, "stress": "leaf_spot"},
    "zone-c": {"x_min": 2, "x_max": 22, "y_min": 26, "y_max": 42, "moisture": 62.0, "ec": 1.8, "soil_temp": 26.5, "stress": "healthy"},
    "zone-d": {"x_min": 26, "x_max": 46, "y_min": 26, "y_max": 42, "moisture": 49.0, "ec": 2.4, "soil_temp": 27.6, "stress": "healthy"},
}

ORIGIN_LAT = 23.13335
ORIGIN_LON = 53.77105


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SimulatedRobotAdapter(RobotAdapter):
    """Deterministic TerraScout X1 simulator using the exact v1.0 protocol contract."""

    def __init__(self, robot_id: str = "terrascout-x1") -> None:
        self.robot_id = robot_id
        self.operating_mode = "simulation"
        self.firmware_version = "sim-terrascout-x1-1.0.0"

        # State
        self.connected: bool = True
        self.emergency_stop: bool = False
        self.pump_state: str = "OFF"
        self.speed: float = 0.5
        self.heading_deg: float = 0.0
        self.local_x_m: float = 12.0
        self.local_y_m: float = 12.0
        self.battery_voltage: float = 12.4
        self.battery_percent: float = 87.0
        self.sequence_id: int = 0
        self.servo_angle_deg: float = 90.0
        self.last_sample_id: str | None = None

        # Calibration parameters (synced with DB)
        self.dry_raw: float = 3200.0
        self.wet_raw: float = 1200.0

        # Mutable zone soil state
        self.zone_state: dict[str, dict[str, Any]] = {
            zid: dict(vals) for zid, vals in ZONE_BOUNDS.items()
        }

        # Route trail for digital twin
        self.route_history: list[dict[str, Any]] = [
            {"x": self.local_x_m, "y": self.local_y_m, "ts": _utcnow().isoformat()}
        ]

        # Injectable faults for testing & demo
        self.fault_obstacle: bool = False
        self.fault_sensor_failure: bool = False
        self.fault_network_disconnected: bool = False
        self.optional_ph_installed: bool = False

    def set_calibration(self, dry_raw: float, wet_raw: float) -> None:
        self.dry_raw = dry_raw
        self.wet_raw = wet_raw

    def _detect_zone(self, x: float, y: float) -> str | None:
        for zid, b in self.zone_state.items():
            if b["x_min"] <= x <= b["x_max"] and b["y_min"] <= y <= b["y_max"]:
                return zid
        return None

    def _local_to_geo(self, x: float, y: float) -> tuple[float, float]:
        lat = round(ORIGIN_LAT - (y * 0.000009), 6)
        lon = round(ORIGIN_LON + (x * 0.0000098), 6)
        return lat, lon

    def _moisture_to_raw(self, moisture_pct: float) -> float:
        clamped = max(0.0, min(100.0, moisture_pct))
        raw = self.dry_raw - (clamped / 100.0) * (self.dry_raw - self.wet_raw)
        return round(max(0.0, min(4095.0, raw)), 1)

    def _raw_to_moisture(self, raw: float) -> float:
        denom = self.dry_raw - self.wet_raw
        if abs(denom) < 1e-6:
            return 0.0
        pct = ((self.dry_raw - raw) / denom) * 100.0
        return round(max(0.0, min(100.0, pct)), 1)

    def navigate_to_zone(self, zone_id: str) -> bool:
        if zone_id not in self.zone_state or self.emergency_stop or self.fault_network_disconnected:
            return False
        b = self.zone_state[zone_id]
        self.local_x_m = round((b["x_min"] + b["x_max"]) / 2.0, 2)
        self.local_y_m = round((b["y_min"] + b["y_max"]) / 2.0, 2)
        self.route_history.append(
            {"x": self.local_x_m, "y": self.local_y_m, "ts": _utcnow().isoformat()}
        )
        self.route_history = self.route_history[-60:]
        return True

    def set_faults(
        self,
        obstacle: bool | None = None,
        sensor_failure: bool | None = None,
        network_disconnected: bool | None = None,
        optional_ph_installed: bool | None = None,
    ) -> dict[str, bool]:
        if obstacle is not None:
            self.fault_obstacle = obstacle
        if sensor_failure is not None:
            self.fault_sensor_failure = sensor_failure
        if network_disconnected is not None:
            self.fault_network_disconnected = network_disconnected
            self.connected = not network_disconnected
        if optional_ph_installed is not None:
            self.optional_ph_installed = optional_ph_installed
        return {
            "obstacle": self.fault_obstacle,
            "sensor_failure": self.fault_sensor_failure,
            "network_disconnected": self.fault_network_disconnected,
            "optional_ph_installed": self.optional_ph_installed,
        }

    def get_status(self) -> StatusMessage:
        return StatusMessage(
            schema_version="1.0",
            robot_id=self.robot_id,
            timestamp=_utcnow(),
            connected=not self.fault_network_disconnected,
            operating_mode="simulation",
            firmware_version=self.firmware_version,
            emergency_stop=self.emergency_stop,
        )

    def read_telemetry(self, sample_id: str | None = None) -> TelemetryMessage | None:
        if self.fault_network_disconnected:
            return None

        self.sequence_id += 1
        zone_id = self._detect_zone(self.local_x_m, self.local_y_m)
        lat, lon = self._local_to_geo(self.local_x_m, self.local_y_m)
        obstacle_cm = 18.0 if self.fault_obstacle else 145.0

        if self.fault_sensor_failure:
            return TelemetryMessage(
                schema_version="1.0",
                robot_id=self.robot_id,
                timestamp=_utcnow(),
                sequence_id=self.sequence_id,
                data_source="simulated",
                operating_mode="simulation",
                battery_voltage=round(self.battery_voltage, 2),
                battery_percent=round(self.battery_percent, 1),
                soil_moisture_raw=None,
                soil_moisture_percent=None,
                air_temperature_c=34.2,
                air_humidity_percent=38.0,
                soil_temperature_c=None,
                ec_ms_cm=None,
                ph=None,
                obstacle_distance_cm=obstacle_cm,
                latitude=lat,
                longitude=lon,
                local_x_m=round(self.local_x_m, 2),
                local_y_m=round(self.local_y_m, 2),
                zone_id=zone_id,
                sample_id=sample_id,
                pump_state="FAULT" if self.pump_state == "ON" else self.pump_state,
                emergency_stop=self.emergency_stop,
                sensor_quality="FAULT",
            )

        z = self.zone_state.get(zone_id or "zone-a", self.zone_state["zone-a"])
        # Deterministic micro-variation by position
        spatial_delta = math.sin(self.local_x_m * 0.35 + self.local_y_m * 0.25) * 0.8
        moisture_pct = round(max(5.0, min(95.0, z["moisture"] + spatial_delta)), 1)
        moisture_raw = self._moisture_to_raw(moisture_pct)
        calibrated_pct = self._raw_to_moisture(moisture_raw)

        # pH probe is null unless optional probe is explicitly enabled (never invent chemical facts)
        ph_val = 7.4 if self.optional_ph_installed else None

        return TelemetryMessage(
            schema_version="1.0",
            robot_id=self.robot_id,
            timestamp=_utcnow(),
            sequence_id=self.sequence_id,
            data_source="simulated",
            operating_mode="simulation",
            battery_voltage=round(self.battery_voltage, 2),
            battery_percent=round(self.battery_percent, 1),
            soil_moisture_raw=moisture_raw,
            soil_moisture_percent=calibrated_pct,
            air_temperature_c=34.5,
            air_humidity_percent=37.0,
            soil_temperature_c=round(z["soil_temp"], 1),
            ec_ms_cm=z["ec"],
            ph=ph_val,
            obstacle_distance_cm=obstacle_cm,
            latitude=lat,
            longitude=lon,
            local_x_m=round(self.local_x_m, 2),
            local_y_m=round(self.local_y_m, 2),
            zone_id=zone_id,
            sample_id=sample_id,
            pump_state=self.pump_state,
            emergency_stop=self.emergency_stop,
            sensor_quality="GOOD",
        )

    def execute_command(self, cmd: CommandMessage) -> AckMessage:
        now = _utcnow()
        action = cmd.action
        params = cmd.parameters or {}

        if self.fault_network_disconnected and action != "EMERGENCY_STOP":
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="FAILED",
                timestamp=now,
                message="Simulated robot network link is disconnected.",
                error_code="ROBOT_OFFLINE",
                result=None,
            )

        if action == "EMERGENCY_STOP":
            self.emergency_stop = True
            self.pump_state = "OFF"
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message="Emergency stop latched. Motors and pump halted immediately.",
                error_code=None,
                result={"emergency_stop": True, "pump_state": "OFF"},
            )

        if action == "STOP":
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message="Motors stopped.",
                error_code=None,
                result={"local_x_m": self.local_x_m, "local_y_m": self.local_y_m},
            )

        if action == "PUMP_OFF":
            self.pump_state = "OFF"
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message="Irrigation pump turned OFF.",
                error_code=None,
                result={"pump_state": "OFF"},
            )

        if action == "RESET_ESTOP":
            if not params.get("operator_confirmed", False):
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message="Operator confirmation required to reset emergency stop.",
                    error_code="APPROVAL_REQUIRED",
                    result=None,
                )
            self.emergency_stop = False
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message="Emergency stop reset by operator.",
                error_code=None,
                result={"emergency_stop": False},
            )

        if self.emergency_stop:
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="REJECTED",
                timestamp=now,
                message=f"Action {action} blocked while emergency stop is active.",
                error_code="ESTOP_ACTIVE",
                result=None,
            )

        if action == "SET_SPEED":
            requested = float(params.get("speed", 0.5))
            if requested < 0.1 or requested > settings.max_speed_limit:
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message=f"Speed {requested} outside safety bounds [0.1, {settings.max_speed_limit}].",
                    error_code="SAFETY_LIMIT_EXCEEDED",
                    result=None,
                )
            self.speed = round(requested, 2)
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message=f"Drive speed set to {int(self.speed * 100)}%.",
                error_code=None,
                result={"speed": self.speed},
            )

        if action == "MOVE":
            direction = str(params.get("direction", "forward")).lower()
            speed = float(params.get("speed", self.speed))
            if speed > settings.max_speed_limit:
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message=f"Speed {speed} exceeds safety ceiling {settings.max_speed_limit}.",
                    error_code="SAFETY_LIMIT_EXCEEDED",
                    result=None,
                )
            if direction == "forward" and self.fault_obstacle:
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message="Obstacle detected at 18 cm (< 35 cm safety threshold). Forward motion blocked.",
                    error_code="OBSTACLE_DETECTED",
                    result={"obstacle_distance_cm": 18.0},
                )

            step = round(1.8 * speed, 2)
            if direction == "forward":
                self.local_y_m = max(1.0, min(44.0, self.local_y_m - step))
                self.heading_deg = 0.0
            elif direction == "reverse":
                self.local_y_m = max(1.0, min(44.0, self.local_y_m + step))
                self.heading_deg = 180.0
            elif direction == "left":
                self.local_x_m = max(1.0, min(47.0, self.local_x_m - step))
                self.heading_deg = 270.0
            elif direction == "right":
                self.local_x_m = max(1.0, min(47.0, self.local_x_m + step))
                self.heading_deg = 90.0
            else:
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message=f"Unsupported direction: {direction}",
                    error_code="INVALID_PARAMETERS",
                    result=None,
                )

            self.battery_percent = max(5.0, round(self.battery_percent - 0.15, 2))
            self.battery_voltage = round(10.8 + (self.battery_percent / 100.0) * 1.8, 2)
            self.route_history.append(
                {"x": round(self.local_x_m, 2), "y": round(self.local_y_m, 2), "ts": now.isoformat()}
            )
            self.route_history = self.route_history[-60:]
            zone_id = self._detect_zone(self.local_x_m, self.local_y_m)
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message=f"Moved {direction} by {step}m.",
                error_code=None,
                result={
                    "local_x_m": round(self.local_x_m, 2),
                    "local_y_m": round(self.local_y_m, 2),
                    "zone_id": zone_id,
                    "heading_deg": self.heading_deg,
                },
            )

        if action == "SAMPLE_SOIL":
            target_zone = params.get("zone_id")
            if target_zone and target_zone in self.zone_state:
                self.navigate_to_zone(target_zone)
            if self.fault_sensor_failure:
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="FAILED",
                    timestamp=now,
                    message="Soil probe fault detected: moisture and temperature readings unavailable (null).",
                    error_code="SENSOR_FAULT",
                    result=None,
                )
            sample_id = f"SMP-{now.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
            self.last_sample_id = sample_id
            tel = self.read_telemetry(sample_id=sample_id)
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message=f"Soil sample {sample_id} collected in {tel.zone_id or 'transit'}.",
                error_code=None,
                result={
                    "sample_id": sample_id,
                    "telemetry": tel.model_dump(mode="json") if tel else None,
                },
            )

        if action == "READ_SENSORS":
            tel = self.read_telemetry()
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message="Telemetry frame read.",
                error_code=None,
                result={"telemetry": tel.model_dump(mode="json") if tel else None},
            )

        if action == "PUMP_ON":
            duration_s = int(params.get("duration_seconds", 30))
            max_vol = float(params.get("max_volume_liters", 20.0))
            zone_id = params.get("zone_id") or self._detect_zone(self.local_x_m, self.local_y_m) or "zone-a"
            if duration_s <= 0 or duration_s > settings.max_pump_runtime_seconds:
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message=f"Pump duration {duration_s}s exceeds safety limit {settings.max_pump_runtime_seconds}s.",
                    error_code="SAFETY_LIMIT_EXCEEDED",
                    result=None,
                )
            if max_vol <= 0 or max_vol > settings.max_pump_volume_liters:
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message=f"Pump volume {max_vol}L exceeds safety limit {settings.max_pump_volume_liters}L.",
                    error_code="SAFETY_LIMIT_EXCEEDED",
                    result=None,
                )

            # Simulate bounded delivery and return pump to safe OFF state after cycle
            self.pump_state = "ON"
            delivered_liters = round(min(max_vol, (duration_s / 60.0) * 18.0), 2)
            if zone_id in self.zone_state:
                # Raise zone moisture deterministically based on delivered liters
                moisture_gain = min(22.0, round(delivered_liters * 0.45, 1))
                self.zone_state[zone_id]["moisture"] = round(
                    min(78.0, self.zone_state[zone_id]["moisture"] + moisture_gain), 1
                )
            self.pump_state = "OFF"
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message=f"Bounded irrigation completed for {zone_id}: delivered {delivered_liters} L in {duration_s}s.",
                error_code=None,
                result={
                    "zone_id": zone_id,
                    "delivered_liters": delivered_liters,
                    "duration_seconds": duration_s,
                    "new_zone_moisture_percent": self.zone_state.get(zone_id, {}).get("moisture"),
                    "pump_state": "OFF",
                },
            )

        if action == "SET_SERVO":
            angle = float(params.get("angle_deg", 90.0))
            if angle < 0.0 or angle > 180.0:
                return AckMessage(
                    command_id=cmd.command_id,
                    robot_id=self.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message="Servo angle must be between 0 and 180 degrees.",
                    error_code="SAFETY_LIMIT_EXCEEDED",
                    result=None,
                )
            self.servo_angle_deg = angle
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message=f"Probe servo set to {angle} deg.",
                error_code=None,
                result={"angle_deg": angle},
            )

        if action == "CAPTURE_IMAGE":
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="COMPLETED",
                timestamp=now,
                message="Camera snapshot captured from TerraScout X1 simulated optic.",
                error_code=None,
                result={"zone_id": self._detect_zone(self.local_x_m, self.local_y_m)},
            )

        return AckMessage(
            command_id=cmd.command_id,
            robot_id=self.robot_id,
            status="REJECTED",
            timestamp=now,
            message=f"Unknown action: {action}",
            error_code="UNKNOWN_ACTION",
            result=None,
        )

    def get_diagnostics(self) -> dict[str, Any]:
        return {
            "robot_id": self.robot_id,
            "operating_mode": self.operating_mode,
            "data_source": "simulated",
            "localization_source": "simulated_odometry",
            "connected": not self.fault_network_disconnected,
            "firmware_version": self.firmware_version,
            "emergency_stop": self.emergency_stop,
            "speed": self.speed,
            "max_speed_limit": settings.max_speed_limit,
            "heading_deg": self.heading_deg,
            "servo_angle_deg": self.servo_angle_deg,
            "route_history": self.route_history,
            "faults": {
                "obstacle": self.fault_obstacle,
                "sensor_failure": self.fault_sensor_failure,
                "network_disconnected": self.fault_network_disconnected,
                "optional_ph_installed": self.optional_ph_installed,
            },
        }

    def capture_camera_frame_jpeg(self) -> bytes | None:
        if self.fault_network_disconnected:
            return None
        zone_id = self._detect_zone(self.local_x_m, self.local_y_m) or "zone-a"
        stress_profile = self.zone_state.get(zone_id, {}).get("stress", "healthy")

        # Synthesize a realistic BGR botanical leaf frame for OpenCV analysis
        img = np.full((360, 480, 3), (38, 48, 42), dtype=np.uint8)
        # Soil background texture
        cv2.rectangle(img, (0, 260), (480, 360), (54, 72, 92), -1)

        # Draw main leaf ellipse
        leaf_color = (42, 148, 52) if stress_profile == "healthy" else (40, 132, 62)
        cv2.ellipse(img, (240, 175), (145, 88), -12, 0, 360, leaf_color, -1)
        # Leaf midrib vein
        cv2.line(img, (105, 200), (375, 150), (75, 175, 85), 3)

        if stress_profile == "chlorosis":
            # Yellowing chlorosis patches (high Hue ~24-34 in OpenCV HSV)
            cv2.ellipse(img, (295, 155), (58, 34), -10, 0, 360, (35, 195, 210), -1)
            cv2.ellipse(img, (185, 195), (42, 24), -15, 0, 360, (40, 185, 198), -1)
        elif stress_profile == "leaf_spot":
            # Brown necrotic lesions + mild yellowing halo
            for cx, cy, r in [(210, 165, 18), (275, 185, 22), (245, 140, 14), (310, 160, 16)]:
                cv2.circle(img, (cx, cy), r + 6, (35, 180, 195), -1)
                cv2.circle(img, (cx, cy), r, (26, 48, 108), -1)

        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        return buf.tobytes() if ok else None
