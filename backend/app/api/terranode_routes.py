"""
TerraNode UNO, Real Tomato ONNX ML + CAM Vision, Multimodal Crop Health,
Environmental Intelligence, SciPy Multi-Zone Irrigation Optimizer,
Plant-Level Digital Twin, and Research & Validation API Routes.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.auth import AuthUser, require_authenticated_user, require_operator, require_robot_device
from app.core.database import get_db
from app.engines.environmental import analyze_environmental_series
from app.engines.irrigation_optimizer import optimize_multi_zone_allocation
from app.engines.multimodal import fuse_multimodal_crop_health
from app.engines.tomato_ml import tomato_classifier
from app.hal.manager import robot_manager
from app.hal.serial_gateway import list_serial_ports, uno_gateway
from app.models.db_models import (
    FarmZone,
    IrrigationApproval,
    IrrigationExperimentEntry,
    MissionEvent,
    PlantEntity,
    PlantInspection,
    SensorCalibration,
    TelemetryRecord,
    UnoSensorReading,
)


terranode_router = APIRouter(prefix="/api", dependencies=[Depends(require_authenticated_user)])
terranode_operator_router = APIRouter(prefix="/api", dependencies=[Depends(require_operator)])
terranode_device_router = APIRouter(prefix="/api", dependencies=[Depends(require_robot_device)])

MAX_IMAGE_BYTES = 10 * 1024 * 1024


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ===================== 1. ARDUINO UNO USB SERIAL GATEWAY =====================

class SerialConnectRequest(BaseModel):
    port: str = Field(default="auto", max_length=64)
    baudrate: int = Field(default=115200, ge=9600, le=250000)
    zone_id: str = Field(default="zone-b", max_length=32)
    plant_id: str = Field(default="T-01", max_length=32)


class SerialCalibrateRequest(BaseModel):
    dry_raw: int = Field(..., ge=0, le=1023)
    wet_raw: int = Field(..., ge=0, le=1023)
    send_to_uno: bool = True


class SerialCommandRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=36)


class SerialIngestRequest(BaseModel):
    raw_line: str = Field(..., min_length=2, max_length=2048)


@terranode_router.get("/serial/ports")
def get_serial_ports() -> dict[str, Any]:
    ports = list_serial_ports()
    return {
        "ports": ports,
        "count": len(ports),
        "note": "Close Arduino IDE Serial Monitor before connecting so TerraNexus can own the COM port.",
    }


@terranode_router.get("/serial/status")
def get_serial_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    st = uno_gateway.get_status()
    if not st["calibration"]["calibrated"]:
        cal = (
            db.query(SensorCalibration)
            .filter(SensorCalibration.robot_id == "terranode-uno-01")
            .order_by(SensorCalibration.id.desc())
            .first()
        )
        if cal and cal.dry_raw != cal.wet_raw:
            uno_gateway.set_software_calibration(
                dry_raw=int(cal.dry_raw),
                wet_raw=int(cal.wet_raw),
                send_to_uno=False,
            )
            st = uno_gateway.get_status()
    return st


@terranode_operator_router.post("/serial/connect")
def connect_serial(req: SerialConnectRequest) -> dict[str, Any]:
    try:
        return uno_gateway.connect(
            port=req.port,
            baudrate=req.baudrate,
            zone_id=req.zone_id,
            plant_id=req.plant_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@terranode_operator_router.post("/serial/disconnect")
def disconnect_serial() -> dict[str, Any]:
    return uno_gateway.disconnect()


@terranode_operator_router.post("/serial/replay/load")
def load_recorded_com6_replay() -> dict[str, Any]:
    try:
        return uno_gateway.load_recorded_evidence()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load recorded COM6 evidence: {exc}") from exc


@terranode_operator_router.post("/serial/replay/clear")
def clear_recorded_com6_replay() -> dict[str, Any]:
    return uno_gateway.clear_recorded_evidence()


class ReliabilityRecordingRequest(BaseModel):
    label: str = Field(default="COM6 30-Min Reliability Run", max_length=120)
    duration_minutes: int = Field(default=30, ge=1, le=120)


@terranode_operator_router.post("/serial/recording/start")
def start_reliability_recording(req: ReliabilityRecordingRequest) -> dict[str, Any]:
    return uno_gateway.start_recording(label=req.label, duration_minutes=req.duration_minutes)


@terranode_operator_router.post("/serial/recording/stop")
def stop_reliability_recording() -> dict[str, Any]:
    return uno_gateway.stop_recording()


@terranode_router.get("/serial/recording/status")
def get_reliability_recording_status() -> dict[str, Any]:
    return uno_gateway.get_recording_status()


@terranode_router.get("/serial/recording/export")
def export_reliability_recording(format: str = Query(default="json", pattern="^(json|csv)$")):
    if format == "csv":
        csv_text = uno_gateway.export_recording_csv()
        return PlainTextResponse(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="terranode_reliability_recording.csv"'},
        )
    return uno_gateway.export_recording_json()


@terranode_operator_router.post("/serial/calibration/verify-eeprom")
def verify_uno_eeprom_calibration() -> dict[str, Any]:
    return uno_gateway.verify_eeprom_calibration()


@terranode_operator_router.post("/serial/calibrate")
def calibrate_uno_moisture(req: SerialCalibrateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        res = uno_gateway.set_software_calibration(
            dry_raw=req.dry_raw,
            wet_raw=req.wet_raw,
            send_to_uno=req.send_to_uno,
        )
        db.add(
            SensorCalibration(
                robot_id="terranode-uno-01",
                dry_raw=float(req.dry_raw),
                wet_raw=float(req.wet_raw),
                offset=0.0,
                scale=1.0,
                calibrated_by="TerraNode UNO Operator",
            )
        )
        db.commit()
        # Immediately recompute live percentage on latest_reading if present
        with uno_gateway._lock:
            latest = uno_gateway._state.latest_reading
            if latest and isinstance(latest.get("soil_moisture_raw"), int):
                raw = latest["soil_moisture_raw"]
                pct = ((req.dry_raw - raw) / float(req.dry_raw - req.wet_raw)) * 100.0
                latest["soil_moisture_percent"] = round(max(0.0, min(100.0, pct)), 1)
                latest["soil_moisture_calibrated"] = True
                if latest.get("sensor_quality") == "UNCALIBRATED":
                    latest["sensor_quality"] = "OK"
        return res
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@terranode_operator_router.post("/serial/command")
def send_serial_command(req: SerialCommandRequest) -> dict[str, Any]:
    allowed_prefixes = ("PING", "CAL_DRY", "CAL_WET", "CAL_RESET", "RELAY_OFF", "RELAY_ON:")
    cmd = req.command.strip()
    if not cmd.startswith(allowed_prefixes):
        raise HTTPException(status_code=422, detail=f"Unsupported Uno command: {cmd}")
    try:
        return uno_gateway.send_command(cmd)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@terranode_operator_router.post("/serial/ingest")
@terranode_device_router.post("/serial/device-ingest")
def ingest_serial_line(req: SerialIngestRequest) -> dict[str, Any]:
    rec = uno_gateway.ingest_raw_line(req.raw_line, persist=True)
    if rec is None:
        return {"ingested": False, "status": uno_gateway.get_status()}
    return {"ingested": True, "reading": rec}


@terranode_router.get("/serial/readings")
def get_serial_readings(
    limit: int = Query(default=60, ge=1, le=500),
    zone_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(UnoSensorReading)
    if zone_id:
        q = q.filter(UnoSensorReading.zone_id == zone_id)
    rows = q.order_by(UnoSensorReading.timestamp.desc()).limit(limit).all()
    rows.reverse()
    items = [
        {
            "id": r.id,
            "device_id": r.device_id,
            "zone_id": r.zone_id,
            "plant_id": r.plant_id,
            "sequence_id": r.sequence_id,
            "uptime_ms": r.uptime_ms,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            "data_source": r.data_source,
            "soil_moisture_raw": r.soil_moisture_raw,
            "soil_moisture_percent": r.soil_moisture_percent,
            "air_temperature_c": r.air_temperature_c,
            "air_humidity_percent": r.air_humidity_percent,
            "air_vpd_kpa": r.air_vpd_kpa,
            "light_raw": r.light_raw,
            "water_level_raw": r.water_level_raw,
            "sensor_quality": r.sensor_quality,
        }
        for r in rows
    ]
    return {
        "data_source": "real_hardware_uno_usb",
        "count": len(items),
        "readings": items,
        "intelligence": analyze_environmental_series(items),
    }


# ===================== 2. ENVIRONMENTAL INTELLIGENCE =====================

@terranode_router.get("/environment/intelligence")
def get_environmental_intelligence(
    zone_id: str = Query(default="zone-b"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    # Prefer real Arduino Uno USB readings if present (strict real vs simulated isolation)
    uno_rows = (
        db.query(UnoSensorReading)
        .filter(UnoSensorReading.zone_id == zone_id)
        .order_by(UnoSensorReading.timestamp.desc())
        .limit(60)
        .all()
    )
    if uno_rows:
        uno_rows.reverse()
        series = [
            {
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "data_source": "real_hardware_uno_usb",
                "soil_moisture_raw": r.soil_moisture_raw,
                "soil_moisture_percent": r.soil_moisture_percent,
                "air_temperature_c": r.air_temperature_c,
                "air_humidity_percent": r.air_humidity_percent,
                "air_vpd_kpa": r.air_vpd_kpa,
                "light_raw": r.light_raw,
                "sensor_quality": r.sensor_quality,
            }
            for r in uno_rows
        ]
        return {
            "zone_id": zone_id,
            "source_mode": "real_hardware_uno_usb",
            "is_simulated": False,
            **analyze_environmental_series(series),
        }

    # Explicit fallback to simulated mode ONLY if robot_manager is in simulation mode
    if robot_manager.mode == "simulation":
        tel_rows = (
            db.query(TelemetryRecord)
            .filter(TelemetryRecord.operating_mode == "simulation")
            .order_by(TelemetryRecord.timestamp.desc())
            .limit(40)
            .all()
        )
        tel_rows.reverse()
        series = [
            {
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "data_source": "simulated",
                "soil_moisture_raw": None,
                "soil_moisture_percent": r.soil_moisture_percent,
                "air_temperature_c": r.air_temp_c,
                "air_humidity_percent": r.air_humidity_percent,
                "air_vpd_kpa": None,
                "light_raw": None,
                "sensor_quality": "SIMULATED",
            }
            for r in tel_rows
        ]
        return {
            "zone_id": zone_id,
            "source_mode": "simulated_fallback",
            "is_simulated": True,
            **analyze_environmental_series(series, stale_threshold_s=120.0),
        }

    return {
        "zone_id": zone_id,
        "source_mode": "unavailable",
        "is_simulated": False,
        **analyze_environmental_series([]),
    }


# ===================== 3. REAL TOMATO CV/ML + MULTIMODAL FUSION =====================

@terranode_router.post("/vision/tomato-infer")
async def infer_tomato_leaf(
    file: UploadFile = File(...),
    plant_id: str = Form(default="T-01"),
    zone_id: str = Form(default="zone-b"),
    growth_stage: str = Form(default="fruiting"),
    capture_source: str = Form(default="upload"),
    db: Session = Depends(get_db),
    user: AuthUser = Depends(require_authenticated_user),
) -> dict[str, Any]:
    raw_bytes = await file.read(MAX_IMAGE_BYTES + 1)
    if not raw_bytes or len(raw_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image must be non-empty and under 10 MB.")

    try:
        ml_result = tomato_classifier.predict_bytes(raw_bytes, tomato_only=True)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Tomato ONNX inference failed: {exc}") from exc

    # Gather live Arduino Uno reading first; fallback to simulated zone state ONLY when in simulation
    uno_status = uno_gateway.get_status()
    latest_uno = uno_status.get("latest_reading")
    sensor_source = "unavailable"
    soil_pct = None
    soil_raw = None
    temp_c = None
    rh_pct = None
    light_raw = None

    if latest_uno and not uno_status.get("is_stale"):
        sensor_source = "real_hardware_uno_usb"
        soil_pct = latest_uno.get("soil_moisture_percent")
        soil_raw = latest_uno.get("soil_moisture_raw")
        temp_c = latest_uno.get("air_temperature_c")
        rh_pct = latest_uno.get("air_humidity_percent")
        light_raw = latest_uno.get("light_raw")
    else:
        latest_db_uno = (
            db.query(UnoSensorReading)
            .filter(UnoSensorReading.zone_id == zone_id)
            .order_by(UnoSensorReading.timestamp.desc())
            .first()
        )
        if latest_db_uno:
            sensor_source = "real_hardware_uno_usb_history"
            soil_pct = latest_db_uno.soil_moisture_percent
            soil_raw = latest_db_uno.soil_moisture_raw
            temp_c = latest_db_uno.air_temperature_c
            rh_pct = latest_db_uno.air_humidity_percent
            light_raw = latest_db_uno.light_raw
        elif robot_manager.mode == "simulation":
            sensor_source = "simulated"
            zstate = robot_manager.simulator.zone_state.get(zone_id) or {}
            soil_pct = float(zstate["moisture"]) if "moisture" in zstate else None
            temp_c = 28.5
            rh_pct = 54.0

    # Check latest irrigation approval in this zone
    last_irr = (
        db.query(IrrigationApproval)
        .filter(IrrigationApproval.zone_id == zone_id)
        .order_by(IrrigationApproval.created_at.desc())
        .first()
    )
    hours_since_irr = None
    if last_irr and last_irr.created_at:
        ts = last_irr.created_at.replace(tzinfo=timezone.utc) if last_irr.created_at.tzinfo is None else last_irr.created_at
        hours_since_irr = round(max(0.0, (_utcnow() - ts).total_seconds() / 3600.0), 1)

    multimodal = fuse_multimodal_crop_health(
        vision_result=ml_result,
        soil_moisture_percent=soil_pct,
        soil_moisture_raw=soil_raw,
        air_temperature_c=temp_c,
        air_humidity_percent=rh_pct,
        light_raw=light_raw,
        hours_since_irrigation=hours_since_irr,
        plant_id=plant_id,
        crop_type="tomato",
        growth_stage=growth_stage,
    )

    # Persist to PlantInspection + update PlantEntity + MissionEvent
    insp_id = f"insp-{uuid.uuid4().hex[:10]}"
    now = _utcnow()
    stress_score = (
        0.15 if "healthy" in ml_result["predicted_class"].lower() and not ml_result["uncertain_rejected"]
        else round(min(0.98, max(0.35, ml_result["confidence"])), 2)
    )
    insp = PlantInspection(
        inspection_id=insp_id,
        robot_id=f"terranode-{capture_source}",
        zone_id=zone_id,
        timestamp=now,
        data_source=f"onnx_cv_{capture_source}",
        status_classification=ml_result["predicted_class"],
        confidence=ml_result["confidence"],
        stress_score=stress_score,
        indicators_json=json.dumps({
            "plant_id": plant_id,
            "top_predictions": ml_result["top_predictions"],
            "uncertain_rejected": ml_result["uncertain_rejected"],
            "normalized_entropy": ml_result["normalized_entropy"],
            "sensor_source": sensor_source,
        }),
        summary_en=multimodal["recommendation_en"],
        summary_ar=multimodal["recommendation_ar"],
        evidence_json=json.dumps(multimodal),
        annotated_image_b64=ml_result.get("explainability_image_b64"),
        analysis_ms=ml_result["inference_ms"],
    )
    db.add(insp)

    plant = db.query(PlantEntity).filter(PlantEntity.plant_id == plant_id).first()
    if plant:
        plant.last_disease_class = ml_result["display_name_en"]
        plant.last_disease_confidence = ml_result["confidence"]
        plant.last_multimodal_status = multimodal["primary_assessment"]
        plant.last_inspection_at = now
        plant.updated_at = now

    db.add(
        MissionEvent(
            event_id=f"evt-{uuid.uuid4().hex[:10]}",
            robot_id="terranode-uno-01",
            zone_id=zone_id,
            severity="WARN" if multimodal["severity"] in ("medium", "high") else "INFO",
            event_type="TOMATO_VISION_MULTIMODAL",
            message_en=f"[{plant_id}] Suspected {ml_result['display_name_en']} ({ml_result['confidence']:.0%}) -> {multimodal['primary_assessment']}",
            message_ar=f"[{plant_id}] اشتباه {ml_result['display_name_ar']} ({ml_result['confidence']:.0%})",
            payload_json=json.dumps({"inspection_id": insp_id, "plant_id": plant_id, "by": user.username}),
            timestamp=now,
        )
    )
    db.commit()

    return {
        "inspection_id": insp_id,
        "plant_id": plant_id,
        "zone_id": zone_id,
        "capture_source": capture_source,
        "sensor_context": {
            "source": sensor_source,
            "soil_moisture_percent": soil_pct,
            "soil_moisture_raw": soil_raw,
            "air_temperature_c": temp_c,
            "air_humidity_percent": rh_pct,
            "light_raw": light_raw,
            "hours_since_irrigation": hours_since_irr,
        },
        "vision": ml_result,
        "multimodal": multimodal,
    }


@terranode_router.get("/vision/history")
def get_vision_history(
    plant_id: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = db.query(PlantInspection).order_by(PlantInspection.timestamp.desc()).limit(limit).all()
    items = []
    for r in rows:
        ind = json.loads(r.indicators_json) if r.indicators_json else {}
        ev = json.loads(r.evidence_json) if r.evidence_json else {}
        pid = ind.get("plant_id") or ev.get("plant_id")
        if plant_id and pid != plant_id:
            continue
        items.append(
            {
                "inspection_id": r.inspection_id,
                "plant_id": pid,
                "zone_id": r.zone_id,
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "data_source": r.data_source,
                "predicted_class": r.status_classification,
                "confidence": r.confidence,
                "analysis_ms": r.analysis_ms,
                "summary_en": r.summary_en,
                "summary_ar": r.summary_ar,
                "multimodal_status": ev.get("primary_assessment"),
                "annotated_image_b64": r.annotated_image_b64,
            }
        )
    return {"count": len(items), "inspections": items}


# ===================== 4. PLANT-LEVEL DIGITAL TWIN =====================

class PlantCreateRequest(BaseModel):
    plant_id: str = Field(..., min_length=2, max_length=32)
    label_en: str = Field(..., min_length=2, max_length=128)
    label_ar: str = Field(default="نبتة طماطم", max_length=128)
    crop_type: str = Field(default="tomato", max_length=48)
    growth_stage: str = Field(default="fruiting", max_length=32)
    zone_id: str = Field(default="zone-b", max_length=32)
    sensor_device_id: str | None = Field(default="terranode-uno-01", max_length=64)
    row_index: int = Field(default=1, ge=1, le=20)
    col_index: int = Field(default=1, ge=1, le=20)
    notes: str | None = None


class PlantUpdateRequest(BaseModel):
    zone_id: str | None = None
    growth_stage: str | None = None
    sensor_device_id: str | None = None
    notes: str | None = None


@terranode_router.get("/plants")
def list_plants(db: Session = Depends(get_db)) -> dict[str, Any]:
    plants = db.query(PlantEntity).order_by(PlantEntity.plant_id.asc()).all()
    uno_status = uno_gateway.get_status()
    return {
        "count": len(plants),
        "location_provenance_note": "Prototype plant grid locations are manually assigned (not GPS/RTK-measured coordinates).",
        "uno_connected": uno_status["connected"],
        "plants": [
            {
                "plant_id": p.plant_id,
                "label_en": p.label_en,
                "label_ar": p.label_ar,
                "crop_type": p.crop_type,
                "growth_stage": p.growth_stage,
                "zone_id": p.zone_id,
                "sensor_device_id": p.sensor_device_id,
                "location_source": p.location_source,
                "row_index": p.row_index,
                "col_index": p.col_index,
                "last_disease_class": p.last_disease_class,
                "last_disease_confidence": p.last_disease_confidence,
                "last_multimodal_status": p.last_multimodal_status,
                "last_inspection_at": p.last_inspection_at.isoformat() if p.last_inspection_at else None,
                "notes": p.notes,
            }
            for p in plants
        ],
    }


@terranode_operator_router.post("/plants")
def create_plant(req: PlantCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    existing = db.query(PlantEntity).filter(PlantEntity.plant_id == req.plant_id).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Plant {req.plant_id} already exists.")
    entity = PlantEntity(
        plant_id=req.plant_id.strip(),
        label_en=req.label_en.strip(),
        label_ar=req.label_ar.strip(),
        crop_type=req.crop_type,
        growth_stage=req.growth_stage,
        zone_id=req.zone_id,
        sensor_device_id=req.sensor_device_id,
        location_source="manual_prototype_assignment",
        row_index=req.row_index,
        col_index=req.col_index,
        notes=req.notes,
        updated_at=_utcnow(),
    )
    db.add(entity)
    db.commit()
    return {"created": True, "plant_id": entity.plant_id}


@terranode_operator_router.patch("/plants/{plant_id}")
def update_plant(plant_id: str, req: PlantUpdateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    entity = db.query(PlantEntity).filter(PlantEntity.plant_id == plant_id).first()
    if not entity:
        raise HTTPException(status_code=404, detail=f"Plant {plant_id} not found.")
    if req.zone_id is not None:
        entity.zone_id = req.zone_id
    if req.growth_stage is not None:
        entity.growth_stage = req.growth_stage
    if req.sensor_device_id is not None:
        entity.sensor_device_id = req.sensor_device_id
    if req.notes is not None:
        entity.notes = req.notes
    entity.updated_at = _utcnow()
    db.commit()
    return {"updated": True, "plant_id": entity.plant_id}


# ===================== 5. PREDICTIVE IRRIGATION & SCIPY OPTIMIZER =====================

class OptimizeIrrigationRequest(BaseModel):
    water_budget_liters: float = Field(default=350.0, ge=10.0, le=5000.0)
    horizon_hours: float = Field(default=12.0, ge=1.0, le=72.0)
    water_cost_aed_per_m3: float = Field(default=7.84, ge=0.0, le=100.0)
    energy_kwh_per_m3: float = Field(default=0.45, ge=0.0, le=10.0)
    electricity_aed_per_kwh: float = Field(default=0.305, ge=0.0, le=5.0)
    zone_b_growth_stage: str = Field(default="fruiting", max_length=24)


@terranode_router.post("/irrigation/optimize")
def run_irrigation_optimizer(
    req: OptimizeIrrigationRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    zones = db.query(FarmZone).order_by(FarmZone.id.asc()).all()
    uno_latest = uno_gateway.get_status().get("latest_reading")
    zone_inputs = []
    for z in zones:
        cur_m = 42.0
        if uno_latest and uno_latest.get("zone_id") == z.id and uno_latest.get("soil_moisture_percent") is not None:
            cur_m = float(uno_latest["soil_moisture_percent"])
        elif robot_manager.mode == "simulation":
            zs = robot_manager.simulator.zone_state.get(z.id)
            if zs:
                cur_m = float(zs["moisture"])
        stage = req.zone_b_growth_stage if z.id == "zone-b" else ("fruiting" if z.crop_type == "tomato" else "vegetative")
        zone_inputs.append(
            {
                "id": z.id,
                "name_en": z.name_en,
                "crop_type": z.crop_type,
                "area_m2": z.area_m2,
                "root_depth_m": z.root_depth_m,
                "target_moisture_min": z.target_moisture_min,
                "target_moisture_max": z.target_moisture_max,
                "pump_flow_lpm": z.pump_flow_lpm,
                "current_moisture_pct": cur_m,
                "growth_stage": stage,
                "vpd_kpa": uno_latest.get("air_vpd_kpa") if uno_latest else 1.25,
            }
        )
    return optimize_multi_zone_allocation(
        zones=zone_inputs,
        water_budget_liters=req.water_budget_liters,
        horizon_hours=req.horizon_hours,
        water_cost_aed_per_m3=req.water_cost_aed_per_m3,
        energy_kwh_per_m3=req.energy_kwh_per_m3,
        electricity_aed_per_kwh=req.electricity_aed_per_kwh,
    )


class IrrigationExperimentCreate(BaseModel):
    experiment_name: str = Field(default="Benchtop Tomato Trial", min_length=2, max_length=128)
    strategy: str = Field(..., pattern="^(fixed_schedule|soil_threshold|terranexus_guided)$")
    pot_or_zone_id: str = Field(default="Pot-A", min_length=1, max_length=32)
    water_applied_ml: float = Field(..., ge=0.0, le=50000.0)
    soil_adc_before: int | None = Field(default=None, ge=0, le=1023)
    soil_adc_after: int | None = Field(default=None, ge=0, le=1023)
    soil_moisture_pct_before: float | None = Field(default=None, ge=0.0, le=100.0)
    soil_moisture_pct_after: float | None = Field(default=None, ge=0.0, le=100.0)
    air_temperature_c: float | None = Field(default=None, ge=-20.0, le=80.0)
    air_humidity_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    air_vpd_kpa: float | None = Field(default=None, ge=0.0, le=15.0)
    notes: str | None = Field(default=None, max_length=500)


@terranode_operator_router.post("/experiments/irrigation")
def create_irrigation_experiment_entry(
    req: IrrigationExperimentCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    vpd = req.air_vpd_kpa
    if vpd is None and req.air_temperature_c is not None and req.air_humidity_percent is not None:
        import math
        svp = 0.6108 * math.exp((17.27 * req.air_temperature_c) / (req.air_temperature_c + 237.3))
        vpd = round(max(0.0, svp * (1.0 - req.air_humidity_percent / 100.0)), 3)
    row = IrrigationExperimentEntry(
        experiment_name=req.experiment_name.strip(),
        strategy=req.strategy,
        pot_or_zone_id=req.pot_or_zone_id.strip(),
        water_applied_ml=round(req.water_applied_ml, 1),
        soil_adc_before=req.soil_adc_before,
        soil_adc_after=req.soil_adc_after,
        soil_moisture_pct_before=req.soil_moisture_pct_before,
        soil_moisture_pct_after=req.soil_moisture_pct_after,
        air_temperature_c=req.air_temperature_c,
        air_humidity_percent=req.air_humidity_percent,
        air_vpd_kpa=vpd,
        notes=req.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"created": True, "id": row.id, "recorded_at": row.recorded_at.isoformat()}


@terranode_router.get("/experiments/irrigation")
def list_irrigation_experiment_entries(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.query(IrrigationExperimentEntry).order_by(IrrigationExperimentEntry.recorded_at.desc()).limit(250).all()
    entries = [
        {
            "id": r.id,
            "experiment_name": r.experiment_name,
            "strategy": r.strategy,
            "pot_or_zone_id": r.pot_or_zone_id,
            "water_applied_ml": r.water_applied_ml,
            "soil_adc_before": r.soil_adc_before,
            "soil_adc_after": r.soil_adc_after,
            "soil_moisture_pct_before": r.soil_moisture_pct_before,
            "soil_moisture_pct_after": r.soil_moisture_pct_after,
            "air_temperature_c": r.air_temperature_c,
            "air_humidity_percent": r.air_humidity_percent,
            "air_vpd_kpa": r.air_vpd_kpa,
            "notes": r.notes,
            "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
        }
        for r in rows
    ]
    by_strategy: dict[str, dict[str, Any]] = {}
    for st_key in ("fixed_schedule", "soil_threshold", "terranexus_guided"):
        st_rows = [e for e in entries if e["strategy"] == st_key]
        gains = [
            round(e["soil_moisture_pct_after"] - e["soil_moisture_pct_before"], 1)
            for e in st_rows
            if e["soil_moisture_pct_before"] is not None and e["soil_moisture_pct_after"] is not None
        ]
        by_strategy[st_key] = {
            "entries": len(st_rows),
            "total_water_ml": round(sum(e["water_applied_ml"] for e in st_rows), 1),
            "avg_moisture_gain_pct": round(sum(gains) / len(gains), 2) if gains else None,
        }
    return {
        "data_domain": "measured_physical_bench_experiments",
        "strictly_separate_from_simulation": True,
        "count": len(entries),
        "summary_by_strategy": by_strategy,
        "entries": entries,
        "disclaimer": (
            "Contains only genuine user-measured physical water applications (mL). "
            "No simulated water savings are mixed into this table."
        ),
    }


@terranode_router.get("/experiments/irrigation/export")
def export_irrigation_experiments(format: str = Query(default="csv", pattern="^(csv|json)$"), db: Session = Depends(get_db)):
    data = list_irrigation_experiment_entries(db=db)
    if format == "json":
        return data
    import csv, io
    buf = io.StringIO()
    fields = [
        "id", "recorded_at", "experiment_name", "strategy", "pot_or_zone_id",
        "water_applied_ml", "soil_adc_before", "soil_adc_after",
        "soil_moisture_pct_before", "soil_moisture_pct_after",
        "air_temperature_c", "air_humidity_percent", "air_vpd_kpa", "notes",
    ]
    w = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for row in data["entries"]:
        w.writerow(row)
    return PlainTextResponse(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="terranexus_physical_irrigation_experiments.csv"'},
    )


@terranode_operator_router.delete("/experiments/irrigation/{entry_id}")
def delete_irrigation_experiment_entry(entry_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    row = db.get(IrrigationExperimentEntry, entry_id)
    if not row:
        raise HTTPException(status_code=404, detail="Experiment entry not found")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": entry_id}


# ===================== 6. RESEARCH & VALIDATION DASHBOARD =====================

@terranode_router.get("/research/summary")
def get_research_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    eval_report = tomato_classifier.get_evaluation_report()
    zones = db.query(FarmZone).order_by(FarmZone.id.asc()).all()
    sim_zones = [
        {
            "id": z.id,
            "name_en": z.name_en,
            "crop_type": z.crop_type,
            "area_m2": z.area_m2,
            "root_depth_m": z.root_depth_m,
            "target_moisture_min": z.target_moisture_min,
            "target_moisture_max": z.target_moisture_max,
            "pump_flow_lpm": z.pump_flow_lpm,
            "current_moisture_pct": 34.0 if z.id == "zone-b" else 42.0 if z.id == "zone-c" else 48.0,
            "growth_stage": "fruiting" if z.crop_type == "tomato" else "vegetative",
            "vpd_kpa": 1.35,
        }
        for z in zones
    ]
    irrigation_benchmark = optimize_multi_zone_allocation(
        zones=sim_zones,
        water_budget_liters=300.0,
        horizon_hours=12.0,
    )
    uno_status = uno_gateway.get_status()
    uno_total_db = db.query(UnoSensorReading).count()
    insp_total_db = db.query(PlantInspection).count()

    return {
        "ml_evaluation": eval_report,
        "irrigation_benchmark": irrigation_benchmark,
        "hardware_data_quality": {
            "uno_connected": uno_status["connected"],
            "uno_port": uno_status["port"],
            "total_uno_readings_session": uno_status["total_readings"],
            "total_uno_readings_stored": uno_total_db,
            "duplicate_packets_dropped": uno_status["duplicate_packets"],
            "parse_errors": uno_status["parse_errors"],
            "calibrated": uno_status["calibration"]["calibrated"],
            "total_vision_inspections": insp_total_db,
        },
        "pending_field_experiments": [
            "Physical Arduino Uno two-point calibration in demonstration tomato potting soil (dry vs moist).",
            "Multi-week greenhouse flow-meter trial required before claiming real-world irrigation water savings.",
            "Two external farmer/student usability sessions recorded in docs/EXTERNAL_USER_TESTING_TEMPLATE.md.",
        ],
    }


@terranode_router.get("/water-intelligence/scenarios")
def get_water_intelligence_scenarios():
    """Return reproducible 8-scenario Evidence-Aware Water Intelligence fair constrained benchmarks."""
    from scripts.run_water_intelligence_benchmark import run_all_scenarios

    return run_all_scenarios()


@terranode_router.post("/water-intelligence/evaluate")
def evaluate_water_intelligence(payload: dict):
    """Evaluate decision evidence, safety gateway, and measurement priorities for custom inputs."""
    from app.engines.evidence_water_intelligence import (
        evaluate_decision_evidence,
        evaluate_safe_action_gateway,
        rank_measurement_value_priorities,
    )

    ev = evaluate_decision_evidence(
        calibrated=bool(payload.get("calibrated", False)),
        measurement_age_minutes=float(payload.get("measurement_age_minutes", 1.0)),
        soil_moisture_pct=payload.get("soil_moisture_pct"),
        soil_adc_raw=payload.get("soil_adc_raw"),
        air_temp_c=payload.get("air_temp_c"),
        air_rh_pct=payload.get("air_rh_pct"),
        secondary_soil_moisture_pct=payload.get("secondary_soil_moisture_pct"),
    )
    gw = evaluate_safe_action_gateway(
        proposed_liters=float(payload.get("proposed_liters", 150.0)),
        evidence_state=ev["evidence_state"],
        daily_water_limit_l=float(payload.get("daily_water_limit_l", 750.0)),
        already_used_today_l=float(payload.get("already_used_today_l", 0.0)),
        current_moisture_pct=payload.get("soil_moisture_pct"),
        human_approved=bool(payload.get("human_approved", False)),
        actuator_hardware_verified=False,
    )
    mv = rank_measurement_value_priorities(
        current_moisture_pct=float(payload["soil_moisture_pct"]) if payload.get("soil_moisture_pct") is not None else 44.0,
        calibrated=bool(payload.get("calibrated", False)),
    )
    return {
        "evidence": ev,
        "gateway": gw,
        "measurement_priorities": mv,
    }
