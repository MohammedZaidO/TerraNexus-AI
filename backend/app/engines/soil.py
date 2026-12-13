from typing import Any
from app.models.db_models import FarmZone, SensorCalibration


def calibrate_moisture(raw_adc: float | None, cal: SensorCalibration | None) -> float | None:
    if raw_adc is None:
        return None
    dry_raw = cal.dry_raw if cal else 3200.0
    wet_raw = cal.wet_raw if cal else 1200.0
    scale = cal.scale if cal else 1.0
    offset = cal.offset if cal else 0.0
    denom = dry_raw - wet_raw
    if abs(denom) < 1e-6:
        return None
    pct = (((dry_raw - raw_adc) / denom) * 100.0) * scale + offset
    return round(max(0.0, min(100.0, pct)), 1)


def analyze_soil_sample(
    moisture_raw: float | None,
    moisture_calibrated: float | None,
    soil_temp_c: float | None,
    ec_ms_cm: float | None,
    ph: float | None,
    npk_n: float | None,
    npk_p: float | None,
    npk_k: float | None,
    zone: FarmZone | None,
    quality_flag: str = "GOOD",
) -> dict[str, Any]:
    """
    Analyze a soil sample while strictly distinguishing:
    - raw sensor values
    - calibrated measurements
    - model/rule estimates
    - unavailable measurements (null — never inferred as measured facts)
    """
    target_min = zone.target_moisture_min if zone else 35.0
    target_max = zone.target_moisture_max if zone else 65.0
    crop_en = zone.crop_type.replace("_", " ").title() if zone else "Crop"
    crop_ar = zone.crop_name_ar if zone else "المحصول"

    fields_provenance = {
        "soil_moisture_raw": {"value": moisture_raw, "status": "raw_sensor" if moisture_raw is not None else "unavailable"},
        "soil_moisture_percent": {"value": moisture_calibrated, "status": "calibrated_measurement" if moisture_calibrated is not None else "unavailable"},
        "soil_temperature_c": {"value": soil_temp_c, "status": "calibrated_measurement" if soil_temp_c is not None else "unavailable"},
        "ec_ms_cm": {
            "value": ec_ms_cm,
            "status": "calibrated_measurement" if ec_ms_cm is not None else "unavailable",
            "note": "Water/soil EC is a salinity risk indicator, not a direct lab measurement of soil ECe.",
        },
        "ph": {"value": ph, "status": "calibrated_measurement" if ph is not None else "unavailable"},
        "npk_n_mg_kg": {"value": npk_n, "status": "calibrated_measurement" if npk_n is not None else "unavailable"},
        "npk_p_mg_kg": {"value": npk_p, "status": "calibrated_measurement" if npk_p is not None else "unavailable"},
        "npk_k_mg_kg": {"value": npk_k, "status": "calibrated_measurement" if npk_k is not None else "unavailable"},
    }

    missing_inputs = [k for k, v in fields_provenance.items() if v["status"] == "unavailable"]

    if quality_flag == "FAULT" or moisture_calibrated is None:
        return {
            "condition": "UNAVAILABLE",
            "recommendation_en": (
                "Soil moisture measurement is unavailable or faulted. Inspect probe wiring and recalibrate "
                "before approving irrigation."
            ),
            "recommendation_ar": (
                "قياس رطوبة التربة غير متاح أو به عطل. افحص توصيل الحساس وأعد المعايرة قبل الموافقة على الري."
            ),
            "fields_provenance": fields_provenance,
            "missing_inputs": missing_inputs,
        }

    salinity_note_en = ""
    salinity_note_ar = ""
    if ec_ms_cm is not None and ec_ms_cm >= 3.0:
        salinity_note_en = f" Elevated salinity risk indicator (EC {ec_ms_cm} mS/cm); monitor leaching fraction."
        salinity_note_ar = f" مؤشر ملوحة مرتفع (EC {ec_ms_cm} مللي سيمنز/سم)؛ يُنصح بمراقبة الغسيل."

    if moisture_calibrated < target_min:
        deficit = round(target_min - moisture_calibrated, 1)
        condition = "DRY"
        rec_en = (
            f"Root zone is dry ({moisture_calibrated}% vs target {target_min}–{target_max}% for {crop_en}, "
            f"deficit {deficit}%). Bounded irrigation is recommended after farmer approval.{salinity_note_en}"
        )
        rec_ar = (
            f"منطقة الجذور جافة ({moisture_calibrated}% مقابل النطاق المستهدف {target_min}–{target_max}% لـ {crop_ar}، "
            f"العجز {deficit}%). يُوصى بري محدود بعد موافقة المزارع.{salinity_note_ar}"
        )
    elif moisture_calibrated > target_max:
        condition = "WET"
        rec_en = (
            f"Soil moisture is above target ({moisture_calibrated}% > {target_max}%). "
            f"Hold irrigation to prevent water waste and root hypoxia.{salinity_note_en}"
        )
        rec_ar = (
            f"رطوبة التربة أعلى من النطاق المستهدف ({moisture_calibrated}% > {target_max}%). "
            f"أوقف الري مؤقتاً لتفادي هدر المياه وإجهاد الجذور.{salinity_note_ar}"
        )
    else:
        condition = "OPTIMAL"
        rec_en = (
            f"Soil moisture is within target range ({moisture_calibrated}% within {target_min}–{target_max}% for {crop_en}). "
            f"No immediate irrigation required.{salinity_note_en}"
        )
        rec_ar = (
            f"رطوبة التربة ضمن النطاق المثالي ({moisture_calibrated}% ضمن {target_min}–{target_max}% لـ {crop_ar}). "
            f"لا حاجة للري الفوري.{salinity_note_ar}"
        )

    return {
        "condition": condition,
        "recommendation_en": rec_en,
        "recommendation_ar": rec_ar,
        "fields_provenance": fields_provenance,
        "missing_inputs": missing_inputs,
    }
