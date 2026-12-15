import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings
from app.models.db_models import Base, FarmZone, PlantEntity, SensorCalibration

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


DEFAULT_ZONES = [
    {
        "id": "zone-a",
        "name_en": "Zone A — North Date Palm Grove",
        "name_ar": "المنطقة أ — بستان نخيل التمر الشمالي",
        "crop_type": "date_palm",
        "crop_name_ar": "نخيل التمر",
        "area_m2": 120.0,
        "root_depth_m": 0.65,
        "target_moisture_min": 30.0,
        "target_moisture_max": 55.0,
        "soil_type": "Calcareous Sandy Loam (Al Dhafra)",
        "pump_flow_lpm": 24.0,
        "center_x_m": 12.0,
        "center_y_m": 12.0,
        "center_lat": 23.1332,
        "center_lon": 53.7712,
        "polygon_local_json": json.dumps([[2, 2], [22, 2], [22, 22], [2, 22]]),
    },
    {
        "id": "zone-b",
        "name_en": "Zone B — Greenhouse Tomatoes",
        "name_ar": "المنطقة ب — طماطم البيت المحمي",
        "crop_type": "tomato",
        "crop_name_ar": "طماطم",
        "area_m2": 80.0,
        "root_depth_m": 0.40,
        "target_moisture_min": 45.0,
        "target_moisture_max": 70.0,
        "soil_type": "Amended Sandy Loam",
        "pump_flow_lpm": 16.0,
        "center_x_m": 36.0,
        "center_y_m": 12.0,
        "center_lat": 23.1332,
        "center_lon": 53.7716,
        "polygon_local_json": json.dumps([[26, 2], [46, 2], [46, 22], [26, 22]]),
    },
    {
        "id": "zone-c",
        "name_en": "Zone C — Drip Cucumber Plot",
        "name_ar": "المنطقة ج — حقل الخيار بالتنقيط",
        "crop_type": "cucumber",
        "crop_name_ar": "خيار",
        "area_m2": 65.0,
        "root_depth_m": 0.35,
        "target_moisture_min": 50.0,
        "target_moisture_max": 72.0,
        "soil_type": "Sandy Loam + Compost",
        "pump_flow_lpm": 15.0,
        "center_x_m": 12.0,
        "center_y_m": 34.0,
        "center_lat": 23.1329,
        "center_lon": 53.7712,
        "polygon_local_json": json.dumps([[2, 26], [22, 26], [22, 42], [2, 42]]),
    },
    {
        "id": "zone-d",
        "name_en": "Zone D — Sweet Pepper Shade House",
        "name_ar": "المنطقة د — بيت الفلفل الحلو المظلل",
        "crop_type": "pepper",
        "crop_name_ar": "فلفل حلو",
        "area_m2": 75.0,
        "root_depth_m": 0.38,
        "target_moisture_min": 42.0,
        "target_moisture_max": 68.0,
        "soil_type": "Sandy Loam",
        "pump_flow_lpm": 16.0,
        "center_x_m": 36.0,
        "center_y_m": 34.0,
        "center_lat": 23.1329,
        "center_lon": 53.7716,
        "polygon_local_json": json.dumps([[26, 26], [46, 26], [46, 42], [26, 42]]),
    },
]


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for z in DEFAULT_ZONES:
            existing = db.get(FarmZone, z["id"])
            if not existing:
                db.add(FarmZone(**z))
        existing_cal = (
            db.query(SensorCalibration)
            .filter(
                SensorCalibration.robot_id == settings.default_robot_id,
                SensorCalibration.sensor_type == "soil_moisture",
            )
            .first()
        )
        if not existing_cal:
            db.add(
                SensorCalibration(
                    robot_id=settings.default_robot_id,
                    sensor_type="soil_moisture",
                    dry_raw=3200.0,
                    wet_raw=1200.0,
                    offset=0.0,
                    scale=1.0,
                    calibrated_by="The Elites Lab (Default Capacitive Probe)",
                    notes="Two-point air-dry (3200) to water-saturated (1200) capacitive ADC calibration.",
                )
            )
        default_plants = [
            ("T-01", "Tomato Plant T-01 (Primary Uno Node)", "نبتة طماطم T-01 (عقدة أردوينو الرئيسية)", "zone-b", "terranode-uno-01", 1, 1),
            ("T-02", "Tomato Plant T-02 (Greenhouse Row 1)", "نبتة طماطم T-02 (الصف 1)", "zone-b", None, 1, 2),
            ("T-03", "Tomato Plant T-03 (Greenhouse Row 1)", "نبتة طماطم T-03 (الصف 1)", "zone-b", None, 1, 3),
            ("T-04", "Tomato Plant T-04 (Greenhouse Row 2)", "نبتة طماطم T-04 (الصف 2)", "zone-b", None, 2, 1),
            ("C-01", "Cucumber Plant C-01 (Drip Row 1)", "نبتة خيار C-01 (الصف 1)", "zone-c", None, 1, 1),
            ("P-01", "Sweet Pepper P-01 (Shade House)", "نبتة فلفل حلو P-01 (البيت المظلل)", "zone-d", None, 1, 1),
        ]
        for pid, len_name, lar_name, zid, dev_id, row_i, col_i in default_plants:
            if not db.query(PlantEntity).filter(PlantEntity.plant_id == pid).first():
                db.add(
                    PlantEntity(
                        plant_id=pid,
                        label_en=len_name,
                        label_ar=lar_name,
                        crop_type="tomato" if pid.startswith("T-") else ("cucumber" if pid.startswith("C-") else "pepper"),
                        growth_stage="fruiting",
                        zone_id=zid,
                        sensor_device_id=dev_id,
                        location_source="manual_prototype_assignment",
                        row_index=row_i,
                        col_index=col_i,
                    )
                )
        db.commit()
    finally:
        db.close()


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
