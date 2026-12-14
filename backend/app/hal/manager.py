from datetime import datetime, timedelta, timezone
import json
import uuid
from typing import Any
from sqlalchemy.orm import Session

from app.core.config import settings
from app.hal.base import RobotAdapter
from app.hal.physical import PhysicalRobotAdapter
from app.hal.simulator import SimulatedRobotAdapter
from app.models.db_models import (
    CommandAudit,
    IrrigationApproval,
    MissionEvent,
    TelemetryRecord,
)
from app.schemas.protocol import AckMessage, CommandMessage, OperatingMode, TelemetryMessage


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class RobotManager:
    """
    Deterministic safety gateway and mode manager for TerraScout X1.
    Enforces:
    - Command deduplication (command_id 10-minute window)
    - Command expiration (expires_at)
    - Approval verification for actuated irrigation/treatment commands
    - Stale telemetry checks before PUMP_ON
    - Strict simulation vs physical mode isolation (never silently falls back)
    """

    def __init__(self, robot_id: str | None = None) -> None:
        self.robot_id = robot_id or settings.default_robot_id
        self.mode: OperatingMode = (
            "physical" if settings.default_operating_mode == "physical" else "simulation"
        )
        self.simulator = SimulatedRobotAdapter(robot_id=self.robot_id)
        self.physical = PhysicalRobotAdapter(robot_id=self.robot_id)

        # In-memory deduplication cache: command_id -> (timestamp, AckMessage)
        self._dedup_cache: dict[str, tuple[datetime, AckMessage]] = {}
        # Telemetry sequence deduplication: (robot_id, operating_mode, sequence_id)
        self._seen_sequences: set[tuple[str, str, int]] = set()
        self._last_telemetry_at: dict[str, datetime] = {}

    @property
    def active_adapter(self) -> RobotAdapter:
        return self.simulator if self.mode == "simulation" else self.physical

    def set_mode(self, new_mode: OperatingMode, db: Session | None = None) -> dict[str, Any]:
        if new_mode not in ("simulation", "physical"):
            raise ValueError("Mode must be 'simulation' or 'physical'.")
        prev = self.mode
        self.mode = new_mode
        if new_mode == "physical" and not self.physical.mqtt_connected:
            self.physical.try_connect_mqtt()
        if db is not None and prev != new_mode:
            self.record_event(
                db=db,
                severity="WARNING" if new_mode == "physical" else "INFO",
                event_type="MODE_SWITCHED",
                message_en=f"Operating mode switched from {prev} to {new_mode}.",
                message_ar=f"تم تبديل وضع التشغيل من {prev} إلى {new_mode}.",
                payload={"previous_mode": prev, "operating_mode": new_mode},
            )
        return {
            "operating_mode": self.mode,
            "status": self.active_adapter.get_status().model_dump(mode="json"),
        }

    def record_event(
        self,
        db: Session,
        severity: str,
        event_type: str,
        message_en: str,
        message_ar: str,
        zone_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> MissionEvent:
        ev = MissionEvent(
            event_id=f"evt-{uuid.uuid4().hex[:12]}",
            robot_id=self.robot_id,
            zone_id=zone_id,
            severity=severity,
            event_type=event_type,
            message_en=message_en,
            message_ar=message_ar,
            payload_json=json.dumps(payload or {}),
            timestamp=_utcnow(),
        )
        db.add(ev)
        db.commit()
        return ev

    def ingest_telemetry(self, db: Session, telemetry: TelemetryMessage) -> dict[str, Any]:
        # Mode isolation: reject mismatched mode telemetry
        if telemetry.operating_mode != self.mode:
            return {
                "accepted": False,
                "reason": "MODE_MISMATCH",
                "message": f"Active mode is '{self.mode}', cannot ingest '{telemetry.operating_mode}' telemetry.",
            }

        seq_key = (telemetry.robot_id, telemetry.operating_mode, telemetry.sequence_id)
        if seq_key in self._seen_sequences:
            return {
                "accepted": False,
                "duplicate": True,
                "reason": "DUPLICATE_TELEMETRY",
                "message": f"Duplicate telemetry sequence_id={telemetry.sequence_id} ignored.",
            }

        now = _utcnow()
        age_seconds = (now - _ensure_aware(telemetry.timestamp)).total_seconds()
        is_stale = age_seconds > settings.stale_telemetry_seconds

        effective_quality = "STALE" if is_stale and telemetry.sensor_quality == "GOOD" else telemetry.sensor_quality

        if self.mode == "physical":
            self.physical.ingest_telemetry(telemetry)

        self._seen_sequences.add(seq_key)
        if not is_stale:
            self._last_telemetry_at[self.mode] = _ensure_aware(telemetry.timestamp)

        rec = TelemetryRecord(
            schema_version=telemetry.schema_version,
            robot_id=telemetry.robot_id,
            timestamp=_ensure_aware(telemetry.timestamp),
            sequence_id=telemetry.sequence_id,
            data_source=telemetry.data_source,
            operating_mode=telemetry.operating_mode,
            battery_voltage=telemetry.battery_voltage,
            battery_percent=telemetry.battery_percent,
            soil_moisture_raw=telemetry.soil_moisture_raw,
            soil_moisture_percent=telemetry.soil_moisture_percent,
            air_temperature_c=telemetry.air_temperature_c,
            air_humidity_percent=telemetry.air_humidity_percent,
            soil_temperature_c=telemetry.soil_temperature_c,
            ec_ms_cm=telemetry.ec_ms_cm,
            ph=telemetry.ph,
            obstacle_distance_cm=telemetry.obstacle_distance_cm,
            latitude=telemetry.latitude,
            longitude=telemetry.longitude,
            local_x_m=telemetry.local_x_m,
            local_y_m=telemetry.local_y_m,
            zone_id=telemetry.zone_id,
            sample_id=telemetry.sample_id,
            pump_state=telemetry.pump_state,
            emergency_stop=telemetry.emergency_stop,
            sensor_quality=effective_quality,
            is_stale=is_stale,
        )
        db.add(rec)
        db.commit()
        return {
            "accepted": True,
            "duplicate": False,
            "is_stale": is_stale,
            "sensor_quality": effective_quality,
            "age_seconds": round(age_seconds, 2),
        }

    def poll_telemetry(self, db: Session) -> TelemetryMessage | None:
        tel = self.active_adapter.read_telemetry()
        if tel is None:
            return None
        self.ingest_telemetry(db, tel)
        return tel

    def _prune_dedup_cache(self) -> None:
        cutoff = _utcnow() - timedelta(minutes=10)
        expired_ids = [cid for cid, (ts, _) in self._dedup_cache.items() if ts < cutoff]
        for cid in expired_ids:
            del self._dedup_cache[cid]

    def dispatch_command(self, db: Session, cmd: CommandMessage) -> AckMessage:
        self._prune_dedup_cache()
        now = _utcnow()

        # 1. Deduplication check
        if cmd.command_id in self._dedup_cache:
            _, prior_ack = self._dedup_cache[cmd.command_id]
            return AckMessage(
                command_id=cmd.command_id,
                robot_id=cmd.robot_id,
                status="REJECTED",
                timestamp=now,
                message=f"Duplicate command_id ignored (prior status: {prior_ack.status}).",
                error_code="DUPLICATE_COMMAND",
                result={"prior_status": prior_ack.status},
            )

        # 2. Expiration check (EMERGENCY_STOP, STOP, PUMP_OFF never expire for safety)
        if cmd.action not in ("EMERGENCY_STOP", "STOP", "PUMP_OFF"):
            if now > _ensure_aware(cmd.expires_at):
                ack = AckMessage(
                    command_id=cmd.command_id,
                    robot_id=cmd.robot_id,
                    status="EXPIRED",
                    timestamp=now,
                    message="Command expired before execution.",
                    error_code="COMMAND_EXPIRED",
                    result=None,
                )
                self._audit_and_cache(db, cmd, ack)
                return ack

        # 3. Authorization & safety gateway for PUMP_ON
        if cmd.action == "PUMP_ON":
            if not cmd.approval_id:
                ack = AckMessage(
                    command_id=cmd.command_id,
                    robot_id=cmd.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message="PUMP_ON requires an explicit human approval_id.",
                    error_code="APPROVAL_REQUIRED",
                    result=None,
                )
                self._audit_and_cache(db, cmd, ack)
                return ack

            approval = (
                db.query(IrrigationApproval)
                .filter(IrrigationApproval.approval_id == cmd.approval_id)
                .first()
            )
            if not approval or approval.status not in ("APPROVED",):
                ack = AckMessage(
                    command_id=cmd.command_id,
                    robot_id=cmd.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message=f"Approval '{cmd.approval_id}' is not valid or not in APPROVED state.",
                    error_code="APPROVAL_REQUIRED",
                    result=None,
                )
                self._audit_and_cache(db, cmd, ack)
                return ack

            if now > _ensure_aware(approval.expires_at):
                approval.status = "EXPIRED"
                db.commit()
                ack = AckMessage(
                    command_id=cmd.command_id,
                    robot_id=cmd.robot_id,
                    status="EXPIRED",
                    timestamp=now,
                    message="Irrigation approval has expired. Re-approve with fresh telemetry.",
                    error_code="COMMAND_EXPIRED",
                    result=None,
                )
                self._audit_and_cache(db, cmd, ack)
                return ack

            # Stale telemetry check
            latest = (
                db.query(TelemetryRecord)
                .filter(
                    TelemetryRecord.robot_id == self.robot_id,
                    TelemetryRecord.operating_mode == self.mode,
                )
                .order_by(TelemetryRecord.timestamp.desc())
                .first()
            )
            if latest is None or (now - _ensure_aware(latest.timestamp)).total_seconds() > settings.stale_telemetry_seconds:
                ack = AckMessage(
                    command_id=cmd.command_id,
                    robot_id=cmd.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message="Refusing PUMP_ON: latest sensor telemetry is missing or stale (>30s).",
                    error_code="STALE_TELEMETRY",
                    result=None,
                )
                self._audit_and_cache(db, cmd, ack)
                return ack

            if latest.sensor_quality == "FAULT":
                ack = AckMessage(
                    command_id=cmd.command_id,
                    robot_id=cmd.robot_id,
                    status="REJECTED",
                    timestamp=now,
                    message="Refusing PUMP_ON: active sensor fault detected.",
                    error_code="SENSOR_FAULT",
                    result=None,
                )
                self._audit_and_cache(db, cmd, ack)
                return ack

        # 4. Execute through active HAL adapter
        ack = self.active_adapter.execute_command(cmd)
        self._audit_and_cache(db, cmd, ack)

        # Record mission events for high-signal actions
        if cmd.action in ("EMERGENCY_STOP", "RESET_ESTOP", "SAMPLE_SOIL", "PUMP_ON", "PUMP_OFF"):
            sev = "CRITICAL" if cmd.action == "EMERGENCY_STOP" else ("WARNING" if ack.status in ("REJECTED", "FAILED", "EXPIRED") else "INFO")
            self.record_event(
                db=db,
                severity=sev,
                event_type=f"CMD_{cmd.action}",
                message_en=ack.message,
                message_ar=f"[{cmd.action}] {ack.message}",
                zone_id=(cmd.parameters or {}).get("zone_id"),
                payload={"command_id": cmd.command_id, "status": ack.status, "error_code": ack.error_code},
            )
        return ack

    def _audit_and_cache(self, db: Session, cmd: CommandMessage, ack: AckMessage) -> None:
        self._dedup_cache[cmd.command_id] = (_utcnow(), ack)
        existing = db.query(CommandAudit).filter(CommandAudit.command_id == cmd.command_id).first()
        if not existing:
            audit = CommandAudit(
                command_id=cmd.command_id,
                robot_id=cmd.robot_id,
                action=cmd.action,
                parameters_json=json.dumps(cmd.parameters or {}),
                approval_id=cmd.approval_id,
                operating_mode=self.mode,
                issued_at=_ensure_aware(cmd.issued_at),
                expires_at=_ensure_aware(cmd.expires_at),
                ack_status=ack.status,
                error_code=ack.error_code,
                ack_message=ack.message,
                result_json=json.dumps(ack.result) if ack.result is not None else None,
            )
            db.add(audit)
            db.commit()


robot_manager = RobotManager()
