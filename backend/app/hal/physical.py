from datetime import datetime, timezone
import json
import threading
from typing import Any
from app.core.config import settings
from app.hal.base import RobotAdapter
from app.schemas.protocol import AckMessage, CommandMessage, StatusMessage, TelemetryMessage


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PhysicalRobotAdapter(RobotAdapter):
    """
    Physical TerraScout X1 adapter over MQTT / HTTP ingest.
    Strictly isolated from simulation: if hardware is offline, it NEVER returns simulated telemetry.
    """

    def __init__(self, robot_id: str = "terrascout-x1") -> None:
        self.robot_id = robot_id
        self.operating_mode = "physical"
        self.firmware_version = "unknown"
        self.connected: bool = False
        self.emergency_stop: bool = False
        self.last_telemetry: TelemetryMessage | None = None
        self.last_seen_at: datetime | None = None
        self.last_camera_frame: bytes | None = None
        self.mqtt_connected: bool = False
        self._mqtt_client: Any = None
        self.route_history: list[dict[str, Any]] = []
        self.pending_http_commands: list[dict[str, Any]] = []
        self._queue_lock = threading.Lock()

    def try_connect_mqtt(self) -> bool:
        try:
            import paho.mqtt.client as mqtt

            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"terranexus-api-{self.robot_id}")
            if settings.mqtt_username:
                client.username_pw_set(settings.mqtt_username, settings.mqtt_password)
            client.connect(settings.mqtt_broker_host, settings.mqtt_broker_port, keepalive=30)
            client.loop_start()
            self._mqtt_client = client
            self.mqtt_connected = True
            return True
        except Exception:
            self.mqtt_connected = False
            return False

    def ingest_telemetry(self, telemetry: TelemetryMessage) -> None:
        if telemetry.operating_mode != "physical" or telemetry.data_source != "physical_sensor":
            raise ValueError("Physical adapter only accepts physical_sensor telemetry in physical mode.")
        self.last_telemetry = telemetry
        self.last_seen_at = _utcnow()
        self.connected = True
        self.emergency_stop = telemetry.emergency_stop
        if telemetry.local_x_m is not None and telemetry.local_y_m is not None:
            self.route_history.append(
                {
                    "x": telemetry.local_x_m,
                    "y": telemetry.local_y_m,
                    "ts": telemetry.timestamp.isoformat(),
                }
            )
            self.route_history = self.route_history[-60:]

    def mark_disconnected(self) -> None:
        self.connected = False

    def ingest_camera_frame(self, frame_jpeg: bytes) -> None:
        if not frame_jpeg:
            raise ValueError("Camera frame cannot be empty.")
        self.last_camera_frame = frame_jpeg
        self.last_seen_at = _utcnow()
        self.connected = True

    def pop_pending_commands(self) -> list[dict[str, Any]]:
        with self._queue_lock:
            queued = self.pending_http_commands
            self.pending_http_commands = []
        return queued

    def get_status(self) -> StatusMessage:
        # Consider physical robot disconnected if no telemetry within 45s
        is_online = self.connected
        if self.last_seen_at is not None:
            age = (_utcnow() - self.last_seen_at).total_seconds()
            if age > 45:
                is_online = False
        return StatusMessage(
            schema_version="1.0",
            robot_id=self.robot_id,
            timestamp=_utcnow(),
            connected=is_online,
            operating_mode="physical",
            firmware_version=self.firmware_version,
            emergency_stop=self.emergency_stop,
        )

    def read_telemetry(self) -> TelemetryMessage | None:
        # Strictly return None when no real physical telemetry has been received
        if not self.get_status().connected:
            return None
        return self.last_telemetry

    def execute_command(self, cmd: CommandMessage) -> AckMessage:
        now = _utcnow()
        if not self.get_status().connected and not self.mqtt_connected:
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="FAILED",
                timestamp=now,
                message=(
                    "Physical TerraScout X1 is offline (no MQTT broker or recent hardware heartbeat). "
                    "System will NOT silently fall back to simulation."
                ),
                error_code="ROBOT_OFFLINE",
                result=None,
            )

        topic = f"{settings.mqtt_topic_prefix}/{self.robot_id}/commands"
        payload = json.dumps(cmd.model_dump(mode="json"))

        # Safety rule: NEVER retain movement or pump commands in MQTT (retain=False always)
        if self._mqtt_client and self.mqtt_connected:
            self._mqtt_client.publish(topic, payload=payload, qos=1, retain=False)
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=self.robot_id,
                status="ACCEPTED",
                timestamp=now,
                message=f"Command {cmd.action} published to {topic} (QoS=1, retain=false).",
                error_code=None,
                result={"topic": topic, "retain": False},
            )

        with self._queue_lock:
            self.pending_http_commands.append(cmd.model_dump(mode="json"))
            self.pending_http_commands = self.pending_http_commands[-50:]
            depth = len(self.pending_http_commands)
        return AckMessage(
            command_id=cmd.command_id,
            robot_id=self.robot_id,
            status="ACCEPTED",
            timestamp=now,
            message=f"Command {cmd.action} queued for physical HTTP polling client.",
            error_code=None,
            result={"transport": "http_queue", "queue_depth": depth},
        )

    def get_diagnostics(self) -> dict[str, Any]:
        status = self.get_status()
        return {
            "robot_id": self.robot_id,
            "operating_mode": "physical",
            "data_source": "physical_sensor",
            "localization_source": "measured_gps_or_uwb" if status.connected else "unavailable",
            "connected": status.connected,
            "mqtt_broker": f"{settings.mqtt_broker_host}:{settings.mqtt_broker_port}",
            "mqtt_connected": self.mqtt_connected,
            "last_seen_at": self.last_seen_at.isoformat() if self.last_seen_at else None,
            "firmware_version": self.firmware_version,
            "emergency_stop": self.emergency_stop,
            "route_history": self.route_history,
        }

    def capture_camera_frame_jpeg(self) -> bytes | None:
        if not self.get_status().connected:
            return None
        return self.last_camera_frame
