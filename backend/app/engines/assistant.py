from typing import Any
import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.engines.crop_suitability import evaluate_crop_suitability
from app.engines.irrigation import calculate_irrigation_plan
from app.hal.manager import RobotManager
from app.hal.serial_gateway import uno_gateway
from app.models.db_models import FarmZone, PlantInspection, SoilSample, TelemetryRecord, UnoSensorReading


TRUSTED_SOURCES = [
    {"id": "FAO-56", "title": "FAO Irrigation and Drainage Paper 56 — Crop Evapotranspiration"},
    {"id": "FAO-29", "title": "FAO Irrigation and Drainage Paper 29 — Water Quality & Salinity"},
    {"id": "UAE-MOCCAE", "title": "UAE Ministry of Climate Change & Environment — Al Dhafra Sustainable Agriculture"},
    {"id": "ICBA", "title": "International Center for Biosaline Agriculture (Dubai) — Arid Crop Guidelines"},
]


def _is_arabic(text: str, language: str | None) -> bool:
    if language == "ar":
        return True
    if language == "en":
        return False
    return any("\u0600" <= ch <= "\u06FF" for ch in text)


def run_assistant_query(
    db: Session,
    manager: RobotManager,
    message: str,
    language: str | None = None,
    zone_id: str | None = None,
) -> dict[str, Any]:
    """
    Bilingual (EN/AR) Agricultural AI Assistant with structured tools.
    - Uses optional OpenAI-compatible open-weight LLM when configured, with full deterministic fallback.
    - NEVER executes physical actions directly: only returns `proposed_action` for deterministic validation
      and explicit human approval.
    """
    ar = _is_arabic(message, language)
    q = message.lower()
    tool_calls: list[dict[str, Any]] = []
    sources: list[dict[str, str]] = []
    proposed_action: dict[str, Any] | None = None

    zones = db.query(FarmZone).all()
    target_zone = db.get(FarmZone, zone_id) if zone_id else (zones[0] if zones else None)
    for z in zones:
        if z.id in q or z.name_en.lower().split("—")[0].strip() in q:
            target_zone = z
            break

    # Tool 1: Read live Arduino Uno USB sensors first, then telemetry fallback
    uno_latest = uno_gateway.get_status().get("latest_reading")
    latest_uno_db = db.query(UnoSensorReading).order_by(UnoSensorReading.timestamp.desc()).first()
    latest_tel = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.operating_mode == manager.mode)
        .order_by(TelemetryRecord.timestamp.desc())
        .first()
    )
    if uno_latest:
        sensor_summary = (
            f"source=real_hardware_uno_usb, moisture={uno_latest.get('soil_moisture_percent')}% "
            f"(raw={uno_latest.get('soil_moisture_raw')}), temp={uno_latest.get('air_temperature_c')}C, "
            f"rh={uno_latest.get('air_humidity_percent')}%, vpd={uno_latest.get('air_vpd_kpa')}kPa, quality={uno_latest.get('sensor_quality')}"
        )
    elif latest_uno_db:
        sensor_summary = (
            f"source=uno_usb_history, moisture={latest_uno_db.soil_moisture_percent}% "
            f"(raw={latest_uno_db.soil_moisture_raw}), temp={latest_uno_db.air_temperature_c}C, "
            f"rh={latest_uno_db.air_humidity_percent}%, vpd={latest_uno_db.air_vpd_kpa}kPa"
        )
    elif latest_tel:
        sensor_summary = (
            f"mode={manager.mode}, moisture={latest_tel.soil_moisture_percent}%, "
            f"temp={latest_tel.air_temperature_c}C, quality={latest_tel.sensor_quality}"
        )
    else:
        sensor_summary = f"No sensor telemetry available in {manager.mode} mode."

    tool_calls.append(
        {
            "tool": "read_current_sensors",
            "status": "ok" if (uno_latest or latest_uno_db or latest_tel) else "no_data",
            "summary": sensor_summary,
        }
    )

    reply_parts: list[str] = []

    def _zone_reading(z: FarmZone | None) -> tuple[float | None, float | None]:
        if z is None:
            return None, None
        s = (
            db.query(SoilSample)
            .filter(SoilSample.zone_id == z.id, SoilSample.operating_mode == manager.mode)
            .order_by(SoilSample.timestamp.desc())
            .first()
        )
        if s and s.moisture_calibrated is not None:
            return s.moisture_calibrated, s.ec_ms_cm
        if manager.mode == "simulation":
            zs = manager.simulator.zone_state.get(z.id)
            if zs:
                return float(zs["moisture"]), zs.get("ec")
        return None, None

    # Intent: Irrigation recommendation
    if any(k in q for k in ["irrigat", "water", "pump", "dry", "ري", "ماء", "مياه", "جاف", "مضخة"]):
        if target_zone:
            z_m, z_ec = _zone_reading(target_zone)
            moisture = (
                latest_tel.soil_moisture_percent
                if latest_tel and latest_tel.zone_id == target_zone.id
                else z_m
            )
            plan = calculate_irrigation_plan(
                zone=target_zone,
                moisture_percent=moisture,
                air_temp_c=latest_tel.air_temperature_c if latest_tel else 34.5,
                air_humidity_percent=latest_tel.air_humidity_percent if latest_tel else 37.0,
                ec_ms_cm=z_ec,
                sensor_quality=latest_tel.sensor_quality if latest_tel else "GOOD",
            )
            tool_calls.append({"tool": "recommend_irrigation_plan", "zone_id": target_zone.id, "volume_l": plan["recommended_volume_liters"]})
            sources.extend([TRUSTED_SOURCES[0], TRUSTED_SOURCES[2]])
            reply_parts.append(plan["summary_ar"] if ar else plan["summary_en"])
            if plan["can_approve"]:
                proposed_action = {
                    "type": "IRRIGATION_APPROVAL",
                    "requires_human_approval": True,
                    "zone_id": target_zone.id,
                    "recommended_volume_liters": plan["recommended_volume_liters"],
                    "estimated_duration_seconds": plan["estimated_duration_seconds"],
                    "label_en": f"Prepare bounded irrigation ({plan['recommended_volume_liters']} L) for {target_zone.name_en}",
                    "label_ar": f"تجهيز ري محدود ({plan['recommended_volume_liters']} لتر) لـ {target_zone.name_ar}",
                }

    # Intent: Crop suitability
    elif any(k in q for k in ["crop", "suitab", "plant", "date", "tomato", "محصول", "محاصيل", "ملائم", "نخيل", "طماطم"]):
        z_m, z_ec = _zone_reading(target_zone)
        ec_val = latest_tel.ec_ms_cm if latest_tel and latest_tel.ec_ms_cm is not None else z_ec
        suit = evaluate_crop_suitability(
            moisture_percent=latest_tel.soil_moisture_percent if latest_tel else z_m,
            air_temp_c=latest_tel.air_temperature_c if latest_tel else 34.5,
            ec_ms_cm=ec_val,
            ph=latest_tel.ph if latest_tel else None,
            zone_id=target_zone.id if target_zone else None,
        )
        top3 = suit["recommendations"][:3]
        tool_calls.append({"tool": "explain_crop_suitability", "top_crop": top3[0]["crop_id"]})
        sources.extend([TRUSTED_SOURCES[1], TRUSTED_SOURCES[3]])
        if ar:
            lines = [f"- {c['name_ar']}: {c['suitability_score']}/100 ({c['suitability_band']})" for c in top3]
            reply_parts.append("أكثر المحاصيل ملاءمة بناءً على المؤشرات المتاحة (فحص إرشادي وليس نموذج تنبؤ إنتاجية):\n" + "\n".join(lines))
        else:
            lines = [f"- {c['name_en']}: {c['suitability_score']}/100 ({c['suitability_band']})" for c in top3]
            reply_parts.append("Top UAE crop suitability candidates (rule-based screening, not a validated yield ML model):\n" + "\n".join(lines))

    # Intent: Plant health alerts
    elif any(k in q for k in ["health", "leaf", "disease", "stress", "alert", "نبات", "ورق", "إجهاد", "تنبيه"]):
        inspections = db.query(PlantInspection).order_by(PlantInspection.timestamp.desc()).limit(3).all()
        tool_calls.append({"tool": "explain_plant_health_alerts", "count": len(inspections)})
        sources.append(TRUSTED_SOURCES[2])
        if inspections:
            latest = inspections[0]
            reply_parts.append(latest.summary_ar if ar else latest.summary_en)
        else:
            reply_parts.append(
                "لا توجد فحوصات نباتية مسجلة بعد. يمكنك التقاط صورة من الروبوت أو رفع صورة في وحدة صحة النبات."
                if ar
                else "No plant inspections recorded yet. Capture a rover snapshot or upload a leaf image in Plant Health Intelligence."
            )

    # Intent: Compare zones or farm report
    elif any(k in q for k in ["compare", "report", "zone", "summary", "مقارن", "تقرير", "مناطق", "ملخص"]):
        samples = db.query(SoilSample).order_by(SoilSample.timestamp.desc()).limit(10).all()
        tool_calls.append({"tool": "compare_farm_zones", "zones": len(zones), "recent_samples": len(samples)})
        sources.extend([TRUSTED_SOURCES[0], TRUSTED_SOURCES[2]])
        lines = []
        for z in zones:
            m, _ = _zone_reading(z)
            if m is None:
                lines.append(f"- {z.name_ar}: غير مقاس" if ar else f"- {z.name_en}: unmeasured")
            else:
                status_en = "DRY" if m < z.target_moisture_min else ("WET" if m > z.target_moisture_max else "OPTIMAL")
                status_ar = "جاف" if m < z.target_moisture_min else ("رطب" if m > z.target_moisture_max else "مثالي")
                lines.append(
                    f"- {z.name_ar}: رطوبة {m}% ({status_ar})" if ar else f"- {z.name_en}: {m}% moisture ({status_en}, target {z.target_moisture_min}–{z.target_moisture_max}%)"
                )
        reply_parts.append(("مقارنة مناطق المزرعة:\n" if ar else "Farm zone comparison:\n") + "\n".join(lines))

    # Intent: Prepare robot sampling mission
    elif any(k in q for k in ["robot", "sample", "mission", "scout", "روبوت", "عينة", "مهمة"]):
        tool_calls.append({"tool": "prepare_robot_mission", "zone_id": target_zone.id if target_zone else "zone-a"})
        z_id = target_zone.id if target_zone else "zone-a"
        z_name = target_zone.name_ar if (target_zone and ar) else (target_zone.name_en if target_zone else z_id)
        proposed_action = {
            "type": "SAMPLE_SOIL_MISSION",
            "requires_human_approval": True,
            "zone_id": z_id,
            "label_en": f"Dispatch TerraScout X1 to collect soil sample in {z_name}",
            "label_ar": f"إرسال TerraScout X1 لأخذ عينة تربة في {z_name}",
        }
        reply_parts.append(
            f"تم تجهيز مقترح مهمة أخذ عينة تربة في {z_name}. لا ينفذ المساعد أي حركة مباشرة — يرجى الموافقة اليدوية للتنفيذ."
            if ar
            else f"Prepared a soil sampling mission proposal for {z_name}. The assistant never executes physical commands directly — approve manually below."
        )

    else:
        # General status summary
        samples_count = db.query(SoilSample).count()
        tool_calls.append({"tool": "retrieve_historical_samples", "total_samples": samples_count})
        sources.append(TRUSTED_SOURCES[2])
        if ar:
            reply_parts.append(
                f"الوضع الحالي لـ TerraScout X1 ({manager.mode}): "
                f"رطوبة التربة {latest_tel.soil_moisture_percent if latest_tel else 'غير متاح'}%، "
                f"عدد عينات التربة المسجلة {samples_count}. "
                "يمكنني مساعدتك في: توصيات الري، مقارنة المناطق، ملاءمة المحاصيل، شرح تنبيهات صحة النبات، أو تجهيز مهمة للروبوت."
            )
        else:
            reply_parts.append(
                f"TerraScout X1 status ({manager.mode} mode): "
                f"latest soil moisture is {latest_tel.soil_moisture_percent if latest_tel else 'unavailable'}%, "
                f"{samples_count} soil samples logged. "
                "Ask me to recommend irrigation, compare farm zones, screen UAE crop suitability, explain plant health alerts, or prepare a robot sampling mission."
            )

    deterministic_reply = "\n\n".join(reply_parts)

    # Optional open-weight LLM refinement if configured (never bypasses safety or executes actions)
    used_llm = False
    final_reply = deterministic_reply
    if settings.llm_base_url:
        try:
            headers = {"Content-Type": "application/json"}
            if settings.llm_api_key:
                headers["Authorization"] = f"Bearer {settings.llm_api_key}"
            resp = httpx.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json={
                    "model": settings.llm_model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are TerraNexus AI, an agricultural assistant for Al Dhafra, UAE. "
                                "Answer strictly from the provided verified tool output. Never invent measurements "
                                "or recommend pesticide dosages. Respond in the user's language."
                            ),
                        },
                        {
                            "role": "user",
                            "content": f"User query: {message}\n\nVerified tool findings:\n{deterministic_reply}",
                        },
                    ],
                    "temperature": 0.2,
                },
                timeout=8.0,
            )
            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"]["content"]
                if content:
                    final_reply = content
                    used_llm = True
        except Exception:
            used_llm = False

    # Build 6-part explainable structured agricultural decision card (EN + AR)
    missing_measurements: list[str] = []
    if uno_latest is None and latest_uno_db is None:
        missing_measurements.append("Live Arduino Uno USB readings" if not ar else "قراءات أردوينو أونو المباشرة عبر USB")
    if uno_latest and uno_latest.get("soil_moisture_percent") is None:
        missing_measurements.append(
            "Two-point calibrated soil moisture % (currently raw ADC only)"
            if not ar
            else "معايرة رطوبة التربة بنقطتين (متاح فقط قيمة ADC الخام)"
        )
    missing_measurements.extend(
        [
            "Soil EC / pH / NPK laboratory probe" if not ar else "حساسات الملوحة EC ودرجة الحموضة pH وعناصر NPK",
            "Solar radiation & wind speed (for full FAO-56 Penman-Monteith ET0)"
            if not ar
            else "الإشعاع الشمسي وسرعة الرياح (لحساب معادلة FAO-56 Penman-Monteith الكاملة)",
        ]
    )

    structured_card = {
        "observed_evidence": sensor_summary,
        "scientific_reasoning": (
            "يعتمد التحليل على معاملات المحصول FAO-56 (الجدول 12 للطماطم)، ومؤشر عجز ضغط البخار VPD (معادلة Tetens)، وقواعد دمج الأدلة الحتمية."
            if ar
            else "Grounded in FAO-56 Table 12 tomato crop coefficients (Kc), Tetens Air VPD stress thresholds, and deterministic evidence-fusion rules (VPD alone is not full Penman-Monteith ET0)."
        ),
        "recommended_human_action": (
            "راجع الاقتراح الموضح أعلاه واعتمد أي إجراء ري أو فحص يدويًا؛ لا يتم تشغيل أي مضخة تلقائيًا ولا توصف مبيدات كيميائية."
            if ar
            else "Review the guidance above and approve any irrigation or inspection manually; no autonomous valve/pump actuation and no chemical pesticide dosages are prescribed."
        ),
        "confidence_and_uncertainty": (
            "متوسطة — تعتمد على جودة المعايرة وتوفر الحساسات غير المقاسة."
            if ar
            else "Moderate — bounded by soil calibration status, single-node coverage, and unmeasured radiation/EC channels."
        ),
        "missing_measurements": missing_measurements,
        "agricultural_references": sources or [TRUSTED_SOURCES[0], TRUSTED_SOURCES[2]],
    }

    return {
        "language": "ar" if ar else "en",
        "reply": final_reply,
        "engine_mode": "optional_external_llm" if used_llm else "offline_deterministic_agronomist",
        "tool_calls": tool_calls,
        "sources": sources or [TRUSTED_SOURCES[0], TRUSTED_SOURCES[2]],
        "structured_card": structured_card,
        "proposed_action": proposed_action,
        "safety_notice": (
            "لا ينفذ المساعد الذكي أوامر فيزيائية مباشرة ولا يصف مبيدات كيميائية؛ جميع الإجراءات تتطلب موافقة بشرية."
            if ar
            else "AI assistant never executes physical actions directly and never prescribes chemical pesticides; all actions require deterministic validation and human approval."
        ),
    }
