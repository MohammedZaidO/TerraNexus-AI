from typing import Any
from app.core.config import settings
from app.models.db_models import FarmZone


CROP_KC = {
    "date_palm": 0.95,
    "tomato": 1.10,
    "cucumber": 1.00,
    "pepper": 1.05,
    "alfalfa": 1.15,
    "quinoa": 0.75,
}


def calculate_irrigation_plan(
    zone: FarmZone,
    moisture_percent: float | None,
    air_temp_c: float | None,
    air_humidity_percent: float | None,
    ec_ms_cm: float | None,
    sensor_quality: str = "GOOD",
) -> dict[str, Any]:
    """
    Transparent physics-guided root-zone water balance calculation.
    Formula:
      - Target midpoint moisture = (target_min + target_max) / 2
      - Moisture deficit (%) = max(0, target_midpoint - current_moisture)
      - Effective wetted fraction (drip in sandy loam) = 0.35
      - Available water capacity factor (sandy loam) = 0.14 (140 mm/m)
      - Root-zone deficit (L) = area_m2 * root_depth_m * 0.14 * (deficit_pct / 100) * 1000 * wetted_fraction
      - Evapotranspiration adjustment factor = Kc * weather_multiplier
      - Bounded strictly by max_pump_volume_liters and max_pump_runtime_seconds
    """
    missing_inputs: list[str] = []
    if moisture_percent is None:
        missing_inputs.append("soil_moisture_percent")
    if air_temp_c is None:
        missing_inputs.append("air_temperature_c")
    if air_humidity_percent is None:
        missing_inputs.append("air_humidity_percent")
    if ec_ms_cm is None:
        missing_inputs.append("ec_ms_cm")

    assumptions = [
        f"Zone area: {zone.area_m2} m², root depth: {zone.root_depth_m} m ({zone.soil_type}).",
        "Sandy loam available water capacity assumed at 140 mm/m (0.14 m³/m³) per FAO-56.",
        "Drip-irrigation wetted area fraction assumed at 0.35.",
        f"Configured pump flow rate: {zone.pump_flow_lpm} L/min.",
        f"Safety caps enforced: max {settings.max_pump_volume_liters} L and max {settings.max_pump_runtime_seconds} s per approval.",
    ]

    if sensor_quality == "FAULT" or moisture_percent is None:
        return {
            "zone_id": zone.id,
            "zone_name_en": zone.name_en,
            "zone_name_ar": zone.name_ar,
            "irrigation_needed": False,
            "can_approve": False,
            "recommended_volume_liters": 0.0,
            "estimated_duration_seconds": 0,
            "confidence": 0.0,
            "missing_inputs": missing_inputs,
            "assumptions": assumptions,
            "safety_checks": {
                "sensor_valid": False,
                "within_volume_cap": True,
                "within_runtime_cap": True,
                "dry_run_protection": "enabled",
            },
            "summary_en": "Cannot compute safe irrigation plan: calibrated soil moisture is unavailable or faulted.",
            "summary_ar": "لا يمكن حساب خطة ري آمنة: قراءة رطوبة التربة المعايرة غير متاحة أو بها عطل.",
        }

    kc = CROP_KC.get(zone.crop_type, 1.0)
    # Weather adjustment multiplier (arid Al Dhafra conditions)
    temp_val = air_temp_c if air_temp_c is not None else 34.0
    hum_val = air_humidity_percent if air_humidity_percent is not None else 35.0
    weather_mult = 1.0
    if temp_val >= 38.0 or hum_val <= 25.0:
        weather_mult = 1.15
    elif temp_val <= 24.0 and hum_val >= 55.0:
        weather_mult = 0.90

    # Leaching fraction note when water EC is elevated
    leaching_mult = 1.0
    if ec_ms_cm is not None and ec_ms_cm >= 3.0:
        leaching_mult = 1.10
        assumptions.append(
            f"Salinity leaching allowance (+10%) applied due to elevated EC indicator ({ec_ms_cm} mS/cm)."
        )

    target_mid = round((zone.target_moisture_min + zone.target_moisture_max) / 2.0, 1)
    if moisture_percent >= zone.target_moisture_min:
        deficit_pct = 0.0
    else:
        deficit_pct = round(max(0.0, target_mid - moisture_percent), 2)

    wetted_fraction = 0.35
    awc_factor = 0.14  # m3 water per m3 sandy loam
    raw_volume_l = (
        zone.area_m2
        * zone.root_depth_m
        * awc_factor
        * (deficit_pct / 100.0)
        * 1000.0
        * wetted_fraction
        * kc
        * weather_mult
        * leaching_mult
    )
    # Scale to a safe single-cycle pulse bounded by safety limits
    recommended_volume_l = round(min(settings.max_pump_volume_liters, max(0.0, raw_volume_l)), 1)
    flow_lps = max(0.05, zone.pump_flow_lpm / 60.0)
    estimated_duration_s = int(round(recommended_volume_l / flow_lps)) if recommended_volume_l > 0 else 0

    capped = False
    if estimated_duration_s > settings.max_pump_runtime_seconds:
        estimated_duration_s = settings.max_pump_runtime_seconds
        recommended_volume_l = round(estimated_duration_s * flow_lps, 1)
        capped = True

    # Confidence decreases transparently when optional weather/EC inputs are missing
    confidence = round(max(0.45, 0.92 - 0.12 * len(missing_inputs)), 2)
    irrigation_needed = recommended_volume_l >= 1.0

    if irrigation_needed:
        summary_en = (
            f"Zone moisture is {moisture_percent}% (below {zone.target_moisture_min}% threshold). "
            f"Recommend bounded pulse of {recommended_volume_l} L (~{estimated_duration_s}s at {zone.pump_flow_lpm} L/min)."
        )
        summary_ar = (
            f"رطوبة المنطقة {moisture_percent}% (أقل من الحد الأدنى {zone.target_moisture_min}%). "
            f"يُوصى بدفعة ري محدودة بحجم {recommended_volume_l} لتر (~{estimated_duration_s} ثانية بمعدل {zone.pump_flow_lpm} لتر/دقيقة)."
        )
    else:
        summary_en = (
            f"Zone moisture ({moisture_percent}%) meets or exceeds the {zone.target_moisture_min}% minimum threshold. "
            "No irrigation pulse needed."
        )
        summary_ar = (
            f"رطوبة المنطقة ({moisture_percent}%) تساوي أو تتجاوز الحد الأدنى {zone.target_moisture_min}%. "
            "لا حاجة لتشغيل الري حالياً."
        )

    return {
        "zone_id": zone.id,
        "zone_name_en": zone.name_en,
        "zone_name_ar": zone.name_ar,
        "crop_type": zone.crop_type,
        "current_moisture_percent": moisture_percent,
        "target_moisture_min": zone.target_moisture_min,
        "target_moisture_max": zone.target_moisture_max,
        "target_midpoint_percent": target_mid,
        "moisture_deficit_percent": deficit_pct,
        "crop_kc": kc,
        "weather_multiplier": weather_mult,
        "leaching_multiplier": leaching_mult,
        "irrigation_needed": irrigation_needed,
        "can_approve": irrigation_needed,
        "recommended_volume_liters": recommended_volume_l,
        "estimated_duration_seconds": estimated_duration_s,
        "capped_by_safety_limit": capped,
        "confidence": confidence,
        "missing_inputs": missing_inputs,
        "assumptions": assumptions,
        "safety_checks": {
            "sensor_valid": True,
            "within_volume_cap": recommended_volume_l <= settings.max_pump_volume_liters,
            "within_runtime_cap": estimated_duration_s <= settings.max_pump_runtime_seconds,
            "dry_run_protection": "enabled",
        },
        "summary_en": summary_en,
        "summary_ar": summary_ar,
    }
