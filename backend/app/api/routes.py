from datetime import datetime, timedelta, timezone
import csv
import io
import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.auth import (
    AuthUser,
    auth_manager,
    clear_session_cookie,
    get_optional_user,
    require_authenticated_user,
    require_operator,
    require_robot_device,
    set_session_cookie,
)
from app.core.config import settings
from app.core.database import get_db
from app.engines.assistant import run_assistant_query
from app.engines.crop_suitability import evaluate_crop_suitability
from app.engines.irrigation import calculate_irrigation_plan
from app.engines.plant_vision import analyze_plant_image
from app.engines.soil import analyze_soil_sample, calibrate_moisture
from app.hal.manager import robot_manager
from app.hal.serial_gateway import uno_gateway
from app.models.db_models import (
    CommandAudit,
    FarmZone,
    IrrigationApproval,
    MissionEvent,
    PlantInspection,
    SensorCalibration,
    SoilSample,
    TelemetryRecord,
    TreatmentMission,
    UnoSensorReading,
)
from app.schemas.protocol import CommandAction, CommandMessage, OperatingMode, TelemetryMessage


public_router = APIRouter(prefix="/api")
device_router = APIRouter(prefix="/api", dependencies=[Depends(require_robot_device)])
router = APIRouter(prefix="/api", dependencies=[Depends(require_authenticated_user)])
operator_router = APIRouter(prefix="/api", dependencies=[Depends(require_operator)])


MAX_UPLOAD_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB cap
_active_actuator_test: dict[str, Any] = {"actuator": None, "expires_at": None}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _zone_latest_moisture(db: Session, zone: FarmZone) -> tuple[float | None, float | None, str]:
    """Return (moisture_percent, ec_ms_cm, data_source) strictly for the active operating mode."""
    latest_sample = (
        db.query(SoilSample)
        .filter(
            SoilSample.zone_id == zone.id,
            SoilSample.operating_mode == robot_manager.mode,
            SoilSample.moisture_calibrated.isnot(None),
        )
        .order_by(SoilSample.timestamp.desc())
        .first()
    )
    latest_tel = (
        db.query(TelemetryRecord)
        .filter(
            TelemetryRecord.zone_id == zone.id,
            TelemetryRecord.operating_mode == robot_manager.mode,
            TelemetryRecord.soil_moisture_percent.isnot(None),
        )
        .order_by(TelemetryRecord.timestamp.desc())
        .first()
    )

    if latest_sample and latest_tel:
        sample_ts = latest_sample.timestamp.replace(tzinfo=timezone.utc) if latest_sample.timestamp.tzinfo is None else latest_sample.timestamp
        tel_ts = latest_tel.timestamp.replace(tzinfo=timezone.utc) if latest_tel.timestamp.tzinfo is None else latest_tel.timestamp
        if tel_ts >= sample_ts:
            return latest_tel.soil_moisture_percent, latest_tel.ec_ms_cm, latest_tel.data_source
        return latest_sample.moisture_calibrated, latest_sample.ec_ms_cm, latest_sample.data_source

    if latest_sample:
        return latest_sample.moisture_calibrated, latest_sample.ec_ms_cm, latest_sample.data_source

    if latest_tel:
        return latest_tel.soil_moisture_percent, latest_tel.ec_ms_cm, latest_tel.data_source

    if robot_manager.mode == "simulation":
        zstate = robot_manager.simulator.zone_state.get(zone.id)
        if zstate:
            return float(zstate["moisture"]), zstate.get("ec"), "simulated"

    # Physical mode with no measured telemetry yet -> strictly None (never invent)
    return None, None, "unavailable"


# ---------- Authentication & Robot Pairing ----------

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class PairingVerifyRequest(BaseModel):
    pairing_code: str = Field(..., min_length=6, max_length=6)
    robot_id: str = Field(..., min_length=1, max_length=64)
    firmware_version: str = Field(default="1.0.0-lab", max_length=64)


@public_router.post("/auth/login")
def login(req: LoginRequest, response: Response) -> dict[str, Any]:
    user = auth_manager.verify_user_credentials(req.username.strip(), req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = auth_manager.issue_session_token(user)
    set_session_cookie(response, token)
    return {
        "authenticated": True,
        "username": user.username,
        "role": user.role,
        "access_token": token,
        "token_type": "bearer",
    }


@public_router.post("/auth/logout")
def logout(response: Response) -> dict[str, Any]:
    clear_session_cookie(response)
    return {"authenticated": False}


@public_router.get("/auth/me")
def auth_me(request: Request) -> dict[str, Any]:
    user = get_optional_user(request)
    if not user:
        return {"authenticated": False, "username": None, "role": None}
    return {"authenticated": True, "username": user.username, "role": user.role}


@operator_router.post("/auth/pairing-code")
def create_robot_pairing_code() -> dict[str, Any]:
    """Generate a short-lived 6-digit pairing code for lab robot onboarding."""
    return auth_manager.create_pairing_code(robot_manager.robot_id)


@device_router.post("/robot/pairing/verify")
def verify_robot_pairing(req: PairingVerifyRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Verify device token + single-use 6-digit pairing code during lab setup."""
    if not auth_manager.consume_pairing_code(req.pairing_code, req.robot_id):
        raise HTTPException(status_code=401, detail="Invalid or expired pairing code.")
    robot_manager.physical.firmware_version = req.firmware_version
    robot_manager.physical.connected = True
    robot_manager.physical.last_seen_at = _utcnow()
    robot_manager.record_event(
        db=db,
        severity="INFO",
        event_type="ROBOT_PAIRED",
        message_en=f"Physical robot {req.robot_id} paired (firmware {req.firmware_version}).",
        message_ar=f"تم إقران الروبوت الفعلي {req.robot_id} بنجاح (البرنامج الثابت {req.firmware_version}).",
        payload={"robot_id": req.robot_id, "firmware_version": req.firmware_version},
    )
    return {"paired": True, "robot_id": req.robot_id, "firmware_version": req.firmware_version}


# ---------- Health & Dashboard ----------

@public_router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    zone_count = db.query(FarmZone).count()
    status = robot_manager.active_adapter.get_status()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "protocol_version": "1.0",
        "operating_mode": robot_manager.mode,
        "robot_connected": status.connected,
        "zones_configured": zone_count,
    }


@router.get("/zones")
def list_zones(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    zones = db.query(FarmZone).order_by(FarmZone.id.asc()).all()
    uno_st = uno_gateway.get_status()
    uno_connected = bool(uno_st.get("connected"))
    uno_replay = bool(uno_st.get("is_replay"))
    uno_latest = uno_st.get("latest_reading")
    uno_zone = uno_st.get("zone_id")

    out = []
    for z in zones:
        moisture, ec, source = _zone_latest_moisture(db, z)
        uno_live = False
        soil_raw = None
        air_temp = None
        air_rh = None
        air_vpd = None
        sensor_quality = None

        if (uno_connected or uno_replay) and uno_latest and z.id == uno_zone:
            uno_live = uno_connected
            source = "real_hardware_uno_usb" if uno_connected else "recorded_physical_hardware_com6"
            soil_raw = uno_latest.get("soil_moisture_raw")
            air_temp = uno_latest.get("air_temperature_c")
            air_rh = uno_latest.get("air_humidity_percent")
            air_vpd = uno_latest.get("air_vpd_kpa")
            sensor_quality = uno_latest.get("sensor_quality")
            if uno_latest.get("soil_moisture_percent") is not None:
                moisture = uno_latest["soil_moisture_percent"]
            else:
                moisture = None
            ec = None  # Arduino Uno node does not have an EC probe; never fabricate

        if moisture is None:
            condition = "UNCALIBRATED" if (uno_live or (uno_replay and z.id == uno_zone)) else "UNAVAILABLE"
        elif moisture < z.target_moisture_min:
            condition = "DRY"
        elif moisture > z.target_moisture_max:
            condition = "WET"
        else:
            condition = "OPTIMAL"
        out.append(
            {
                "id": z.id,
                "name_en": z.name_en,
                "name_ar": z.name_ar,
                "crop_type": z.crop_type,
                "crop_name_ar": z.crop_name_ar,
                "area_m2": z.area_m2,
                "root_depth_m": z.root_depth_m,
                "target_moisture_min": z.target_moisture_min,
                "target_moisture_max": z.target_moisture_max,
                "soil_type": z.soil_type,
                "pump_flow_lpm": z.pump_flow_lpm,
                "center_x_m": z.center_x_m,
                "center_y_m": z.center_y_m,
                "center_lat": z.center_lat,
                "center_lon": z.center_lon,
                "polygon_local": json.loads(z.polygon_local_json),
                "current_moisture_percent": moisture,
                "current_ec_ms_cm": ec,
                "data_source": source,
                "uno_live": uno_live,
                "soil_moisture_raw": soil_raw,
                "air_temperature_c": air_temp,
                "air_humidity_percent": air_rh,
                "air_vpd_kpa": air_vpd,
                "sensor_quality": sensor_quality,
                "condition": condition,
            }
        )
    return out


@router.get("/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    status = robot_manager.active_adapter.get_status()
    diagnostics = robot_manager.active_adapter.get_diagnostics()
    uno_st = uno_gateway.get_status()
    uno_connected = bool(uno_st.get("connected"))
    uno_replay = bool(uno_st.get("is_replay"))
    uno_latest = uno_st.get("latest_reading")
    latest_tel = (
        db.query(TelemetryRecord)
        .filter(
            TelemetryRecord.robot_id == robot_manager.robot_id,
            TelemetryRecord.operating_mode == robot_manager.mode,
        )
        .order_by(TelemetryRecord.timestamp.desc())
        .first()
    )
    zones = list_zones(db)
    recent_events = (
        db.query(MissionEvent).order_by(MissionEvent.timestamp.desc()).limit(10).all()
    )
    approvals = (
        db.query(IrrigationApproval).order_by(IrrigationApproval.created_at.desc()).limit(20).all()
    )
    total_water_delivered_l = round(
        sum(a.measured_volume_l or 0.0 for a in approvals if a.status == "COMPLETED"), 1
    )
    inspections = (
        db.query(PlantInspection).order_by(PlantInspection.timestamp.desc()).limit(5).all()
    )

    alerts: list[dict[str, Any]] = []
    if status.emergency_stop:
        alerts.append(
            {
                "severity": "CRITICAL",
                "code": "ESTOP_ACTIVE",
                "title_en": "Emergency Stop Latched",
                "title_ar": "التوقف الطارئ مُفعّل",
                "detail_en": "All actuators and pumps are locked until operator reset.",
                "detail_ar": "جميع المحركات والمضخات متوقفة حتى إعادة الضبط اليدوي.",
            }
        )
    if not status.connected and not uno_connected and not uno_replay:
        alerts.append(
            {
                "severity": "CRITICAL",
                "code": "ROBOT_OFFLINE",
                "title_en": f"Hardware Offline ({robot_manager.mode} mode)",
                "title_ar": f"الأجهزة غير متصلة (وضع {robot_manager.mode})",
                "detail_en": "No live USB Uno or TerraScout telemetry received. System does not fall back to simulated data.",
                "detail_ar": "لا توجد بيانات حية. النظام لا ينتقل تلقائياً للبيانات المحاكاة.",
            }
        )
    for z in zones:
        if z["condition"] == "DRY":
            alerts.append(
                {
                    "severity": "WARNING",
                    "code": "ZONE_DRY",
                    "zone_id": z["id"],
                    "title_en": f"{z['name_en']} is dry ({z['current_moisture_percent']}%)",
                    "title_ar": f"{z['name_ar']} جافة ({z['current_moisture_percent']}%)",
                    "detail_en": f"Below {z['target_moisture_min']}% threshold. Review bounded irrigation plan.",
                    "detail_ar": f"أقل من الحد الأدنى {z['target_moisture_min']}%. راجع خطة الري المحدودة.",
                }
            )
    for insp in inspections:
        if insp.status_classification in ("suspected_chlorosis_stress", "suspected_necrotic_lesions"):
            alerts.append(
                {
                    "severity": "WARNING",
                    "code": "PLANT_STRESS",
                    "zone_id": insp.zone_id,
                    "title_en": f"Visible plant stress in {insp.zone_id} ({insp.status_classification})",
                    "title_ar": f"إجهاد نباتي مرئي في {insp.zone_id}",
                    "detail_en": insp.summary_en,
                    "detail_ar": insp.summary_ar,
                }
            )

    recommendations: list[dict[str, Any]] = []
    dry_zones = [z for z in zones if z["condition"] == "DRY"]
    if dry_zones:
        dz = dry_zones[0]
        recommendations.append(
            {
                "priority": "HIGH",
                "action_type": "IRRIGATION",
                "zone_id": dz["id"],
                "title_en": f"Approve bounded irrigation for {dz['name_en']}",
                "title_ar": f"الموافقة على ري محدود لـ {dz['name_ar']}",
                "reason_en": f"Soil moisture at {dz['current_moisture_percent']}% (target {dz['target_moisture_min']}–{dz['target_moisture_max']}%).",
                "reason_ar": f"رطوبة التربة {dz['current_moisture_percent']}% (المستهدف {dz['target_moisture_min']}–{dz['target_moisture_max']}%).",
            }
        )
    recommendations.append(
        {
            "priority": "MEDIUM",
            "action_type": "SOIL_SAMPLE",
            "zone_id": "zone-b",
            "title_en": "Collect fresh soil sample in Zone B — Greenhouse Tomatoes",
            "title_ar": "أخذ عينة تربة جديدة في المنطقة ب — طماطم البيت المحمي",
            "reason_en": "Verify calibrated moisture and water EC before midday heat peak.",
            "reason_ar": "التحقق من الرطوبة المعايرة ومؤشر الملوحة قبل ذروة حرارة الظهيرة.",
        }
    )

    live_uno_telemetry = (
        {
            "timestamp": uno_latest.get("received_at"),
            "sequence_id": uno_latest.get("sequence_id"),
            "data_source": "real_hardware_uno_usb",
            "operating_mode": "physical",
            "battery_percent": None,
            "battery_voltage": None,
            "soil_moisture_raw": uno_latest.get("soil_moisture_raw"),
            "soil_moisture_percent": uno_latest.get("soil_moisture_percent"),
            "air_temperature_c": uno_latest.get("air_temperature_c"),
            "air_humidity_percent": uno_latest.get("air_humidity_percent"),
            "air_vpd_kpa": uno_latest.get("air_vpd_kpa"),
            "soil_temperature_c": None,
            "ec_ms_cm": None,
            "ph": None,
            "obstacle_distance_cm": None,
            "local_x_m": None,
            "local_y_m": None,
            "zone_id": uno_latest.get("zone_id"),
            "plant_id": uno_latest.get("plant_id"),
            "pump_state": "OFF",
            "emergency_stop": False,
            "sensor_quality": uno_latest.get("sensor_quality"),
        }
        if uno_connected and uno_latest
        else None
    )

    return {
        "operating_mode": robot_manager.mode,
        "robot_status": status.model_dump(mode="json"),
        "uno_serial": uno_st,
        "diagnostics": diagnostics,
        "latest_telemetry": (
            live_uno_telemetry
            if live_uno_telemetry is not None
            else (
                {
                    "timestamp": latest_tel.timestamp.isoformat(),
                    "sequence_id": latest_tel.sequence_id,
                    "data_source": latest_tel.data_source,
                    "operating_mode": latest_tel.operating_mode,
                    "battery_percent": latest_tel.battery_percent,
                    "battery_voltage": latest_tel.battery_voltage,
                    "soil_moisture_raw": latest_tel.soil_moisture_raw,
                    "soil_moisture_percent": latest_tel.soil_moisture_percent,
                    "air_temperature_c": latest_tel.air_temperature_c,
                    "air_humidity_percent": latest_tel.air_humidity_percent,
                    "soil_temperature_c": latest_tel.soil_temperature_c,
                    "ec_ms_cm": latest_tel.ec_ms_cm,
                    "ph": latest_tel.ph,
                    "obstacle_distance_cm": latest_tel.obstacle_distance_cm,
                    "local_x_m": latest_tel.local_x_m,
                    "local_y_m": latest_tel.local_y_m,
                    "zone_id": latest_tel.zone_id,
                    "pump_state": latest_tel.pump_state,
                    "emergency_stop": latest_tel.emergency_stop,
                    "sensor_quality": latest_tel.sensor_quality,
                }
                if latest_tel and status.connected
                else None
            )
        ),
        "zones": zones,
        "alerts": alerts,
        "recommendations": recommendations,
        "kpis": {
            "total_water_delivered_l": total_water_delivered_l,
            "soil_samples_count": db.query(SoilSample).count(),
            "plant_inspections_count": db.query(PlantInspection).count(),
            "completed_irrigations_count": sum(1 for a in approvals if a.status == "COMPLETED"),
            "active_alerts_count": len(alerts),
        },
        "recent_events": [
            {
                "event_id": e.event_id,
                "zone_id": e.zone_id,
                "severity": e.severity,
                "event_type": e.event_type,
                "message_en": e.message_en,
                "message_ar": e.message_ar,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in recent_events
        ],
    }


# ---------- Robot Mission Control & Telemetry ----------

class ModeSwitchRequest(BaseModel):
    operating_mode: OperatingMode


class FaultConfigRequest(BaseModel):
    obstacle: bool | None = None
    sensor_failure: bool | None = None
    network_disconnected: bool | None = None
    optional_ph_installed: bool | None = None


class QuickCommandRequest(BaseModel):
    action: CommandAction
    parameters: dict[str, Any] = Field(default_factory=dict)
    approval_id: str | None = None
    command_id: str | None = None
    ttl_seconds: int = Field(default=15, ge=-60, le=300)


class NavigateRequest(BaseModel):
    zone_id: str


@router.get("/robot/status")
def robot_status() -> dict[str, Any]:
    return {
        "operating_mode": robot_manager.mode,
        "status": robot_manager.active_adapter.get_status().model_dump(mode="json"),
        "diagnostics": robot_manager.active_adapter.get_diagnostics(),
    }


@operator_router.post("/robot/mode")
def switch_robot_mode(req: ModeSwitchRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    return robot_manager.set_mode(req.operating_mode, db=db)


@operator_router.post("/robot/navigate")
def navigate_robot_zone(req: NavigateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    zone = db.get(FarmZone, req.zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail=f"Zone '{req.zone_id}' not found.")
    if robot_manager.mode != "simulation":
        raise HTTPException(
            status_code=409,
            detail="Zone teleport navigation is only available in simulation mode. Drive or send waypoints to physical TerraScout X1.",
        )
    ok = robot_manager.simulator.navigate_to_zone(req.zone_id)
    if not ok:
        raise HTTPException(
            status_code=409,
            detail="Cannot navigate while emergency stop is active or simulator network is disconnected.",
        )
    tel = robot_manager.poll_telemetry(db)
    robot_manager.record_event(
        db=db,
        severity="INFO",
        event_type="ROBOT_NAVIGATED",
        message_en=f"TerraScout X1 navigated to {zone.name_en}.",
        message_ar=f"انتقل الروبوت TerraScout X1 إلى {zone.name_ar}.",
        zone_id=zone.id,
    )
    return {"navigated": True, "zone_id": zone.id, "telemetry": tel.model_dump(mode="json") if tel else None}


@operator_router.post("/robot/simulator/faults")
def configure_simulator_faults(req: FaultConfigRequest) -> dict[str, Any]:
    faults = robot_manager.simulator.set_faults(
        obstacle=req.obstacle,
        sensor_failure=req.sensor_failure,
        network_disconnected=req.network_disconnected,
        optional_ph_installed=req.optional_ph_installed,
    )
    return {"operating_mode": robot_manager.mode, "faults": faults}


@router.get("/robot/telemetry/latest")
def latest_telemetry(
    poll: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if poll:
        tel = robot_manager.poll_telemetry(db)
        if tel is not None:
            return {"connected": True, "operating_mode": robot_manager.mode, "telemetry": tel.model_dump(mode="json")}
    status = robot_manager.active_adapter.get_status()
    return {
        "connected": status.connected,
        "operating_mode": robot_manager.mode,
        "telemetry": None,
        "message": "Robot offline or no telemetry in active mode." if not status.connected else None,
    }


@router.get("/robot/telemetry/history")
def telemetry_history(
    limit: int = Query(default=40, ge=1, le=200),
    zone_id: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    q = db.query(TelemetryRecord).filter(TelemetryRecord.operating_mode == robot_manager.mode)
    if zone_id:
        q = q.filter(TelemetryRecord.zone_id == zone_id)
    rows = q.order_by(TelemetryRecord.timestamp.desc()).limit(limit).all()
    rows.reverse()
    return [
        {
            "timestamp": r.timestamp.isoformat(),
            "sequence_id": r.sequence_id,
            "data_source": r.data_source,
            "operating_mode": r.operating_mode,
            "zone_id": r.zone_id,
            "soil_moisture_raw": r.soil_moisture_raw,
            "soil_moisture_percent": r.soil_moisture_percent,
            "air_temperature_c": r.air_temperature_c,
            "air_humidity_percent": r.air_humidity_percent,
            "soil_temperature_c": r.soil_temperature_c,
            "ec_ms_cm": r.ec_ms_cm,
            "ph": r.ph,
            "battery_percent": r.battery_percent,
            "sensor_quality": r.sensor_quality,
            "is_stale": r.is_stale,
        }
        for r in rows
    ]


@device_router.post("/robot/telemetry/ingest")
def ingest_telemetry(telemetry: TelemetryMessage, db: Session = Depends(get_db)) -> dict[str, Any]:
    return robot_manager.ingest_telemetry(db, telemetry)


@device_router.get("/robot/physical/commands/pending")
def poll_physical_commands() -> dict[str, Any]:
    """Drain queued commands for HTTP-polling physical TerraScout X1 rovers."""
    commands = robot_manager.physical.pop_pending_commands()
    return {"robot_id": robot_manager.robot_id, "commands": commands}


@device_router.post("/robot/physical/camera/ingest")
def ingest_physical_camera_frame(file: UploadFile = File(...)) -> dict[str, Any]:
    """Accept a JPEG frame from the physical ESP32-CAM or laptop gateway."""
    data = file.file.read(MAX_UPLOAD_IMAGE_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded camera frame is empty.")
    if len(data) > MAX_UPLOAD_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded camera frame exceeds 10 MB limit.")
    robot_manager.physical.ingest_camera_frame(data)
    return {"accepted": True, "bytes": len(data)}


@operator_router.post("/robot/commands")
def send_robot_command(req: QuickCommandRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    now = _utcnow()
    cmd = CommandMessage(
        command_id=req.command_id or f"cmd-{uuid.uuid4().hex[:16]}",
        robot_id=robot_manager.robot_id,
        issued_at=now,
        expires_at=now + timedelta(seconds=req.ttl_seconds),
        action=req.action,
        parameters=req.parameters,
        approval_id=req.approval_id,
    )
    ack = robot_manager.dispatch_command(db, cmd)
    # Refresh telemetry after movement/sampling so UI updates smoothly
    if ack.status == "COMPLETED" and req.action in ("MOVE", "SAMPLE_SOIL", "PUMP_ON"):
        robot_manager.poll_telemetry(db)
    return ack.model_dump(mode="json")


@operator_router.post("/robot/commands/raw")
def send_raw_protocol_command(cmd: CommandMessage, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Strict v1.0 CommandMessage endpoint for hardware/protocol contract testing."""
    ack = robot_manager.dispatch_command(db, cmd)
    return ack.model_dump(mode="json")


@router.get("/robot/commands/history")
def command_history(limit: int = Query(default=30, ge=1, le=100), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.query(CommandAudit).order_by(CommandAudit.created_at.desc()).limit(limit).all()
    return [
        {
            "command_id": r.command_id,
            "robot_id": r.robot_id,
            "action": r.action,
            "parameters": json.loads(r.parameters_json),
            "approval_id": r.approval_id,
            "operating_mode": r.operating_mode,
            "issued_at": r.issued_at.isoformat(),
            "expires_at": r.expires_at.isoformat(),
            "ack_status": r.ack_status,
            "error_code": r.error_code,
            "ack_message": r.ack_message,
            "result": json.loads(r.result_json) if r.result_json else None,
        }
        for r in rows
    ]


@router.get("/robot/camera/snapshot")
def camera_snapshot() -> Response:
    frame = robot_manager.active_adapter.capture_camera_frame_jpeg()
    if frame is None:
        raise HTTPException(
            status_code=503,
            detail=f"Camera snapshot unavailable in {robot_manager.mode} mode (robot offline or no camera stream).",
        )
    return Response(content=frame, media_type="image/jpeg")


# ---------- Soil Intelligence Laboratory ----------

class SoilSampleRequest(BaseModel):
    zone_id: str | None = None
    notes: str | None = None


class CalibrationUpdateRequest(BaseModel):
    dry_raw: float = Field(..., ge=500, le=4095)
    wet_raw: float = Field(..., ge=0, le=3500)
    offset: float = Field(default=0.0, ge=-20.0, le=20.0)
    scale: float = Field(default=1.0, ge=0.5, le=2.0)
    calibrated_by: str = Field(default="Operator")
    notes: str | None = None


@router.get("/soil/calibration")
def get_calibration(db: Session = Depends(get_db)) -> dict[str, Any]:
    cal = (
        db.query(SensorCalibration)
        .filter(
            SensorCalibration.robot_id == robot_manager.robot_id,
            SensorCalibration.sensor_type == "soil_moisture",
        )
        .order_by(SensorCalibration.calibrated_at.desc())
        .first()
    )
    if not cal:
        raise HTTPException(status_code=404, detail="Calibration profile not found.")
    return {
        "robot_id": cal.robot_id,
        "sensor_type": cal.sensor_type,
        "dry_raw": cal.dry_raw,
        "wet_raw": cal.wet_raw,
        "offset": cal.offset,
        "scale": cal.scale,
        "calibrated_at": cal.calibrated_at.isoformat(),
        "calibrated_by": cal.calibrated_by,
        "notes": cal.notes,
    }


@operator_router.put("/soil/calibration")
def update_calibration(req: CalibrationUpdateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    if req.dry_raw <= req.wet_raw:
        raise HTTPException(status_code=422, detail="dry_raw must be greater than wet_raw for capacitive probes.")
    cal = SensorCalibration(
        robot_id=robot_manager.robot_id,
        sensor_type="soil_moisture",
        dry_raw=req.dry_raw,
        wet_raw=req.wet_raw,
        offset=req.offset,
        scale=req.scale,
        calibrated_by=req.calibrated_by,
        notes=req.notes,
        calibrated_at=_utcnow(),
    )
    db.add(cal)
    db.commit()
    robot_manager.simulator.set_calibration(req.dry_raw, req.wet_raw)
    return {
        "updated": True,
        "dry_raw": cal.dry_raw,
        "wet_raw": cal.wet_raw,
        "offset": cal.offset,
        "scale": cal.scale,
        "calibrated_at": cal.calibrated_at.isoformat(),
    }


@operator_router.post("/soil/sample")
def collect_soil_sample(req: SoilSampleRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    now = _utcnow()
    cmd = CommandMessage(
        command_id=f"cmd-{uuid.uuid4().hex[:16]}",
        robot_id=robot_manager.robot_id,
        issued_at=now,
        expires_at=now + timedelta(seconds=20),
        action="SAMPLE_SOIL",
        parameters={"zone_id": req.zone_id} if req.zone_id else {},
        approval_id=None,
    )
    ack = robot_manager.dispatch_command(db, cmd)
    if ack.status != "COMPLETED" or not ack.result or not ack.result.get("telemetry"):
        raise HTTPException(
            status_code=409,
            detail={"message": ack.message, "error_code": ack.error_code, "status": ack.status},
        )

    tel_dict = ack.result["telemetry"]
    tel = TelemetryMessage(**tel_dict)
    robot_manager.ingest_telemetry(db, tel)

    cal = (
        db.query(SensorCalibration)
        .filter(
            SensorCalibration.robot_id == robot_manager.robot_id,
            SensorCalibration.sensor_type == "soil_moisture",
        )
        .order_by(SensorCalibration.calibrated_at.desc())
        .first()
    )
    calibrated_pct = (
        calibrate_moisture(tel.soil_moisture_raw, cal)
        if tel.soil_moisture_raw is not None
        else tel.soil_moisture_percent
    )
    zone_id = req.zone_id or tel.zone_id or "zone-a"
    zone = db.get(FarmZone, zone_id)

    analysis = analyze_soil_sample(
        moisture_raw=tel.soil_moisture_raw,
        moisture_calibrated=calibrated_pct,
        soil_temp_c=tel.soil_temperature_c,
        ec_ms_cm=tel.ec_ms_cm,
        ph=tel.ph,
        npk_n=None,
        npk_p=None,
        npk_k=None,
        zone=zone,
        quality_flag=tel.sensor_quality,
    )

    sample = SoilSample(
        sample_id=ack.result["sample_id"],
        robot_id=tel.robot_id,
        zone_id=zone_id,
        timestamp=tel.timestamp,
        data_source=tel.data_source,
        operating_mode=tel.operating_mode,
        moisture_raw=tel.soil_moisture_raw,
        moisture_calibrated=calibrated_pct,
        soil_temperature_c=tel.soil_temperature_c,
        air_temperature_c=tel.air_temperature_c,
        air_humidity_percent=tel.air_humidity_percent,
        ec_ms_cm=tel.ec_ms_cm,
        ph=tel.ph,
        npk_n_mg_kg=None,
        npk_p_mg_kg=None,
        npk_k_mg_kg=None,
        local_x_m=tel.local_x_m,
        local_y_m=tel.local_y_m,
        latitude=tel.latitude,
        longitude=tel.longitude,
        quality_flag=tel.sensor_quality,
        recommendation_en=analysis["recommendation_en"],
        recommendation_ar=analysis["recommendation_ar"],
        notes=req.notes,
    )
    db.add(sample)
    db.commit()

    return {
        "sample": _serialize_soil_sample(sample, zone),
        "analysis": analysis,
        "ack": ack.model_dump(mode="json"),
    }


def _serialize_soil_sample(s: SoilSample, zone: FarmZone | None = None) -> dict[str, Any]:
    return {
        "sample_id": s.sample_id,
        "robot_id": s.robot_id,
        "zone_id": s.zone_id,
        "zone_name_en": zone.name_en if zone else s.zone_id,
        "zone_name_ar": zone.name_ar if zone else s.zone_id,
        "timestamp": s.timestamp.isoformat(),
        "data_source": s.data_source,
        "operating_mode": s.operating_mode,
        "moisture_raw": s.moisture_raw,
        "moisture_calibrated": s.moisture_calibrated,
        "soil_temperature_c": s.soil_temperature_c,
        "air_temperature_c": s.air_temperature_c,
        "air_humidity_percent": s.air_humidity_percent,
        "ec_ms_cm": s.ec_ms_cm,
        "ph": s.ph,
        "npk_n_mg_kg": s.npk_n_mg_kg,
        "npk_p_mg_kg": s.npk_p_mg_kg,
        "npk_k_mg_kg": s.npk_k_mg_kg,
        "local_x_m": s.local_x_m,
        "local_y_m": s.local_y_m,
        "latitude": s.latitude,
        "longitude": s.longitude,
        "quality_flag": s.quality_flag,
        "recommendation_en": s.recommendation_en,
        "recommendation_ar": s.recommendation_ar,
        "notes": s.notes,
    }


@router.get("/soil/samples")
def list_soil_samples(
    zone_id: str | None = None,
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    zones = {z.id: z for z in db.query(FarmZone).all()}
    q = db.query(SoilSample)
    if zone_id:
        q = q.filter(SoilSample.zone_id == zone_id)
    rows = q.order_by(SoilSample.timestamp.desc()).limit(limit).all()
    return [_serialize_soil_sample(s, zones.get(s.zone_id)) for s in rows]


# ---------- Farm Digital Twin ----------

@router.get("/twin/state")
def digital_twin_state(db: Session = Depends(get_db)) -> dict[str, Any]:
    zones = list_zones(db)
    diag = robot_manager.active_adapter.get_diagnostics()
    status = robot_manager.active_adapter.get_status()
    tel = robot_manager.active_adapter.read_telemetry() if status.connected else None

    samples = db.query(SoilSample).order_by(SoilSample.timestamp.desc()).limit(25).all()
    inspections = db.query(PlantInspection).order_by(PlantInspection.timestamp.desc()).limit(25).all()
    treatments = db.query(TreatmentMission).order_by(TreatmentMission.created_at.desc()).limit(15).all()

    return {
        "farm_name_en": "Al Dhafra Pilot Farm — Liwa Sector",
        "farm_name_ar": "مزرعة الظفرة التجريبية — قطاع ليوا",
        "coordinate_system": {
            "width_m": 48.0,
            "height_m": 45.0,
            "origin_lat": 23.13335,
            "origin_lon": 53.77105,
            "localization_source": diag.get("localization_source", "unavailable"),
            "is_simulated_positioning": robot_manager.mode == "simulation",
        },
        "robot": {
            "robot_id": robot_manager.robot_id,
            "connected": status.connected,
            "operating_mode": robot_manager.mode,
            "emergency_stop": status.emergency_stop,
            "local_x_m": tel.local_x_m if tel else None,
            "local_y_m": tel.local_y_m if tel else None,
            "latitude": tel.latitude if tel else None,
            "longitude": tel.longitude if tel else None,
            "zone_id": tel.zone_id if tel else None,
            "heading_deg": diag.get("heading_deg", 0.0),
            "route_history": diag.get("route_history", []),
        },
        "zones": zones,
        "soil_markers": [
            {
                "sample_id": s.sample_id,
                "zone_id": s.zone_id,
                "local_x_m": s.local_x_m,
                "local_y_m": s.local_y_m,
                "moisture_calibrated": s.moisture_calibrated,
                "ec_ms_cm": s.ec_ms_cm,
                "quality_flag": s.quality_flag,
                "timestamp": s.timestamp.isoformat(),
            }
            for s in samples
        ],
        "plant_markers": [
            {
                "inspection_id": p.inspection_id,
                "zone_id": p.zone_id,
                "local_x_m": p.local_x_m,
                "local_y_m": p.local_y_m,
                "status_classification": p.status_classification,
                "confidence": p.confidence,
                "stress_score": p.stress_score,
                "summary_en": p.summary_en,
                "summary_ar": p.summary_ar,
                "timestamp": p.timestamp.isoformat(),
            }
            for p in inspections
        ],
        "treatment_markers": [
            {
                "mission_id": t.mission_id,
                "zone_id": t.zone_id,
                "target_x_m": t.target_x_m,
                "target_y_m": t.target_y_m,
                "status": t.status,
                "agent_type": t.agent_type,
                "water_volume_ml": t.water_volume_ml,
            }
            for t in treatments
        ],
    }


# ---------- Plant Health Intelligence ----------

@router.get("/plant-health/inspections")
def list_plant_inspections(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.query(PlantInspection).order_by(PlantInspection.timestamp.desc()).limit(limit).all()
    return [
        {
            "inspection_id": r.inspection_id,
            "robot_id": r.robot_id,
            "zone_id": r.zone_id,
            "timestamp": r.timestamp.isoformat(),
            "data_source": r.data_source,
            "status_classification": r.status_classification,
            "confidence": r.confidence,
            "stress_score": r.stress_score,
            "indicators": json.loads(r.indicators_json),
            "summary_en": r.summary_en,
            "summary_ar": r.summary_ar,
            "evidence": json.loads(r.evidence_json),
            "local_x_m": r.local_x_m,
            "local_y_m": r.local_y_m,
            "annotated_image_b64": r.annotated_image_b64,
        }
        for r in rows
    ]


def _store_plant_inspection(
    db: Session,
    image_bytes: bytes,
    zone_id: str,
    data_source: str,
) -> dict[str, Any]:
    zone = db.get(FarmZone, zone_id)
    result = analyze_plant_image(image_bytes)
    tel = robot_manager.active_adapter.read_telemetry()

    x_m = tel.local_x_m if (tel and tel.local_x_m is not None) else (zone.center_x_m if zone else 12.0)
    y_m = tel.local_y_m if (tel and tel.local_y_m is not None) else (zone.center_y_m if zone else 12.0)
    lat = tel.latitude if (tel and tel.latitude is not None) else (zone.center_lat if zone else 23.1332)
    lon = tel.longitude if (tel and tel.longitude is not None) else (zone.center_lon if zone else 53.7712)

    insp = PlantInspection(
        inspection_id=f"INS-{_utcnow().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}",
        robot_id=robot_manager.robot_id,
        zone_id=zone_id,
        timestamp=_utcnow(),
        data_source=data_source,
        status_classification=result["status_classification"],
        confidence=result["confidence"],
        stress_score=result["stress_score"],
        indicators_json=json.dumps(result["indicators"]),
        summary_en=result["summary_en"],
        summary_ar=result["summary_ar"],
        evidence_json=json.dumps(result["evidence"]),
        local_x_m=x_m,
        local_y_m=y_m,
        latitude=lat,
        longitude=lon,
        annotated_image_b64=result["annotated_image_b64"],
    )
    db.add(insp)
    db.commit()

    robot_manager.record_event(
        db=db,
        severity="WARNING" if result["stress_score"] >= 20 else "INFO",
        event_type="PLANT_INSPECTION",
        message_en=f"Plant inspection {insp.inspection_id} in {zone_id}: {insp.status_classification} (confidence {int(insp.confidence * 100)}%).",
        message_ar=f"فحص النبات {insp.inspection_id} في {zone_id}: {insp.status_classification}.",
        zone_id=zone_id,
        payload={"inspection_id": insp.inspection_id, "stress_score": insp.stress_score},
    )

    return {
        "inspection_id": insp.inspection_id,
        "zone_id": insp.zone_id,
        "timestamp": insp.timestamp.isoformat(),
        "data_source": insp.data_source,
        "status_classification": insp.status_classification,
        "confidence": insp.confidence,
        "stress_score": insp.stress_score,
        "indicators": result["indicators"],
        "summary_en": insp.summary_en,
        "summary_ar": insp.summary_ar,
        "evidence": result["evidence"],
        "local_x_m": insp.local_x_m,
        "local_y_m": insp.local_y_m,
        "annotated_image_b64": insp.annotated_image_b64,
    }


@operator_router.post("/plant-health/analyze")
def analyze_uploaded_plant_image(
    file: UploadFile = File(...),
    zone_id: str = Form(default="zone-a"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = file.file.read(MAX_UPLOAD_IMAGE_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(data) > MAX_UPLOAD_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded image exceeds 10 MB limit.")
    return _store_plant_inspection(db, data, zone_id=zone_id, data_source="manual_upload")


@operator_router.post("/plant-health/capture")
def capture_and_analyze_plant(
    zone_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if zone_id and robot_manager.mode == "simulation":
        robot_manager.simulator.navigate_to_zone(zone_id)
    frame = robot_manager.active_adapter.capture_camera_frame_jpeg()
    if frame is None:
        raise HTTPException(
            status_code=503,
            detail="Cannot capture plant snapshot: robot camera is offline.",
        )
    tel = robot_manager.active_adapter.read_telemetry()
    effective_zone = zone_id or (tel.zone_id if tel and tel.zone_id else "zone-a")
    source = "simulated" if robot_manager.mode == "simulation" else "physical_sensor"
    return _store_plant_inspection(db, frame, zone_id=effective_zone, data_source=source)


# ---------- Intelligent Irrigation ----------

class IrrigationApproveRequest(BaseModel):
    zone_id: str
    approved_volume_liters: float | None = Field(default=None, gt=0, le=150)
    approved_by: str = Field(default="Farmer Operator")
    ttl_minutes: int = Field(default=10, ge=1, le=60)


@router.get("/irrigation/calculate/{zone_id}")
def calculate_zone_irrigation(zone_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    zone = db.get(FarmZone, zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail=f"Zone '{zone_id}' not found.")

    moisture, ec, data_source = _zone_latest_moisture(db, zone)
    latest_tel = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.operating_mode == robot_manager.mode)
        .order_by(TelemetryRecord.timestamp.desc())
        .first()
    )
    quality = latest_tel.sensor_quality if latest_tel else ("GOOD" if moisture is not None else "UNAVAILABLE")
    plan = calculate_irrigation_plan(
        zone=zone,
        moisture_percent=moisture,
        air_temp_c=latest_tel.air_temperature_c if latest_tel else None,
        air_humidity_percent=latest_tel.air_humidity_percent if latest_tel else None,
        ec_ms_cm=ec,
        sensor_quality=quality,
    )
    plan["data_source"] = data_source
    return plan


@operator_router.post("/irrigation/approve")
def approve_irrigation(req: IrrigationApproveRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    plan = calculate_zone_irrigation(req.zone_id, db)
    if not plan["safety_checks"]["sensor_valid"]:
        raise HTTPException(status_code=409, detail="Cannot approve irrigation while soil moisture sensor is unavailable or faulted.")

    volume_l = req.approved_volume_liters if req.approved_volume_liters is not None else plan["recommended_volume_liters"]
    if volume_l <= 0:
        raise HTTPException(status_code=400, detail="Approved volume must be > 0 L.")
    if volume_l > settings.max_pump_volume_liters:
        raise HTTPException(
            status_code=422,
            detail=f"Requested volume {volume_l} L exceeds safety cap ({settings.max_pump_volume_liters} L).",
        )

    zone = db.get(FarmZone, req.zone_id)
    flow_lps = max(0.05, (zone.pump_flow_lpm if zone else 18.0) / 60.0)
    duration_s = min(settings.max_pump_runtime_seconds, max(5, int(round(volume_l / flow_lps))))

    now = _utcnow()
    approval = IrrigationApproval(
        approval_id=f"APR-{now.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}",
        zone_id=req.zone_id,
        robot_id=robot_manager.robot_id,
        status="APPROVED",
        recommended_volume_l=plan["recommended_volume_liters"],
        approved_volume_l=round(volume_l, 1),
        estimated_duration_s=duration_s,
        calculation_json=json.dumps(plan),
        approved_by=req.approved_by,
        approved_at=now,
        expires_at=now + timedelta(minutes=req.ttl_minutes),
    )
    db.add(approval)
    db.commit()

    robot_manager.record_event(
        db=db,
        severity="INFO",
        event_type="IRRIGATION_APPROVED",
        message_en=f"Approved {approval.approved_volume_l} L irrigation for {req.zone_id} (approval {approval.approval_id}).",
        message_ar=f"تمت الموافقة على ري {approval.approved_volume_l} لتر في {req.zone_id}.",
        zone_id=req.zone_id,
        payload={"approval_id": approval.approval_id, "volume_l": approval.approved_volume_l},
    )

    return _serialize_approval(approval)


@operator_router.post("/irrigation/execute/{approval_id}")
def execute_approved_irrigation(approval_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    approval = (
        db.query(IrrigationApproval)
        .filter(IrrigationApproval.approval_id == approval_id)
        .first()
    )
    if not approval:
        raise HTTPException(status_code=404, detail=f"Approval '{approval_id}' not found.")

    # Ensure fresh telemetry in active mode before PUMP_ON safety check
    robot_manager.poll_telemetry(db)

    now = _utcnow()
    cmd = CommandMessage(
        command_id=f"cmd-{uuid.uuid4().hex[:16]}",
        robot_id=robot_manager.robot_id,
        issued_at=now,
        expires_at=now + timedelta(seconds=20),
        action="PUMP_ON",
        parameters={
            "zone_id": approval.zone_id,
            "duration_seconds": approval.estimated_duration_s,
            "max_volume_liters": approval.approved_volume_l,
        },
        approval_id=approval.approval_id,
    )
    ack = robot_manager.dispatch_command(db, cmd)

    approval.executed_command_id = cmd.command_id
    if ack.status == "COMPLETED":
        approval.status = "COMPLETED"
        approval.measured_volume_l = float((ack.result or {}).get("delivered_liters", approval.approved_volume_l))
        approval.completed_at = _utcnow()
    elif ack.status == "ACCEPTED":
        approval.status = "EXECUTING"
    elif ack.status == "EXPIRED":
        approval.status = "EXPIRED"
    else:
        approval.status = "REJECTED"
    db.commit()

    return {
        "approval": _serialize_approval(approval),
        "ack": ack.model_dump(mode="json"),
    }


def _serialize_approval(a: IrrigationApproval) -> dict[str, Any]:
    return {
        "approval_id": a.approval_id,
        "zone_id": a.zone_id,
        "robot_id": a.robot_id,
        "status": a.status,
        "recommended_volume_l": a.recommended_volume_l,
        "approved_volume_l": a.approved_volume_l,
        "estimated_duration_s": a.estimated_duration_s,
        "measured_volume_l": a.measured_volume_l,
        "approved_by": a.approved_by,
        "approved_at": a.approved_at.isoformat() if a.approved_at else None,
        "expires_at": a.expires_at.isoformat(),
        "executed_command_id": a.executed_command_id,
        "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        "created_at": a.created_at.isoformat(),
    }


@router.get("/irrigation/history")
def irrigation_history(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.query(IrrigationApproval).order_by(IrrigationApproval.created_at.desc()).limit(limit).all()
    return [_serialize_approval(a) for a in rows]


# ---------- Crop Suitability Intelligence ----------

@router.get("/crops/suitability")
def crop_suitability(
    zone_id: str | None = Query(default="zone-a"),
    moisture_percent: float | None = Query(default=None),
    air_temp_c: float | None = Query(default=None),
    ec_ms_cm: float | None = Query(default=None),
    ph: float | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    zone = db.get(FarmZone, zone_id) if zone_id else None
    z_moisture, z_ec, _ = _zone_latest_moisture(db, zone) if zone else (None, None, "unavailable")
    latest_tel = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.operating_mode == robot_manager.mode)
        .order_by(TelemetryRecord.timestamp.desc())
        .first()
    )
    return evaluate_crop_suitability(
        moisture_percent=moisture_percent if moisture_percent is not None else z_moisture,
        air_temp_c=air_temp_c if air_temp_c is not None else (latest_tel.air_temperature_c if latest_tel else 34.5),
        ec_ms_cm=ec_ms_cm if ec_ms_cm is not None else z_ec,
        ph=ph if ph is not None else (latest_tel.ph if latest_tel else None),
        zone_id=zone_id,
    )


# ---------- Precision Treatment Missions (Plain Water Only) ----------

class TreatmentMissionCreate(BaseModel):
    inspection_id: str | None = None
    zone_id: str
    target_x_m: float
    target_y_m: float
    water_volume_ml: float = Field(default=250.0, ge=50.0, le=1000.0)
    notes: str | None = None


class TreatmentApproveRequest(BaseModel):
    approved_by: str = Field(default="Farmer Operator")


@router.get("/treatments/missions")
def list_treatment_missions(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.query(TreatmentMission).order_by(TreatmentMission.created_at.desc()).limit(30).all()
    return [
        {
            "mission_id": r.mission_id,
            "inspection_id": r.inspection_id,
            "zone_id": r.zone_id,
            "robot_id": r.robot_id,
            "target_x_m": r.target_x_m,
            "target_y_m": r.target_y_m,
            "agent_type": r.agent_type,
            "water_volume_ml": r.water_volume_ml,
            "status": r.status,
            "approval_id": r.approval_id,
            "approved_by": r.approved_by,
            "notes": r.notes,
            "created_at": r.created_at.isoformat(),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in rows
    ]


@operator_router.post("/treatments/missions")
def create_treatment_mission(req: TreatmentMissionCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    mission = TreatmentMission(
        mission_id=f"TRT-{_utcnow().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}",
        inspection_id=req.inspection_id,
        zone_id=req.zone_id,
        robot_id=robot_manager.robot_id,
        target_x_m=req.target_x_m,
        target_y_m=req.target_y_m,
        agent_type="plain_water_only",
        water_volume_ml=req.water_volume_ml,
        status="PENDING_APPROVAL",
        notes=req.notes or "Targeted plain-water-only demonstration mission (no chemical pesticides).",
    )
    db.add(mission)
    db.commit()
    return {
        "mission_id": mission.mission_id,
        "agent_type": mission.agent_type,
        "status": mission.status,
        "water_volume_ml": mission.water_volume_ml,
        "safety_policy": "Plain water demonstration only. TerraNexus AI never recommends chemical pesticides or dosages.",
    }


@operator_router.post("/treatments/missions/{mission_id}/approve-execute")
def approve_and_execute_treatment(
    mission_id: str,
    req: TreatmentApproveRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    mission = db.query(TreatmentMission).filter(TreatmentMission.mission_id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Treatment mission not found.")
    if robot_manager.active_adapter.get_status().emergency_stop:
        raise HTTPException(status_code=409, detail="Blocked by active emergency stop interlock.")

    # Use SET_SERVO (aim nozzle at target) + bounded plain-water PUMP_ON through safety gateway
    now = _utcnow()
    mission.approval_id = f"TRT-APR-{uuid.uuid4().hex[:8].upper()}"
    mission.approved_by = req.approved_by

    zone = db.query(FarmZone).filter(FarmZone.id == mission.zone_id).first()
    flow_lpm = zone.pump_flow_lpm if zone and zone.pump_flow_lpm > 0 else 18.0
    volume_liters = round(mission.water_volume_ml / 1000.0, 3)
    duration_seconds = max(1.0, min(float(settings.max_pump_runtime_seconds), round((volume_liters / flow_lpm) * 60.0, 1)))

    # Register bounded plain-water approval so RobotManager safety gateway enforces freshness/limits
    pump_approval = IrrigationApproval(
        approval_id=mission.approval_id,
        zone_id=mission.zone_id,
        robot_id=robot_manager.robot_id,
        recommended_volume_l=volume_liters,
        approved_volume_l=volume_liters,
        estimated_duration_s=int(round(duration_seconds)),
        status="APPROVED",
        approved_by=req.approved_by,
        approved_at=now,
        expires_at=now + timedelta(minutes=5),
        calculation_json=json.dumps({"agent_type": "plain_water_only", "mission_id": mission.mission_id}),
    )
    db.add(pump_approval)
    db.commit()

    servo_cmd = CommandMessage(
        command_id=f"cmd-{uuid.uuid4().hex[:16]}",
        robot_id=robot_manager.robot_id,
        issued_at=now,
        expires_at=now + timedelta(seconds=15),
        action="SET_SERVO",
        parameters={
            "channel": "nozzle",
            "angle_deg": 45.0,
            "target_x_m": mission.target_x_m,
            "target_y_m": mission.target_y_m,
            "water_volume_ml": mission.water_volume_ml,
            "agent_type": "plain_water_only",
        },
        approval_id=mission.approval_id,
    )
    servo_ack = robot_manager.dispatch_command(db, servo_cmd)

    if servo_ack.status == "COMPLETED":
        if robot_manager.mode == "simulation":
            robot_manager.poll_telemetry(db)
        pump_cmd = CommandMessage(
            command_id=f"cmd-{uuid.uuid4().hex[:16]}",
            robot_id=robot_manager.robot_id,
            issued_at=now,
            expires_at=now + timedelta(seconds=15),
            action="PUMP_ON",
            parameters={
                "zone_id": mission.zone_id,
                "duration_seconds": duration_seconds,
                "volume_liters": volume_liters,
                "max_volume_liters": volume_liters,
                "target_x_m": mission.target_x_m,
                "target_y_m": mission.target_y_m,
                "agent_type": "plain_water_only",
            },
            approval_id=mission.approval_id,
        )
        ack = robot_manager.dispatch_command(db, pump_cmd)
    else:
        ack = servo_ack

    if ack.status == "COMPLETED":
        mission.status = "COMPLETED"
        mission.completed_at = _utcnow()
        pump_approval.status = "COMPLETED"
        pump_approval.completed_at = _utcnow()
        pump_approval.measured_volume_l = volume_liters
        pump_approval.executed_command_id = ack.command_id
    elif ack.status == "ACCEPTED":
        mission.status = "EXECUTING"
        pump_approval.status = "EXECUTING"
        pump_approval.executed_command_id = ack.command_id
    else:
        mission.status = "FAILED"
    db.commit()

    robot_manager.record_event(
        db=db,
        severity="INFO" if mission.status == "COMPLETED" else "WARNING",
        event_type="PRECISION_TREATMENT",
        message_en=f"Plain-water precision mission {mission.mission_id} ({mission.water_volume_ml} mL) in {mission.zone_id}: {mission.status}.",
        message_ar=f"مهمة الرش الموضعي بالماء النقي {mission.mission_id} ({mission.water_volume_ml} مل) في {mission.zone_id}: {mission.status}.",
        zone_id=mission.zone_id,
    )
    return {"mission_id": mission.mission_id, "status": mission.status, "ack": ack.model_dump(mode="json")}


# ---------- Agricultural AI Assistant ----------

class AssistantQueryRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)
    language: str | None = Field(default=None)
    zone_id: str | None = None


@router.post("/assistant/query")
def assistant_query(req: AssistantQueryRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    return run_assistant_query(
        db=db,
        manager=robot_manager,
        message=req.message,
        language=req.language,
        zone_id=req.zone_id,
    )


# ---------- Business Intelligence & Reports ----------

@router.get("/analytics/business")
def business_intelligence(
    water_cost_aed_per_m3: float = Query(default=7.8, ge=0.1, le=50.0),
    baseline_daily_liters: float = Query(default=420.0, ge=10.0, le=10000.0),
    hypothetical_savings_pct: float = Query(default=20.0, ge=0.0, le=60.0),
    hardware_capex_aed: float = Query(default=4800.0, ge=100.0, le=200000.0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    approvals = db.query(IrrigationApproval).all()
    completed_irrig = [a for a in approvals if a.status == "COMPLETED"]
    samples = db.query(SoilSample).all()
    inspections = db.query(PlantInspection).all()
    commands = db.query(CommandAudit).all()

    measured_water_l = round(sum(a.measured_volume_l or 0.0 for a in completed_irrig), 2)
    expected_water_l = round(sum(a.approved_volume_l for a in completed_irrig), 2)
    completed_cmds = sum(1 for c in commands if c.ack_status == "COMPLETED")
    completion_rate = round((completed_cmds / len(commands)) * 100.0, 1) if commands else 100.0

    # Clearly labeled hypothetical financial projection (NOT measured field savings)
    annual_saved_m3 = round((baseline_daily_liters * 365.0 / 1000.0) * (hypothetical_savings_pct / 100.0), 1)
    annual_water_cost_saved_aed = round(annual_saved_m3 * water_cost_aed_per_m3, 1)
    labor_hours_saved_yr = 180.0
    labor_saved_aed = round(labor_hours_saved_yr * 25.0, 1)
    total_annual_benefit_aed = round(annual_water_cost_saved_aed + labor_saved_aed, 1)
    payback_months = round((hardware_capex_aed / max(1.0, total_annual_benefit_aed)) * 12.0, 1)

    uno_readings_count = db.query(UnoSensorReading).count()
    uno_live_st = uno_gateway.get_status()

    return {
        "measured_outcomes": {
            "label": "Measured from platform logs (active session / database)",
            "total_water_delivered_liters": measured_water_l,
            "total_water_expected_liters": expected_water_l,
            "soil_samples_collected": len(samples),
            "uno_hardware_readings_logged": uno_readings_count,
            "uno_live_connected": bool(uno_live_st.get("connected")),
            "uno_port": uno_live_st.get("port"),
            "plant_inspections_completed": len(inspections),
            "irrigation_missions_completed": len(completed_irrig),
            "command_completion_rate_pct": completion_rate,
        },
        "hypothetical_projections": {
            "label": "Hypothetical scenario — NOT validated field savings",
            "assumptions": {
                "water_cost_aed_per_m3": water_cost_aed_per_m3,
                "baseline_daily_liters": baseline_daily_liters,
                "hypothetical_savings_pct": hypothetical_savings_pct,
                "hardware_capex_aed": hardware_capex_aed,
                "labor_rate_aed_per_hour": 25.0,
            },
            "projected_annual_water_saved_m3": annual_saved_m3,
            "projected_annual_water_savings_aed": annual_water_cost_saved_aed,
            "projected_annual_labor_savings_aed": labor_saved_aed,
            "projected_total_annual_benefit_aed": total_annual_benefit_aed,
            "estimated_payback_months": payback_months,
        },
    }


@router.get("/missions/events")
def mission_events(
    limit: int = Query(default=40, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.query(MissionEvent).order_by(MissionEvent.timestamp.desc()).limit(limit).all()
    return [
        {
            "event_id": r.event_id,
            "robot_id": r.robot_id,
            "zone_id": r.zone_id,
            "severity": r.severity,
            "event_type": r.event_type,
            "message_en": r.message_en,
            "message_ar": r.message_ar,
            "payload": json.loads(r.payload_json),
            "timestamp": r.timestamp.isoformat(),
        }
        for r in rows
    ]


@router.get("/reports/export")
def export_farm_report(
    format: str = Query(default="json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
) -> Response:
    samples = list_soil_samples(limit=100, db=db)
    irrigations = irrigation_history(limit=100, db=db)
    events = mission_events(limit=100, db=db)

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "sample_id", "timestamp", "zone_id", "data_source", "operating_mode",
            "moisture_raw", "moisture_calibrated", "soil_temperature_c", "ec_ms_cm", "ph", "quality_flag",
        ])
        for s in samples:
            writer.writerow([
                s["sample_id"], s["timestamp"], s["zone_id"], s["data_source"], s["operating_mode"],
                s["moisture_raw"], s["moisture_calibrated"], s["soil_temperature_c"], s["ec_ms_cm"], s["ph"], s["quality_flag"],
            ])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=terranexus-farm-report.csv"},
        )

    payload = {
        "generated_at": _utcnow().isoformat(),
        "platform": "TerraNexus AI",
        "operating_mode": robot_manager.mode,
        "soil_samples": samples,
        "irrigation_history": irrigations,
        "mission_events": events,
    }
    return Response(
        content=json.dumps(payload, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=terranexus-farm-report.json"},
    )


# ---------- Hardware Integration Wizard ----------

class HardwareActuatorTestRequest(BaseModel):
    actuator: str = Field(..., pattern="^(motor|servo|pump|stop_all)$")
    linear: float = Field(default=0.0, ge=-0.45, le=0.45)
    angular: float = Field(default=0.0, ge=-0.45, le=0.45)
    channel: str = Field(default="arm", pattern="^(arm|scoop|aux)$")
    angle_deg: float = Field(default=90.0, ge=15.0, le=165.0)
    duration_seconds: int = Field(default=3, ge=1, le=10)
    max_volume_liters: float = Field(default=0.5, gt=0.0, le=2.0)


@router.get("/hardware-setup/status")
def hardware_setup_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    now = _utcnow()
    active = _active_actuator_test["actuator"]
    exp = _active_actuator_test["expires_at"]
    if active and exp and exp <= now:
        _active_actuator_test["actuator"] = None
        _active_actuator_test["expires_at"] = None
        active = None

    status = robot_manager.active_adapter.get_status().model_dump(mode="json")
    latest = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.operating_mode == robot_manager.mode)
        .order_by(TelemetryRecord.timestamp.desc())
        .first()
    )
    cal = (
        db.query(SensorCalibration)
        .filter(SensorCalibration.robot_id == robot_manager.robot_id)
        .order_by(SensorCalibration.id.desc())
        .first()
    )
    return {
        "operating_mode": robot_manager.mode,
        "robot_status": status,
        "active_actuator_interlock": active,
        "camera_frame_available": (
            robot_manager.mode == "simulation" or robot_manager.physical.latest_camera_jpeg is not None
        ),
        "latest_telemetry": {
            "timestamp": latest.timestamp.isoformat() if latest else None,
            "soil_moisture_raw": latest.soil_moisture_raw if latest else None,
            "soil_moisture_percent": latest.soil_moisture_percent if latest else None,
            "air_temperature_c": latest.air_temperature_c if latest else None,
            "air_humidity_percent": latest.air_humidity_percent if latest else None,
            "obstacle_distance_cm": latest.obstacle_distance_cm if latest else None,
            "battery_percent": latest.battery_percent if latest else None,
            "emergency_stop_active": latest.emergency_stop if latest else False,
            "sensor_quality": latest.sensor_quality if latest else "UNAVAILABLE",
        },
        "calibration": {
            "dry_raw": cal.dry_raw if cal else 3100.0,
            "wet_raw": cal.wet_raw if cal else 1250.0,
        },
        "protocol_version": "1.0",
        "mqtt_topics": {
            "telemetry": f"{settings.mqtt_topic_prefix}/{robot_manager.robot_id}/telemetry",
            "commands": f"{settings.mqtt_topic_prefix}/{robot_manager.robot_id}/commands",
            "acks": f"{settings.mqtt_topic_prefix}/{robot_manager.robot_id}/acks",
            "events": f"{settings.mqtt_topic_prefix}/{robot_manager.robot_id}/events",
            "status": f"{settings.mqtt_topic_prefix}/{robot_manager.robot_id}/status",
        },
    }


def _wizard_command(
    action: CommandAction,
    parameters: dict[str, Any],
    approval_id: str | None = None,
) -> CommandMessage:
    now = _utcnow()
    return CommandMessage(
        command_id=f"wiz-{uuid.uuid4().hex[:10]}",
        robot_id=robot_manager.robot_id,
        action=action,
        parameters=parameters,
        issued_at=now,
        expires_at=now + timedelta(seconds=settings.command_default_ttl_seconds),
        approval_id=approval_id,
    )


@operator_router.post("/hardware-setup/actuator-test")
def hardware_actuator_test(
    req: HardwareActuatorTestRequest,
    user: AuthUser = Depends(require_operator),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Single-actuator interlocked lab test endpoint; blocks simultaneous motor/servo/pump tests."""
    now = _utcnow()
    if req.actuator == "stop_all":
        _active_actuator_test["actuator"] = None
        _active_actuator_test["expires_at"] = None
        stop_ack = robot_manager.dispatch_command(db, _wizard_command("STOP", {}))
        pump_ack = robot_manager.dispatch_command(db, _wizard_command("PUMP_OFF", {}))
        return {
            "interlock_cleared": True,
            "stop_ack": stop_ack.model_dump(mode="json"),
            "pump_off_ack": pump_ack.model_dump(mode="json"),
        }

    active = _active_actuator_test["actuator"]
    exp = _active_actuator_test["expires_at"]
    if active and exp and exp > now and active != req.actuator:
        raise HTTPException(
            status_code=409,
            detail=f"Unsafe simultaneous actuator test blocked: stop active '{active}' test before testing '{req.actuator}'.",
        )

    lock_seconds = req.duration_seconds if req.actuator == "pump" else 4
    _active_actuator_test["actuator"] = req.actuator
    _active_actuator_test["expires_at"] = now + timedelta(seconds=lock_seconds)

    if req.actuator == "motor":
        if req.linear < 0:
            direction = "reverse"
        elif req.linear > 0:
            direction = "forward"
        elif req.angular < 0:
            direction = "left"
        elif req.angular > 0:
            direction = "right"
        else:
            direction = "forward"
        speed = max(abs(req.linear), abs(req.angular), 0.1)
        ack = robot_manager.dispatch_command(
            db,
            _wizard_command(
                "MOVE",
                {
                    "direction": direction,
                    "speed": speed,
                    "linear": req.linear,
                    "angular": req.angular,
                    "timed_demo": True,
                    "duration_ms": 1200,
                },
            ),
        )
        return {"actuator": "motor", "interlock_seconds": lock_seconds, "ack": ack.model_dump(mode="json")}

    if req.actuator == "servo":
        ack = robot_manager.dispatch_command(
            db,
            _wizard_command("SET_SERVO", {"channel": req.channel, "angle_deg": req.angle_deg}),
        )
        return {"actuator": "servo", "interlock_seconds": lock_seconds, "ack": ack.model_dump(mode="json")}

    # Bounded plain-water pump test (<= 10 s, <= 2.0 L) with recorded approval
    if robot_manager.mode == "simulation":
        robot_manager.poll_telemetry(db)
    approval = IrrigationApproval(
        approval_id=f"lab-test-{uuid.uuid4().hex[:8]}",
        zone_id="zone-a",
        robot_id=robot_manager.robot_id,
        status="APPROVED",
        recommended_volume_l=req.max_volume_liters,
        approved_volume_l=req.max_volume_liters,
        estimated_duration_s=req.duration_seconds,
        calculation_json=json.dumps({"source": "hardware_wizard_bounded_plain_water_test"}),
        approved_by=f"{user.username} (Hardware Wizard)",
        approved_at=now,
        expires_at=now + timedelta(minutes=2),
    )
    db.add(approval)
    db.commit()
    ack = robot_manager.dispatch_command(
        db,
        _wizard_command(
            "PUMP_ON",
            {
                "duration_seconds": req.duration_seconds,
                "max_volume_liters": req.max_volume_liters,
                "volume_liters": req.max_volume_liters,
                "agent_type": "plain_water_only",
            },
            approval_id=approval.approval_id,
        ),
    )
    approval.status = "COMPLETED" if ack.status in ("COMPLETED", "ACCEPTED") else "REJECTED"
    approval.completed_at = _utcnow()
    db.commit()
    return {
        "actuator": "pump",
        "approval_id": approval.approval_id,
        "interlock_seconds": lock_seconds,
        "ack": ack.model_dump(mode="json"),
    }
