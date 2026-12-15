"""
Explainable Multimodal Crop Health Evidence-Fusion Engine (Section 5).

Combines:
- Vision disease classification (suspected class, confidence, uncertainty rejection)
- Soil moisture (relative calibrated % and raw ADC)
- Air temperature, relative humidity, and Air VPD (kPa)
- Optional relative light (raw ADC)
- Irrigation history & plant metadata (plant_id, crop_type, growth_stage)

Explicitly exposes supporting evidence, conflicting observations, missing inputs,
and uncertainty. Never claims to be a jointly trained multimodal neural network
and never prescribes chemical pesticides or dosages.
"""

from __future__ import annotations

from typing import Any
from app.engines.environmental import compute_vpd_kpa


FUNGAL_LIKE_KEYWORDS = ("blight", "mold", "septoria", "target_spot", "bacterial_spot")
VIRAL_OR_PEST_KEYWORDS = ("curl_virus", "mosaic_virus", "spider_mites")


def fuse_multimodal_crop_health(
    vision_result: dict[str, Any] | None = None,
    soil_moisture_percent: float | None = None,
    soil_moisture_raw: int | None = None,
    air_temperature_c: float | None = None,
    air_humidity_percent: float | None = None,
    light_raw: int | None = None,
    hours_since_irrigation: float | None = None,
    plant_id: str | None = None,
    crop_type: str = "tomato",
    growth_stage: str = "fruiting",
    soil_drying_rate_pct_per_hr: float | None = None,
    sensor_quality: str | None = None,
    potential_sensor_fault: bool = False,
    recent_alert_count: int = 0,
) -> dict[str, Any]:
    vpd_kpa = compute_vpd_kpa(air_temperature_c, air_humidity_percent)
    supporting: list[str] = []
    conflicts: list[str] = []
    missing: list[str] = []
    uncertainty_reasons: list[str] = []

    if vision_result is None:
        missing.append("Leaf vision inference image")
    if soil_moisture_percent is None:
        missing.append("Calibrated soil moisture (%)")
        if soil_moisture_raw is not None:
            uncertainty_reasons.append(
                f"Only uncalibrated soil ADC ({soil_moisture_raw}) is available; complete two-point calibration."
            )
    if air_temperature_c is None:
        missing.append("Air temperature (°C)")
    if air_humidity_percent is None:
        missing.append("Relative humidity (%)")
    if light_raw is None:
        missing.append("Optional LDR relative light (raw ADC)")
    if hours_since_irrigation is None:
        missing.append("Recent irrigation log")

    # Parse vision signal
    pred_class = (vision_result or {}).get("predicted_class", "")
    pred_lower = pred_class.lower()
    vis_conf = float((vision_result or {}).get("confidence") or 0.0)
    vis_uncertain = bool((vision_result or {}).get("uncertain_rejected", False))
    is_healthy_vis = "healthy" in pred_lower and not vis_uncertain and vis_conf >= 0.55
    is_fungal_vis = any(k in pred_lower for k in FUNGAL_LIKE_KEYWORDS) and not vis_uncertain
    is_viral_pest_vis = any(k in pred_lower for k in VIRAL_OR_PEST_KEYWORDS) and not vis_uncertain

    if vision_result:
        if vis_uncertain:
            uncertainty_reasons.append(
                f"Vision model rejected prediction as uncertain (top confidence {vis_conf:.0%}). Retake in even lighting."
            )
        else:
            supporting.append(
                f"Vision classifier identified suspected '{pred_class}' ({vis_conf:.0%} confidence)."
            )

    # Environmental stress signals
    water_deficit = soil_moisture_percent is not None and soil_moisture_percent < 40.0
    overwatered = soil_moisture_percent is not None and soil_moisture_percent > 82.0
    heat_stress = (air_temperature_c is not None and air_temperature_c > 32.0) or (vpd_kpa is not None and vpd_kpa > 1.6)
    fungal_microclimate = (air_humidity_percent is not None and air_humidity_percent >= 78.0) or (vpd_kpa is not None and vpd_kpa < 0.45)

    if water_deficit:
        supporting.append(f"Relative soil moisture is low ({soil_moisture_percent:.1f}% < 40% target floor for {crop_type}).")
    elif overwatered:
        supporting.append(f"Relative soil moisture is very high ({soil_moisture_percent:.1f}% > 82% saturation risk).")
    elif soil_moisture_percent is not None:
        supporting.append(f"Relative soil moisture ({soil_moisture_percent:.1f}%) is within nominal {crop_type} band.")

    if heat_stress:
        supporting.append(
            f"Elevated thermal/evaporative stress detected (T={air_temperature_c}°C, VPD={vpd_kpa} kPa)."
        )
    if fungal_microclimate:
        supporting.append(
            f"Humid microclimate favors foliar fungal/bacterial spread (RH={air_humidity_percent}%, VPD={vpd_kpa} kPa)."
        )
    if hours_since_irrigation is not None and hours_since_irrigation > 36.0 and water_deficit:
        supporting.append(f"No irrigation recorded for {hours_since_irrigation:.1f} hours, corroborating water deficit.")

    # Detect cross-modal conflicts
    if is_fungal_vis and air_humidity_percent is not None and air_humidity_percent < 40.0:
        conflicts.append(
            f"Vision suspects humid-favored lesion ('{pred_class}'), but current ambient RH is dry ({air_humidity_percent:.0f}%). "
            "Could reflect prior overnight condensation, irrigation splash, or visual misclassification."
        )
    if is_healthy_vis and (water_deficit or heat_stress):
        conflicts.append(
            "Leaf appearance looks healthy in RGB image, yet root-zone moisture or VPD indicates active abiotic stress before visible wilting."
        )
    if not is_healthy_vis and vision_result and not vis_uncertain and overwatered and not fungal_microclimate:
        conflicts.append(
            "Visible leaf discoloration may be root hypoxia / overwatering chlorosis rather than primary foliar pathogen."
        )

    # Primary fused assessment
    if is_fungal_vis or is_viral_pest_vis:
        primary_status = "suspected_foliar_disease"
        severity = "high" if (vis_conf >= 0.75 or fungal_microclimate) else "medium"
        rec_en = (
            f"Suspected {pred_class} on {plant_id or 'inspected plant'} ({crop_type}, {growth_stage}). "
            "Inspect leaf undersides manually, improve canopy airflow, avoid overhead wetting, and consult a licensed agronomist before any treatment."
        )
        rec_ar = (
            f"اشتباه في إصابة {pred_class} على النبات {plant_id or 'المفحوص'}. "
            "افحص السطح السفلي للأوراق يدويًا، حسّن التهوية، تجنب بلل الأوراق، واستشر مهندسًا زراعيًا مرخصًا قبل أي معالجة."
        )
    elif water_deficit and heat_stress:
        primary_status = "water_and_heat_stress"
        severity = "high"
        rec_en = "Combined root-zone water deficit and high VPD/heat stress. Schedule a controlled drip irrigation proposal and verify shade-net ventilation."
        rec_ar = "إجهاد مائي وحراري مشترك (انخفاض رطوبة التربة وارتفاع VPD). جدوِل اقتراح ري بالتنقيط وتحقق من التظليل والتهوية."
    elif water_deficit:
        primary_status = "water_deficit_stress"
        severity = "medium"
        rec_en = "Root-zone moisture is below tomato target band. Review and approve a bounded irrigation proposal in Water Intelligence."
        rec_ar = "رطوبة التربة أقل من النطاق المثالي للطماطم. راجع اقتراح الري في وحدة ذكاء المياه."
    elif heat_stress:
        primary_status = "heat_vpd_stress"
        severity = "medium"
        rec_en = "Elevated air temperature / VPD (>1.6 kPa) may trigger stomatal closure in tomatoes. Increase ventilation/shading and monitor moisture drying rate."
        rec_ar = "ارتفاع الحرارة أو VPD (>1.6 kPa) قد يسبب إغلاق الثغور في الطماطم. زد التهوية والتظليل وراقب سرعة جفاف التربة."
    elif overwatered:
        primary_status = "overwatering_hypoxia_risk"
        severity = "medium"
        rec_en = "Pause irrigation — root-zone moisture exceeds 82%. Allow drainage to prevent root hypoxia and fungal rot."
        rec_ar = "أوقف الري مؤقتًا — رطوبة التربة تتجاوز 82%. اسمح بالتصريف لتجنب اختناق الجذور وتعفنها."
    elif vis_uncertain or (vision_result is None and soil_moisture_percent is None):
        primary_status = "inconclusive_needs_inspection"
        severity = "low"
        rec_en = "Insufficient or uncertain evidence. Capture a clear, well-lit leaf photo and connect/calibrate the Arduino Uno sensors."
        rec_ar = "الأدلة غير كافية أو غير مؤكدة. التقط صورة واضحة للورقة بإضاءة متوازنة وقم بمعايرة حساسات أردوينو أونو."
    else:
        primary_status = "healthy_optimal"
        severity = "low"
        rec_en = "No visual disease markers or acute abiotic stress detected. Continue routine monitoring."
        rec_ar = "لا توجد مؤشرات مرضية مرئية أو إجهاد بيئي حاد. استمر في المراقبة الدورية."

    if potential_sensor_fault or (sensor_quality and sensor_quality.upper() in ("DEGRADED", "FAULT")):
        uncertainty_reasons.append(
            f"Sensor quality warning ({sensor_quality or 'POTENTIAL_FAULT'}) — verify Arduino Uno wiring before acting on soil/air readings."
        )
    if soil_drying_rate_pct_per_hr is not None and soil_drying_rate_pct_per_hr > 1.2:
        supporting.append(
            f"Rapid root-zone drying detected ({soil_drying_rate_pct_per_hr:.2f}%/hr), increasing near-term water stress risk."
        )

    # Temporal risk tracking from recent inspection history & drying trend
    if recent_alert_count >= 2 or (severity == "high" and (soil_drying_rate_pct_per_hr or 0) > 1.0):
        temporal_risk_trend = "RISING"
    elif recent_alert_count == 1 or severity == "medium":
        temporal_risk_trend = "MONITOR"
    elif severity == "low" and not vis_uncertain:
        temporal_risk_trend = "STABLE"
    else:
        temporal_risk_trend = "INSUFFICIENT_HISTORY"

    prioritized_actions: list[dict[str, Any]] = []
    if potential_sensor_fault:
        prioritized_actions.append({"priority": 1, "action": "Inspect soil probe & DHT wiring on Arduino Uno (potential fault flagged).", "requires_human_approval": True})
    if severity == "high":
        prioritized_actions.append({"priority": len(prioritized_actions) + 1, "action": rec_en, "requires_human_approval": True})
    elif severity == "medium":
        prioritized_actions.append({"priority": len(prioritized_actions) + 1, "action": rec_en, "requires_human_approval": True})
    else:
        prioritized_actions.append({"priority": len(prioritized_actions) + 1, "action": rec_en, "requires_human_approval": False})

    if len(missing) >= 3 or vis_uncertain or len(conflicts) >= 2 or potential_sensor_fault:
        uncertainty_level = "high"
    elif len(missing) >= 1 or len(conflicts) == 1:
        uncertainty_level = "medium"
    else:
        uncertainty_level = "low"

    return {
        "plant_id": plant_id,
        "crop_type": crop_type,
        "growth_stage": growth_stage,
        "fusion_architecture": "rule_based_evidence_fusion_v2",
        "primary_assessment": primary_status,
        "severity": severity,
        "temporal_risk_trend": temporal_risk_trend,
        "air_vpd_kpa": vpd_kpa,
        "uncertainty_level": uncertainty_level,
        "measured_observations": {
            "soil_moisture_raw": soil_moisture_raw,
            "soil_moisture_percent": soil_moisture_percent,
            "soil_drying_rate_pct_per_hr": soil_drying_rate_pct_per_hr,
            "air_temperature_c": air_temperature_c,
            "air_humidity_percent": air_humidity_percent,
            "air_vpd_kpa": vpd_kpa,
            "light_raw": light_raw,
            "hours_since_irrigation": hours_since_irrigation,
            "sensor_quality": sensor_quality,
            "potential_sensor_fault": potential_sensor_fault,
        },
        "model_predictions": {
            "predicted_class": pred_class or None,
            "confidence": round(vis_conf, 4) if vision_result else None,
            "uncertain_rejected": vis_uncertain if vision_result else None,
            "model_version": (vision_result or {}).get("model_version"),
        },
        "supporting_evidence": supporting,
        "conflicting_observations": conflicts,
        "missing_inputs": missing,
        "uncertainty_reasons": uncertainty_reasons,
        "prioritized_actions": prioritized_actions,
        "recommendation_en": rec_en,
        "recommendation_ar": rec_ar,
        "provenance_disclosure": (
            "Explainable rule-based multi-signal evidence-fusion engine combining independent CNN leaf inference with "
            "measured environmental thresholds and temporal history. Not a jointly trained or end-to-end multimodal neural network; "
            "suspected classifications require human/agronomic verification and never prescribe chemical dosages."
        ),
    }
