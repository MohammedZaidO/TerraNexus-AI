from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class FarmZone(Base):
    __tablename__ = "farm_zones"

    id = Column(String(32), primary_key=True)
    name_en = Column(String(120), nullable=False)
    name_ar = Column(String(120), nullable=False)
    crop_type = Column(String(64), nullable=False)
    crop_name_ar = Column(String(64), nullable=False)
    area_m2 = Column(Float, nullable=False)
    root_depth_m = Column(Float, nullable=False, default=0.45)
    target_moisture_min = Column(Float, nullable=False, default=35.0)
    target_moisture_max = Column(Float, nullable=False, default=65.0)
    soil_type = Column(String(64), nullable=False, default="Sandy Loam (Al Dhafra)")
    pump_flow_lpm = Column(Float, nullable=False, default=18.0)
    center_x_m = Column(Float, nullable=False)
    center_y_m = Column(Float, nullable=False)
    center_lat = Column(Float, nullable=False)
    center_lon = Column(Float, nullable=False)
    polygon_local_json = Column(Text, nullable=False)  # JSON list of [x, y] meters


class SensorCalibration(Base):
    __tablename__ = "sensor_calibrations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    robot_id = Column(String(64), nullable=False, index=True)
    sensor_type = Column(String(64), nullable=False)  # e.g., "soil_moisture"
    dry_raw = Column(Float, nullable=False, default=3200.0)
    wet_raw = Column(Float, nullable=False, default=1200.0)
    offset = Column(Float, nullable=False, default=0.0)
    scale = Column(Float, nullable=False, default=1.0)
    calibrated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    calibrated_by = Column(String(64), nullable=False, default="The Elites Lab")
    notes = Column(Text, nullable=True)


class TelemetryRecord(Base):
    __tablename__ = "telemetry_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    schema_version = Column(String(16), nullable=False, default="1.0")
    robot_id = Column(String(64), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    sequence_id = Column(Integer, nullable=False, index=True)
    data_source = Column(String(32), nullable=False)
    operating_mode = Column(String(32), nullable=False)
    battery_voltage = Column(Float, nullable=True)
    battery_percent = Column(Float, nullable=True)
    soil_moisture_raw = Column(Float, nullable=True)
    soil_moisture_percent = Column(Float, nullable=True)
    air_temperature_c = Column(Float, nullable=True)
    air_humidity_percent = Column(Float, nullable=True)
    soil_temperature_c = Column(Float, nullable=True)
    ec_ms_cm = Column(Float, nullable=True)
    ph = Column(Float, nullable=True)
    obstacle_distance_cm = Column(Float, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    local_x_m = Column(Float, nullable=True)
    local_y_m = Column(Float, nullable=True)
    zone_id = Column(String(32), nullable=True, index=True)
    sample_id = Column(String(64), nullable=True)
    pump_state = Column(String(16), nullable=False, default="OFF")
    emergency_stop = Column(Boolean, nullable=False, default=False)
    sensor_quality = Column(String(24), nullable=False, default="GOOD")
    is_stale = Column(Boolean, nullable=False, default=False)
    received_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class SoilSample(Base):
    __tablename__ = "soil_samples"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sample_id = Column(String(64), unique=True, nullable=False, index=True)
    robot_id = Column(String(64), nullable=False)
    zone_id = Column(String(32), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    data_source = Column(String(32), nullable=False)
    operating_mode = Column(String(32), nullable=False)
    moisture_raw = Column(Float, nullable=True)
    moisture_calibrated = Column(Float, nullable=True)
    soil_temperature_c = Column(Float, nullable=True)
    air_temperature_c = Column(Float, nullable=True)
    air_humidity_percent = Column(Float, nullable=True)
    ec_ms_cm = Column(Float, nullable=True)
    ph = Column(Float, nullable=True)
    npk_n_mg_kg = Column(Float, nullable=True)
    npk_p_mg_kg = Column(Float, nullable=True)
    npk_k_mg_kg = Column(Float, nullable=True)
    local_x_m = Column(Float, nullable=True)
    local_y_m = Column(Float, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    quality_flag = Column(String(24), nullable=False, default="GOOD")
    recommendation_en = Column(Text, nullable=False)
    recommendation_ar = Column(Text, nullable=False)
    notes = Column(Text, nullable=True)


class PlantInspection(Base):
    __tablename__ = "plant_inspections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    inspection_id = Column(String(64), unique=True, nullable=False, index=True)
    robot_id = Column(String(64), nullable=False)
    zone_id = Column(String(32), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    data_source = Column(String(32), nullable=False)
    status_classification = Column(String(48), nullable=False)
    confidence = Column(Float, nullable=False)
    stress_score = Column(Float, nullable=False)
    indicators_json = Column(Text, nullable=False)
    summary_en = Column(Text, nullable=False)
    summary_ar = Column(Text, nullable=False)
    evidence_json = Column(Text, nullable=False)
    local_x_m = Column(Float, nullable=True)
    local_y_m = Column(Float, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    annotated_image_b64 = Column(Text, nullable=True)
    analysis_ms = Column(Float, nullable=True)


class IrrigationApproval(Base):
    __tablename__ = "irrigation_approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    approval_id = Column(String(64), unique=True, nullable=False, index=True)
    zone_id = Column(String(32), nullable=False, index=True)
    robot_id = Column(String(64), nullable=False)
    status = Column(String(24), nullable=False, default="PENDING")  # PENDING, APPROVED, EXECUTING, COMPLETED, REJECTED, EXPIRED, CANCELLED
    recommended_volume_l = Column(Float, nullable=False)
    approved_volume_l = Column(Float, nullable=False)
    estimated_duration_s = Column(Integer, nullable=False)
    measured_volume_l = Column(Float, nullable=True)
    calculation_json = Column(Text, nullable=False)
    approved_by = Column(String(64), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    executed_command_id = Column(String(64), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class TreatmentMission(Base):
    __tablename__ = "treatment_missions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    mission_id = Column(String(64), unique=True, nullable=False, index=True)
    inspection_id = Column(String(64), nullable=True)
    zone_id = Column(String(32), nullable=False)
    robot_id = Column(String(64), nullable=False)
    target_x_m = Column(Float, nullable=False)
    target_y_m = Column(Float, nullable=False)
    agent_type = Column(String(32), nullable=False, default="plain_water_only")
    water_volume_ml = Column(Float, nullable=False, default=250.0)
    status = Column(String(24), nullable=False, default="PENDING_APPROVAL")
    approval_id = Column(String(64), nullable=True)
    approved_by = Column(String(64), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class CommandAudit(Base):
    __tablename__ = "command_audits"

    id = Column(Integer, primary_key=True, autoincrement=True)
    command_id = Column(String(64), unique=True, nullable=False, index=True)
    robot_id = Column(String(64), nullable=False, index=True)
    action = Column(String(32), nullable=False)
    parameters_json = Column(Text, nullable=False)
    approval_id = Column(String(64), nullable=True)
    operating_mode = Column(String(32), nullable=False)
    issued_at = Column(DateTime(timezone=True), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    ack_status = Column(String(24), nullable=False)
    error_code = Column(String(48), nullable=True)
    ack_message = Column(Text, nullable=False)
    result_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class MissionEvent(Base):
    __tablename__ = "mission_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(64), unique=True, nullable=False, index=True)
    robot_id = Column(String(64), nullable=False, index=True)
    zone_id = Column(String(32), nullable=True)
    severity = Column(String(16), nullable=False, default="INFO")
    event_type = Column(String(48), nullable=False)
    message_en = Column(Text, nullable=False)
    message_ar = Column(Text, nullable=False)
    payload_json = Column(Text, nullable=False, default="{}")
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class UnoSensorReading(Base):
    """Real Arduino Uno USB serial sensor readings (strictly isolated from simulated telemetry)."""
    __tablename__ = "uno_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(64), nullable=False, index=True)
    zone_id = Column(String(32), nullable=False, index=True)
    plant_id = Column(String(32), nullable=True, index=True)
    schema_version = Column(String(24), nullable=False, default="2.0-uno")
    sequence_id = Column(Integer, nullable=False, index=True)
    uptime_ms = Column(Integer, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    data_source = Column(String(32), nullable=False, default="real_hardware_uno_usb")
    soil_moisture_raw = Column(Integer, nullable=True)
    soil_moisture_percent = Column(Float, nullable=True)
    air_temperature_c = Column(Float, nullable=True)
    air_humidity_percent = Column(Float, nullable=True)
    air_vpd_kpa = Column(Float, nullable=True)
    light_raw = Column(Integer, nullable=True)
    water_level_raw = Column(Integer, nullable=True)
    sensor_quality = Column(String(24), nullable=False, default="OK")


class PlantEntity(Base):
    """Plant-level digital twin registry with explicit manual vs measured location provenance."""
    __tablename__ = "plant_entities"

    id = Column(Integer, primary_key=True, autoincrement=True)
    plant_id = Column(String(32), unique=True, nullable=False, index=True)
    label_en = Column(String(128), nullable=False)
    label_ar = Column(String(128), nullable=False)
    crop_type = Column(String(48), nullable=False, default="tomato")
    growth_stage = Column(String(32), nullable=False, default="fruiting")
    zone_id = Column(String(32), nullable=False, index=True)
    sensor_device_id = Column(String(64), nullable=True)
    location_source = Column(String(32), nullable=False, default="manual_prototype_assignment")
    row_index = Column(Integer, nullable=False, default=1)
    col_index = Column(Integer, nullable=False, default=1)
    last_disease_class = Column(String(64), nullable=True)
    last_disease_confidence = Column(Float, nullable=True)
    last_multimodal_status = Column(String(64), nullable=True)
    last_inspection_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class IrrigationExperimentEntry(Base):
    """Measured physical irrigation bench trial entries (strictly separate from simulated multi-zone forecasts)."""
    __tablename__ = "irrigation_experiment_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    experiment_name = Column(String(128), nullable=False, index=True)
    strategy = Column(String(32), nullable=False, index=True)  # fixed_schedule | soil_threshold | terranexus_guided
    pot_or_zone_id = Column(String(32), nullable=False)
    water_applied_ml = Column(Float, nullable=False)
    soil_adc_before = Column(Integer, nullable=True)
    soil_adc_after = Column(Integer, nullable=True)
    soil_moisture_pct_before = Column(Float, nullable=True)
    soil_moisture_pct_after = Column(Float, nullable=True)
    air_temperature_c = Column(Float, nullable=True)
    air_humidity_percent = Column(Float, nullable=True)
    air_vpd_kpa = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
