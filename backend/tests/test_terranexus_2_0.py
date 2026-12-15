"""Automated regression tests for TerraNexus AI 2.0 upgrades."""

from __future__ import annotations

import io
import json
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.hal.serial_gateway import uno_gateway
from app.engines.irrigation_optimizer import optimize_multi_zone_allocation, STAGE_KC
from app.engines.multimodal import fuse_multimodal_crop_health


client = TestClient(app)


def _auth_headers() -> dict[str, str]:
    r = client.post("/api/auth/login", json={"username": "operator", "password": "pytest-operator-pass"})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_hardware_reliability_packet_loss_fault_and_recording():
    headers = _auth_headers()
    # Start recording
    r = client.post("/api/serial/recording/start", json={"label": "Test Soak", "duration_minutes": 30}, headers=headers)
    assert r.status_code == 200
    assert r.json()["active"] is True

    # Simulate valid NDJSON frames with a sequence gap (seq 101 -> seq 104 => 2 missed) and an ADC rail warning (1022)
    uno_gateway.ingest_raw_line(json.dumps({"device_id": "terranode-uno-01", "sequence_id": 101, "soil_moisture_raw": 612, "air_temperature_c": 26.7, "air_humidity_percent": 64.0}), persist=False)
    uno_gateway.ingest_raw_line(json.dumps({"device_id": "terranode-uno-01", "sequence_id": 104, "soil_moisture_raw": 1022, "air_temperature_c": 26.8, "air_humidity_percent": 63.5}), persist=False)

    st = client.get("/api/serial/status", headers=headers).json()
    assert st["missed_packets"] >= 2
    assert st["latest_reading"]["potential_sensor_fault"] is True
    assert "not definitive" in (st["latest_reading"].get("potential_fault_reason") or "").lower()

    rec_status = client.get("/api/serial/recording/status", headers=headers).json()
    assert rec_status["sample_count"] >= 2

    csv_resp = client.get("/api/serial/recording/export?format=csv", headers=headers)
    assert csv_resp.status_code == 200
    assert "soil_moisture_raw" in csv_resp.text

    stop_r = client.post("/api/serial/recording/stop", headers=headers)
    assert stop_r.status_code == 200
    assert stop_r.json()["active"] is False

    # EEPROM verify when not connected returns honest unverified status
    ver = client.post("/api/serial/calibration/verify-eeprom", headers=headers)
    assert ver.status_code == 200
    assert ver.json()["verified"] is False


def test_controlled_irrigation_experiment_crud_and_export():
    headers = _auth_headers()
    payload = {
        "experiment_name": "Pytest Pot Trial",
        "strategy": "terranexus_guided",
        "pot_or_zone_id": "Pot-B",
        "water_applied_ml": 150.0,
        "soil_adc_before": 710,
        "soil_adc_after": 480,
        "soil_moisture_pct_before": 32.0,
        "soil_moisture_pct_after": 58.0,
        "air_temperature_c": 26.7,
        "air_humidity_percent": 64.0,
        "air_vpd_kpa": 1.261,
        "notes": "Measured with graduated cylinder",
    }
    create_r = client.post("/api/experiments/irrigation", json=payload, headers=headers)
    assert create_r.status_code == 200
    entry_id = create_r.json()["id"]

    list_r = client.get("/api/experiments/irrigation", headers=headers).json()
    assert list_r["count"] >= 1
    assert list_r["summary_by_strategy"]["terranexus_guided"]["total_water_ml"] >= 150.0

    csv_r = client.get("/api/experiments/irrigation/export?format=csv", headers=headers)
    assert csv_r.status_code == 200
    assert "water_applied_ml" in csv_r.text

    del_r = client.delete(f"/api/experiments/irrigation/{entry_id}", headers=headers)
    assert del_r.status_code == 200


def test_enhanced_fao56_optimizer_costs_and_sensitivity():
    assert STAGE_KC["seedling"] == 0.60
    assert STAGE_KC["vegetative"] == 0.88
    assert STAGE_KC["fruiting"] == 1.15
    assert STAGE_KC["mature"] == 0.80

    zones = [
        {"id": "z1", "name_en": "Tomatoes", "crop_type": "tomato", "growth_stage": "fruiting", "area_m2": 80, "root_depth_m": 0.4, "target_moisture_min": 45, "target_moisture_max": 70, "current_moisture_pct": 35, "vpd_kpa": 1.4, "pump_flow_lpm": 16},
        {"id": "z2", "name_en": "Seedlings", "crop_type": "tomato", "growth_stage": "seedling", "area_m2": 60, "root_depth_m": 0.3, "target_moisture_min": 40, "target_moisture_max": 65, "current_moisture_pct": 44, "vpd_kpa": 1.2, "pump_flow_lpm": 12},
    ]
    res = optimize_multi_zone_allocation(zones, water_budget_liters=200.0, horizon_hours=12.0)
    assert res["solver_success"] is True
    assert "estimated_total_cost_aed" in res["strategies"]["scipy_optimized"]
    assert len(res["sensitivity_analysis"]) == 5
    assert any("Penman-Monteith" in a for a in res["assumptions"])


def test_field_cv_benchmark_and_image_quality_inference():
    headers = _auth_headers()
    res_sum = client.get("/api/research/summary", headers=headers).json()
    bench = res_sum["ml_evaluation"]["field_cv_benchmark"]
    assert bench["dataset_audit"]["split_counts"]["test"] == 145
    assert "candidate_d_2view_field_transfer_calibrated" in bench["candidates"]

    # Send synthetic green leaf image through ONNX inference
    img = Image.new("RGB", (224, 224), (45, 160, 50))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    inf = client.post(
        "/api/vision/tomato-infer",
        files={"file": ("leaf.jpg", buf.getvalue(), "image/jpeg")},
        data={"plant_id": "T-01", "zone_id": "zone-b"},
        headers=headers,
    )
    assert inf.status_code == 200, inf.text
    body = inf.json()
    assert "image_quality" in body["vision"]
    assert body["multimodal"]["fusion_architecture"] == "rule_based_evidence_fusion_v2"


def test_temporal_multimodal_and_six_part_bilingual_assistant():
    mm = fuse_multimodal_crop_health(
        vision_result={"predicted_class": "Tomato___Early_blight", "confidence": 0.82, "uncertain_rejected": False},
        soil_moisture_percent=34.0,
        air_temperature_c=28.0,
        air_humidity_percent=82.0,
        soil_drying_rate_pct_per_hr=1.5,
        recent_alert_count=2,
        potential_sensor_fault=True,
    )
    assert mm["fusion_architecture"] == "rule_based_evidence_fusion_v2"
    assert mm["temporal_risk_trend"] == "RISING"
    assert "measured_observations" in mm and "model_predictions" in mm
    assert len(mm["prioritized_actions"]) >= 1

    headers = _auth_headers()
    for lang, msg in [("en", "Should I irrigate zone-b right now?"), ("ar", "هل تحتاج المنطقة ب إلى ري الآن؟")]:
        r = client.post("/api/assistant/query", json={"message": msg, "language": lang}, headers=headers)
        assert r.status_code == 200
        data = r.json()
        assert data["engine_mode"] in ("offline_deterministic_agronomist", "optional_external_llm")
        card = data["structured_card"]
        for key in (
            "observed_evidence",
            "scientific_reasoning",
            "recommended_human_action",
            "confidence_and_uncertainty",
            "missing_measurements",
            "agricultural_references",
        ):
            assert key in card
