from typing import Any


UAE_CROP_PROFILES = [
    {
        "crop_id": "date_palm",
        "name_en": "Date Palm (Phoenix dactylifera)",
        "name_ar": "نخيل التمر",
        "ec_max_ms_cm": 4.0,
        "ec_marginal_ms_cm": 8.0,
        "temp_opt_min_c": 22.0,
        "temp_opt_max_c": 44.0,
        "moisture_min_pct": 25.0,
        "moisture_max_pct": 60.0,
        "ph_min": 6.5,
        "ph_max": 8.4,
        "water_need": "moderate_deep",
        "reference": "FAO-56 & UAE MOCCAE Al Dhafra Date Palm Guidelines",
    },
    {
        "crop_id": "tomato",
        "name_en": "Greenhouse Tomato",
        "name_ar": "طماطم البيت المحمي",
        "ec_max_ms_cm": 2.5,
        "ec_marginal_ms_cm": 4.5,
        "temp_opt_min_c": 18.0,
        "temp_opt_max_c": 32.0,
        "moisture_min_pct": 45.0,
        "moisture_max_pct": 72.0,
        "ph_min": 6.0,
        "ph_max": 7.5,
        "water_need": "moderate_high",
        "reference": "FAO Irrigation & Drainage Paper 29 / UAE Protected Agriculture Manual",
    },
    {
        "crop_id": "cucumber",
        "name_en": "Drip Cucumber",
        "name_ar": "خيار بالتنقيط",
        "ec_max_ms_cm": 2.5,
        "ec_marginal_ms_cm": 4.0,
        "temp_opt_min_c": 20.0,
        "temp_opt_max_c": 33.0,
        "moisture_min_pct": 50.0,
        "moisture_max_pct": 75.0,
        "ph_min": 6.0,
        "ph_max": 7.2,
        "water_need": "high_frequent",
        "reference": "FAO-29 Salinity Thresholds & UAE Greenhouse Extension",
    },
    {
        "crop_id": "pepper",
        "name_en": "Sweet Pepper (Shade House)",
        "name_ar": "فلفل حلو (بيت مظلل)",
        "ec_max_ms_cm": 1.8,
        "ec_marginal_ms_cm": 3.5,
        "temp_opt_min_c": 18.0,
        "temp_opt_max_c": 32.0,
        "moisture_min_pct": 42.0,
        "moisture_max_pct": 68.0,
        "ph_min": 6.0,
        "ph_max": 7.4,
        "water_need": "moderate_high",
        "reference": "FAO-29 & ICBA Protected Horticulture Notes",
    },
    {
        "crop_id": "quinoa",
        "name_en": "Salt-Tolerant Quinoa (ICBA UAE)",
        "name_ar": "كينوا متحملة للملوحة",
        "ec_max_ms_cm": 6.0,
        "ec_marginal_ms_cm": 12.0,
        "temp_opt_min_c": 15.0,
        "temp_opt_max_c": 36.0,
        "moisture_min_pct": 22.0,
        "moisture_max_pct": 55.0,
        "ph_min": 6.0,
        "ph_max": 8.5,
        "water_need": "low",
        "reference": "ICBA (International Center for Biosaline Agriculture, Dubai) Field Trials",
    },
    {
        "crop_id": "alfalfa",
        "name_en": "Forage Alfalfa (Saline-Adapted)",
        "name_ar": "برسيم علفي",
        "ec_max_ms_cm": 2.0,
        "ec_marginal_ms_cm": 5.0,
        "temp_opt_min_c": 18.0,
        "temp_opt_max_c": 38.0,
        "moisture_min_pct": 38.0,
        "moisture_max_pct": 68.0,
        "ph_min": 6.5,
        "ph_max": 8.0,
        "water_need": "high",
        "reference": "FAO-56 & Al Dhafra Forage Water Management Guidance",
    },
]


def evaluate_crop_suitability(
    moisture_percent: float | None,
    air_temp_c: float | None,
    ec_ms_cm: float | None,
    ph: float | None,
    zone_id: str | None = None,
) -> dict[str, Any]:
    """
    Transparent rule-based agricultural screening engine for Al Dhafra, UAE.
    Explicitly states missing inputs and scientific limitations (not a trained ML yield predictor).
    """
    missing_inputs: list[str] = []
    if moisture_percent is None:
        missing_inputs.append("soil_moisture_percent")
    if air_temp_c is None:
        missing_inputs.append("air_temperature_c")
    if ec_ms_cm is None:
        missing_inputs.append("ec_ms_cm")
    if ph is None:
        missing_inputs.append("ph (optional probe not installed)")

    ranked: list[dict[str, Any]] = []
    for crop in UAE_CROP_PROFILES:
        score = 100.0
        reasons_en: list[str] = []
        reasons_ar: list[str] = []

        # Salinity (EC) screening
        if ec_ms_cm is not None:
            if ec_ms_cm <= crop["ec_max_ms_cm"]:
                reasons_en.append(f"Salinity indicator ({ec_ms_cm} mS/cm) is within optimal threshold (<= {crop['ec_max_ms_cm']} mS/cm).")
                reasons_ar.append(f"مؤشر الملوحة ({ec_ms_cm} مللي سيمنز/سم) ضمن الحد المثالي (<= {crop['ec_max_ms_cm']}).")
            elif ec_ms_cm <= crop["ec_marginal_ms_cm"]:
                score -= 22.0
                reasons_en.append(f"Moderate salinity stress risk: EC {ec_ms_cm} mS/cm exceeds optimal {crop['ec_max_ms_cm']} mS/cm.")
                reasons_ar.append(f"خطر ملوحة متوسط: الموصلية {ec_ms_cm} تتجاوز الحد المثالي {crop['ec_max_ms_cm']}.")
            else:
                score -= 48.0
                reasons_en.append(f"High salinity risk: EC {ec_ms_cm} mS/cm exceeds marginal tolerance ({crop['ec_marginal_ms_cm']} mS/cm).")
                reasons_ar.append(f"خطر ملوحة مرتفع: الموصلية {ec_ms_cm} تتجاوز التحمل الحدي ({crop['ec_marginal_ms_cm']}).")
        else:
            score -= 8.0

        # Temperature screening
        if air_temp_c is not None:
            if crop["temp_opt_min_c"] <= air_temp_c <= crop["temp_opt_max_c"]:
                reasons_en.append(f"Ambient temperature ({air_temp_c}°C) suits this crop's thermal window.")
                reasons_ar.append(f"درجة الحرارة ({air_temp_c}°م) ملائمة للنطاق الحراري للمحصول.")
            else:
                diff = min(abs(air_temp_c - crop["temp_opt_min_c"]), abs(air_temp_c - crop["temp_opt_max_c"]))
                penalty = min(35.0, round(diff * 3.5, 1))
                score -= penalty
                reasons_en.append(
                    f"Ambient {air_temp_c}°C is outside open-field optimum ({crop['temp_opt_min_c']}–{crop['temp_opt_max_c']}°C); cooling/shading advised."
                )
                reasons_ar.append(
                    f"الحرارة {air_temp_c}°م خارج النطاق المفتوح ({crop['temp_opt_min_c']}–{crop['temp_opt_max_c']}°م)؛ يُنصح بالتظليل أو التبريد."
                )
        else:
            score -= 8.0

        # Moisture screening
        if moisture_percent is not None:
            if crop["moisture_min_pct"] <= moisture_percent <= crop["moisture_max_pct"]:
                reasons_en.append(f"Current soil moisture ({moisture_percent}%) aligns with crop root-zone target.")
                reasons_ar.append(f"رطوبة التربة الحالية ({moisture_percent}%) متوافقة مع حاجة الجذور.")
            else:
                score -= 14.0
                reasons_en.append(
                    f"Current moisture ({moisture_percent}%) requires irrigation scheduling toward {crop['moisture_min_pct']}–{crop['moisture_max_pct']}%."
                )
                reasons_ar.append(
                    f"الرطوبة الحالية ({moisture_percent}%) تتطلب جدولة الري نحو {crop['moisture_min_pct']}–{crop['moisture_max_pct']}%."
                )
        else:
            score -= 10.0

        # Optional pH screening
        if ph is not None:
            if not (crop["ph_min"] <= ph <= crop["ph_max"]):
                score -= 15.0
                reasons_en.append(f"Measured pH ({ph}) is outside preferred range ({crop['ph_min']}–{crop['ph_max']}).")
                reasons_ar.append(f"الرقم الهيدروجيني المقاس ({ph}) خارج النطاق المفضل ({crop['ph_min']}–{crop['ph_max']}).")

        score = round(max(10.0, min(98.0, score)), 1)
        band = "HIGH" if score >= 78 else ("MODERATE" if score >= 55 else "LOW")
        ranked.append(
            {
                "crop_id": crop["crop_id"],
                "name_en": crop["name_en"],
                "name_ar": crop["name_ar"],
                "suitability_score": score,
                "suitability_band": band,
                "water_need": crop["water_need"],
                "reasons_en": reasons_en,
                "reasons_ar": reasons_ar,
                "reference": crop["reference"],
            }
        )

    ranked.sort(key=lambda r: r["suitability_score"], reverse=True)

    return {
        "zone_id": zone_id,
        "inputs_used": {
            "soil_moisture_percent": moisture_percent,
            "air_temperature_c": air_temp_c,
            "ec_ms_cm": ec_ms_cm,
            "ph": ph,
        },
        "missing_inputs": missing_inputs,
        "methodology": "Deterministic threshold screening based on FAO-29, FAO-56, UAE MOCCAE, and ICBA biosaline references.",
        "limitations": [
            "Rule-based screening only — not a statistically validated yield-prediction ML model.",
            "Water/probe EC is a salinity risk indicator and does not replace laboratory saturated-paste soil ECe or NPK assays.",
            "Microclimate cooling (greenhouse/shade house) can significantly improve suitability for tomatoes, cucumbers, and peppers.",
        ],
        "recommendations": ranked,
    }
