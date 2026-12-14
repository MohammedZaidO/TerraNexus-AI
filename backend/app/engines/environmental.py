"""
Agricultural Environmental Intelligence Engine (Section 6).

Computes physically grounded indicators from real Arduino Uno or simulated readings:
- Air Vapour Pressure Deficit (VPD, kPa) via Tetens equation
- Soil moisture trend & drying-rate estimation (%/hour) via OLS slope
- Temperature & relative humidity stress indicators for UAE tomato cultivation
- Relative light monitoring (raw ADC 0-1023 only — NEVER converted to lux/PAR)
- Sensor drift, flatline, spike anomaly detection & data freshness
- Explicit distinction between relative two-point soil calibration and VWC
"""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any


def compute_vpd_kpa(temp_c: float | None, rh_pct: float | None) -> float | None:
    if temp_c is None or rh_pct is None:
        return None
    svp = 0.6108 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    vpd = svp * (1.0 - max(0.0, min(100.0, rh_pct)) / 100.0)
    return round(max(0.0, vpd), 3)


def analyze_environmental_series(
    readings: list[dict[str, Any]],
    stale_threshold_s: float = 30.0,
) -> dict[str, Any]:
    """Analyze chronological sensor readings (oldest -> newest) for environmental intelligence."""
    now = datetime.now(timezone.utc)
    if not readings:
        return {
            "status": "no_data",
            "reading_count": 0,
            "freshness_seconds": None,
            "is_stale": True,
            "air_vpd_kpa": None,
            "vpd_status": "unavailable",
            "temperature_stress": "unavailable",
            "humidity_stress": "unavailable",
            "soil_moisture_trend_pct_per_hr": None,
            "estimated_drying_rate_pct_per_hr": None,
            "hours_to_dry_threshold": None,
            "relative_light_status": "unavailable",
            "anomalies": [],
            "drift_warning": False,
            "historical_comparison": None,
            "measurement_disclosures": [
                "Relative soil moisture (0-100%) reflects two-point ADC calibration, not laboratory volumetric water content (VWC).",
                "LDR light readings are reported strictly as uncalibrated relative ADC (0-1023), never lux or PAR.",
            ],
        }

    latest = readings[-1]
    ts_raw = latest.get("received_at") or latest.get("timestamp")
    freshness_s = None
    if isinstance(ts_raw, str):
        try:
            dt = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            freshness_s = round(max(0.0, (now - dt).total_seconds()), 1)
        except Exception:
            freshness_s = None
    elif isinstance(ts_raw, datetime):
        dt = ts_raw.replace(tzinfo=timezone.utc) if ts_raw.tzinfo is None else ts_raw
        freshness_s = round(max(0.0, (now - dt).total_seconds()), 1)

    temp = latest.get("air_temperature_c")
    rh = latest.get("air_humidity_percent")
    vpd = latest.get("air_vpd_kpa")
    if vpd is None:
        vpd = compute_vpd_kpa(temp, rh)

    # VPD status for greenhouse tomatoes (FAO / greenhouse agronomy guidelines)
    if vpd is None:
        vpd_status = "unavailable"
    elif vpd < 0.4:
        vpd_status = "too_low_fungal_risk"
    elif vpd <= 1.2:
        vpd_status = "optimal"
    elif vpd <= 1.6:
        vpd_status = "elevated_transpiration"
    else:
        vpd_status = "high_heat_drought_stress"

    # Temperature stress (tomato cultivation)
    if temp is None:
        temp_stress = "unavailable"
    elif temp < 15.0:
        temp_stress = "cold_stress"
    elif temp <= 29.0:
        temp_stress = "optimal"
    elif temp <= 34.0:
        temp_stress = "moderate_heat_stress"
    else:
        temp_stress = "severe_heat_stress"

    # Humidity stress
    if rh is None:
        rh_stress = "unavailable"
    elif rh < 35.0:
        rh_stress = "low_humidity_desiccation"
    elif rh <= 75.0:
        rh_stress = "optimal"
    else:
        rh_stress = "high_humidity_fungal_risk"

    # Soil moisture trend & drying rate via linear regression over timestamps
    moist_points: list[tuple[float, float]] = []
    t0: datetime | None = None
    for idx, r in enumerate(readings):
        m = r.get("soil_moisture_percent")
        if m is None:
            continue
        t_val = r.get("received_at") or r.get("timestamp")
        hours = idx * (2.5 / 3600.0)
        if isinstance(t_val, str):
            try:
                dt = datetime.fromisoformat(t_val.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                if t0 is None:
                    t0 = dt
                hours = (dt - t0).total_seconds() / 3600.0
            except Exception:
                pass
        elif isinstance(t_val, datetime):
            dt = t_val.replace(tzinfo=timezone.utc) if t_val.tzinfo is None else t_val
            if t0 is None:
                t0 = dt
            hours = (dt - t0).total_seconds() / 3600.0
        moist_points.append((hours, float(m)))

    slope_per_hr = None
    drying_rate = None
    hours_to_threshold = None
    if len(moist_points) >= 3:
        dt_span = moist_points[-1][0] - moist_points[0][0]
        if dt_span >= 0.002:  # at least ~7 seconds span
            mean_x = sum(x for x, _ in moist_points) / len(moist_points)
            mean_y = sum(y for _, y in moist_points) / len(moist_points)
            denom = sum((x - mean_x) ** 2 for x, _ in moist_points)
            if denom > 1e-9:
                slope = sum((x - mean_x) * (y - mean_y) for x, y in moist_points) / denom
                slope_per_hr = round(max(-50.0, min(50.0, slope)), 2)
                if slope_per_hr < -0.05:
                    drying_rate = round(abs(slope_per_hr), 2)
                    cur_m = moist_points[-1][1]
                    if cur_m > 45.0:
                        hours_to_threshold = round((cur_m - 45.0) / drying_rate, 1)

    # Relative light status (RAW ADC only, NEVER lux)
    light_raw = latest.get("light_raw")
    if light_raw is None:
        light_status = "unavailable"
    elif light_raw < 200:
        light_status = "low_relative_light"
    elif light_raw < 750:
        light_status = "moderate_relative_light"
    else:
        light_status = "high_relative_light"

    # Sensor drift / flatline / spike anomaly detection
    anomalies: list[dict[str, Any]] = []
    drift_warning = False
    raw_adcs = [r.get("soil_moisture_raw") for r in readings[-12:] if r.get("soil_moisture_raw") is not None]
    if len(raw_adcs) >= 8 and len(set(raw_adcs)) == 1 and raw_adcs[0] in (0, 1023):
        anomalies.append(
            {
                "sensor": "soil_moisture",
                "type": "rail_stuck",
                "severity": "high",
                "message": f"Soil moisture ADC stuck at rail ({raw_adcs[0]}). Check sensor wiring on A0.",
            }
        )
        drift_warning = True

    temps = [float(r["air_temperature_c"]) for r in readings if r.get("air_temperature_c") is not None]
    if len(temps) >= 5:
        mean_t = sum(temps) / len(temps)
        std_t = math.sqrt(sum((x - mean_t) ** 2 for x in temps) / len(temps))
        if std_t > 0.2 and abs(temps[-1] - mean_t) > max(4.0, 3.0 * std_t):
            anomalies.append(
                {
                    "sensor": "dht_temperature",
                    "type": "spike_anomaly",
                    "severity": "medium",
                    "message": f"Latest temperature ({temps[-1]:.1f}°C) deviates sharply from recent mean ({mean_t:.1f}°C).",
                }
            )

    if latest.get("sensor_quality") in ("DEGRADED", "FAULT"):
        anomalies.append(
            {
                "sensor": "node_health",
                "type": "sensor_quality_flag",
                "severity": "high" if latest.get("sensor_quality") == "FAULT" else "medium",
                "message": f"Sensor node reported quality={latest.get('sensor_quality')}.",
            }
        )

    moist_vals = [float(r["soil_moisture_percent"]) for r in readings if r.get("soil_moisture_percent") is not None]
    rh_vals = [float(r["air_humidity_percent"]) for r in readings if r.get("air_humidity_percent") is not None]
    historical_comparison = {
        "window_readings": len(readings),
        "soil_moisture_mean_pct": round(sum(moist_vals) / len(moist_vals), 1) if moist_vals else None,
        "soil_moisture_min_pct": round(min(moist_vals), 1) if moist_vals else None,
        "soil_moisture_max_pct": round(max(moist_vals), 1) if moist_vals else None,
        "temp_mean_c": round(sum(temps) / len(temps), 1) if temps else None,
        "humidity_mean_pct": round(sum(rh_vals) / len(rh_vals), 1) if rh_vals else None,
    }

    return {
        "status": "active",
        "reading_count": len(readings),
        "data_source": latest.get("data_source", "unknown"),
        "freshness_seconds": freshness_s,
        "is_stale": freshness_s is None or freshness_s > stale_threshold_s,
        "air_vpd_kpa": vpd,
        "vpd_status": vpd_status,
        "temperature_stress": temp_stress,
        "humidity_stress": rh_stress,
        "soil_moisture_trend_pct_per_hr": slope_per_hr,
        "estimated_drying_rate_pct_per_hr": drying_rate,
        "hours_to_dry_threshold": hours_to_threshold,
        "relative_light_raw": light_raw,
        "relative_light_status": light_status,
        "anomalies": anomalies,
        "drift_warning": drift_warning,
        "historical_comparison": historical_comparison,
        "measurement_disclosures": [
            "Relative soil moisture (0-100%) reflects two-point ADC calibration, not laboratory volumetric water content (VWC).",
            "LDR light readings are reported strictly as uncalibrated relative ADC (0-1023), never lux or PAR.",
        ],
    }
