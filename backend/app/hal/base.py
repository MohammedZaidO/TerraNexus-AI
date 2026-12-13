from abc import ABC, abstractmethod
from typing import Any
from app.schemas.protocol import AckMessage, CommandMessage, StatusMessage, TelemetryMessage


class RobotAdapter(ABC):
    """Hardware Abstraction Layer so simulated and physical robots use identical v1.0 contracts."""

    robot_id: str
    operating_mode: str

    @abstractmethod
    def get_status(self) -> StatusMessage:
        ...

    @abstractmethod
    def read_telemetry(self) -> TelemetryMessage | None:
        ...

    @abstractmethod
    def execute_command(self, cmd: CommandMessage) -> AckMessage:
        ...

    @abstractmethod
    def get_diagnostics(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def capture_camera_frame_jpeg(self) -> bytes | None:
        ...
