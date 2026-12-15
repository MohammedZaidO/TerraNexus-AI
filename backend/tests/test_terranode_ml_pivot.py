"""Automated tests for TerraNode UNO Serial Gateway, Real ONNX Tomato ML,
Multimodal Fusion, Environmental Intelligence, and SciPy Multi-Zone Irrigation Optimizer."""

from __future__ import annotations

import io
import json
from PIL import Image
from fastapi.testclient import TestClient

from app.core.auth import AuthUser, auth_manager
from app.engines.environmental import analyze_environmental_series, compute_vpd_kpa
from app.engines.irrigation_optimizer import optimize_multi_zone_allocation
from app.engines.multimodal import fuse_multimodal_crop_health
from app.engines.tomato_ml import tomato_classifier
from app.hal.serial_gateway import UnoSerialGateway
from app.main import app


def _operator_client() -> TestClient:
    client = TestClient(app)
    r = client.post("/api/auth/login", json={"username": "operator", "password": "pytest-operator-pass"})
    assert r.status_code == 200, r.text
    client.headers.update({"Authorization": f"Bearer {r.json()['access_token']}"})
    return client


def test_uno_serial_gateway_dedup_calibration_and_vpd():
    gw = UnoSerialGateway()
    line1 = json.dumps({
        "schema_version": "2.0-uno",
        "device_id": "terranode-uno-01",
        "sequence_id": 1,
        "uptime_ms": 2500,
        "soil_moisture_raw": 780,
        "soil_moisture_percent": None,
        "air_temperature_c": 30.0,
        "air_humidity_percent": 50.0,
        "light_raw": None,
        "water_level_raw": None,
        "sensor_quality": "UNCALIBRATED",
    })
    rec1 = gw.ingest_raw_line(line1, persist=False)
    assert rec1 is not None
    assert rec1["soil_moisture_percent"] is None
    assert rec1["sensor_quality"] == "UNCALIBRATED"
    assert rec1["air_vpd_kpa"] == compute_vpd_kpa(30.0, 50.0)
    assert rec1["is_simulated"] is False

    # Duplicate sequence_id must be rejected
    assert gw.ingest_raw_line(line1, persist=False) is None
    assert gw.get_status()["duplicate_packets"] == 1

    # Software two-point calibration produces relative 0-100%
    gw.set_software_calibration(dry_raw=800, wet_raw=300, send_to_uno=False)
    line2 = json.dumps({
        "schema_version": "2.0-uno",
        "device_id": "terranode-uno-01",
        "sequence_id": 2,
        "uptime_ms": 5000,
        "soil_moisture_raw": 550,
        "soil_moisture_percent": None,
        "air_temperature_c": 30.0,
        "air_humidity_percent": 50.0,
        "light_raw": 410,
        "water_level_raw": None,
        "sensor_quality": "UNCALIBRATED",
    })
    rec2 = gw.ingest_raw_line(line2, persist=False)
    assert rec2 is not None
    assert rec2["soil_moisture_percent"] == 50.0
    assert rec2["sensor_quality"] == "OK"


def test_real_onnx_tomato_classifier_and_cam():
    img = Image.new("RGB", (256, 256), color=(55, 130, 45))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    res = tomato_classifier.predict_bytes(buf.getvalue(), tomato_only=True)
    assert res["predicted_class"].startswith("Tomato___")
    assert 0.0 <= res["confidence"] <= 1.0
    assert res["inference_ms"] > 0
    assert res["explainability_image_b64"].startswith("data:image/jpeg;base64,")
    assert len(res["top_predictions"]) == 5


def test_multimodal_fusion_conflict_and_disclosures():
    mm = fuse_multimodal_crop_health(
        vision_result={"predicted_class": "Tomato___Late_blight", "confidence": 0.86, "uncertain_rejected": False},
        soil_moisture_percent=31.0,
        air_temperature_c=35.0,
        air_humidity_percent=28.0,
        plant_id="T-01",
    )
    assert mm["primary_assessment"] == "suspected_foliar_disease"
    assert len(mm["supporting_evidence"]) >= 2
    assert len(mm["conflicting_observations"]) >= 1  # dry RH vs humid-favored lesion
    assert "not a jointly trained" in mm["provenance_disclosure"].lower()


def test_environmental_intelligence_and_scipy_optimizer():
    series = [
        {"timestamp": "2026-12-14T10:00:00+00:00", "soil_moisture_raw": 500, "soil_moisture_percent": 60.0, "air_temperature_c": 28.0, "air_humidity_percent": 55.0, "sensor_quality": "OK"},
        {"timestamp": "2026-12-14T11:00:00+00:00", "soil_moisture_raw": 530, "soil_moisture_percent": 55.0, "air_temperature_c": 30.0, "air_humidity_percent": 50.0, "sensor_quality": "OK"},
        {"timestamp": "2026-12-14T12:00:00+00:00", "soil_moisture_raw": 560, "soil_moisture_percent": 50.0, "air_temperature_c": 33.0, "air_humidity_percent": 45.0, "sensor_quality": "OK"},
    ]
    env = analyze_environmental_series(series)
    assert env["air_vpd_kpa"] is not None and env["air_vpd_kpa"] > 2.0
    assert env["estimated_drying_rate_pct_per_hr"] == 5.0

    opt = optimize_multi_zone_allocation(
        zones=[
            {"id": "z1", "name_en": "Tomato", "crop_type": "tomato", "area_m2": 80, "root_depth_m": 0.4, "target_moisture_min": 45, "target_moisture_max": 70, "pump_flow_lpm": 16, "current_moisture_pct": 30, "growth_stage": "fruiting"},
            {"id": "z2", "name_en": "Palm", "crop_type": "date_palm", "area_m2": 120, "root_depth_m": 0.6, "target_moisture_min": 30, "target_moisture_max": 55, "pump_flow_lpm": 24, "current_moisture_pct": 45, "growth_stage": "mature"},
        ],
        water_budget_liters=250.0,
    )
    assert opt["solver_success"] is True
    assert opt["strategies"]["scipy_optimized"]["simulated_water_used_l"] <= 250.0
    assert opt["strategies"]["scipy_optimized"]["stress_weighted_unmet_score"] <= opt["strategies"]["equal_allocation"]["stress_weighted_unmet_score"]


def test_api_endpoints_vision_plants_research_and_serial():
    client = _operator_client()
    assert client.get("/api/serial/ports").status_code == 200
    assert client.get("/api/plants").status_code == 200
    res_r = client.get("/api/research/summary")
    assert res_r.status_code == 200
    body = res_r.json()
    assert body["ml_evaluation"]["evaluations"]["plantvillage_tomato_heldout"]["status"] == "completed"

    opt_r = client.post("/api/irrigation/optimize", json={"water_budget_liters": 300.0, "horizon_hours": 12.0})
    assert opt_r.status_code == 200

    img = Image.new("RGB", (224, 224), color=(40, 140, 50))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    vis_r = client.post(
        "/api/vision/tomato-infer",
        files={"file": ("leaf.jpg", buf.getvalue(), "image/jpeg")},
        data={"plant_id": "T-01", "zone_id": "zone-b", "growth_stage": "fruiting", "capture_source": "test"},
    )
    assert vis_r.status_code == 200, vis_r.text
    vj = vis_r.json()
    assert vj["plant_id"] == "T-01"
    assert vj["vision"]["inference_ms"] > 0
    assert "primary_assessment" in vj["multimodal"]
