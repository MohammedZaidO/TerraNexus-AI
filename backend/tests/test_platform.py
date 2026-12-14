from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile

# Isolate tests onto a dedicated SQLite DB so running pytest never wipes farm data
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.gettempdir()) / 'terranexus_pytest.db'}"

import cv2
import jsonschema
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, engine, init_db
from app.hal.manager import robot_manager
from app.main import app


CONTRACT_PATH = Path(__file__).resolve().parents[2] / "contracts" / "robot-protocol-v1.json"


@pytest.fixture(autouse=True)
def reset_state():
    Base.metadata.drop_all(bind=engine)
    init_db()
    robot_manager.mode = "simulation"
    robot_manager.simulator.emergency_stop = False
    robot_manager.simulator.pump_state = "OFF"
    robot_manager.simulator.set_faults(
        obstacle=False,
        sensor_failure=False,
        network_disconnected=False,
        optional_ph_installed=False,
    )
    robot_manager.simulator.navigate_to_zone("zone-a")
    robot_manager.simulator.zone_state["zone-a"]["moisture"] = 24.5
    robot_manager.simulator.zone_state["zone-c"]["moisture"] = 62.0
    robot_manager.physical.connected = False
    robot_manager.physical.last_telemetry = None
    robot_manager._dedup_cache.clear()
    robot_manager._seen_sequences.clear()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_health_and_protocol_contract_schema(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["protocol_version"] == "1.0"
    assert body["operating_mode"] == "simulation"

    contract = json.loads(CONTRACT_PATH.read_text())
    tel_res = client.get("/api/robot/telemetry/latest")
    assert tel_res.status_code == 200
    tel = tel_res.json()["telemetry"]
    assert tel is not None

    # Validate telemetry strictly against shared JSON Schema contract
    resolver_schema = {
        "$schema": contract["$schema"],
        "$defs": contract["$defs"],
        "$ref": "#/$defs/TelemetryMessage",
    }
    jsonschema.validate(instance=tel, schema=resolver_schema)
    # Optional pH probe is not installed by default -> must be null, never 0
    assert tel["ph"] is None


def test_missing_sensor_values_are_null_on_sensor_fault(client):
    client.post("/api/robot/simulator/faults", json={"sensor_failure": True})
    res = client.get("/api/robot/telemetry/latest")
    assert res.status_code == 200
    tel = res.json()["telemetry"]
    assert tel["sensor_quality"] == "FAULT"
    assert tel["soil_moisture_raw"] is None
    assert tel["soil_moisture_percent"] is None
    assert tel["soil_temperature_c"] is None
    assert tel["ec_ms_cm"] is None
    assert tel["ph"] is None

    # Irrigation calculation must refuse approval when moisture is unavailable
    calc = client.get("/api/irrigation/calculate/zone-a").json()
    assert calc["can_approve"] is False
    assert calc["safety_checks"]["sensor_valid"] is False


def test_duplicate_and_delayed_telemetry_handling(client):
    now = datetime.now(timezone.utc)
    frame = {
        "schema_version": "1.0",
        "robot_id": "terrascout-x1",
        "timestamp": now.isoformat(),
        "sequence_id": 9001,
        "data_source": "simulated",
        "operating_mode": "simulation",
        "battery_voltage": 12.2,
        "battery_percent": 82.0,
        "soil_moisture_raw": 2700.0,
        "soil_moisture_percent": 25.0,
        "air_temperature_c": 35.0,
        "air_humidity_percent": 34.0,
        "soil_temperature_c": 30.0,
        "ec_ms_cm": 3.1,
        "ph": None,
        "obstacle_distance_cm": 120.0,
        "latitude": 23.1332,
        "longitude": 53.7712,
        "local_x_m": 12.0,
        "local_y_m": 12.0,
        "zone_id": "zone-a",
        "sample_id": None,
        "pump_state": "OFF",
        "emergency_stop": False,
        "sensor_quality": "GOOD",
    }
    first = client.post("/api/robot/telemetry/ingest", json=frame).json()
    assert first["accepted"] is True
    assert first["is_stale"] is False

    # Duplicate sequence_id rejected
    dup = client.post("/api/robot/telemetry/ingest", json=frame).json()
    assert dup["accepted"] is False
    assert dup["reason"] == "DUPLICATE_TELEMETRY"

    # Delayed telemetry (>30s old) flagged as STALE
    delayed = dict(frame)
    delayed["sequence_id"] = 9002
    delayed["timestamp"] = (now - timedelta(seconds=90)).isoformat()
    res_delayed = client.post("/api/robot/telemetry/ingest", json=delayed).json()
    assert res_delayed["accepted"] is True
    assert res_delayed["is_stale"] is True
    assert res_delayed["sensor_quality"] == "STALE"


def test_command_authorization_expiration_and_deduplication(client):
    # 1. PUMP_ON without approval_id must be REJECTED
    res = client.post(
        "/api/robot/commands",
        json={"action": "PUMP_ON", "parameters": {"zone_id": "zone-a", "duration_seconds": 20, "max_volume_liters": 5}},
    ).json()
    assert res["status"] == "REJECTED"
    assert res["error_code"] == "APPROVAL_REQUIRED"

    # 2. Expired command must be EXPIRED
    expired_res = client.post(
        "/api/robot/commands",
        json={"action": "MOVE", "parameters": {"direction": "forward"}, "ttl_seconds": -10},
    ).json()
    assert expired_res["status"] == "EXPIRED"
    assert expired_res["error_code"] == "COMMAND_EXPIRED"

    # 3. Duplicate command_id must be ignored without re-execution
    cmd_id = "cmd-dedup-test-0001"
    c1 = client.post(
        "/api/robot/commands",
        json={"command_id": cmd_id, "action": "READ_SENSORS", "parameters": {}},
    ).json()
    assert c1["status"] == "COMPLETED"
    c2 = client.post(
        "/api/robot/commands",
        json={"command_id": cmd_id, "action": "READ_SENSORS", "parameters": {}},
    ).json()
    assert c2["status"] == "REJECTED"
    assert c2["error_code"] == "DUPLICATE_COMMAND"


def test_emergency_stop_and_obstacle_safety(client):
    # Trigger E-STOP even with negative TTL (safety commands never expire)
    estop = client.post(
        "/api/robot/commands",
        json={"action": "EMERGENCY_STOP", "parameters": {"reason": "test"}, "ttl_seconds": -5},
    ).json()
    assert estop["status"] == "COMPLETED"

    # MOVE blocked during E-STOP
    blocked = client.post(
        "/api/robot/commands",
        json={"action": "MOVE", "parameters": {"direction": "forward"}},
    ).json()
    assert blocked["status"] == "REJECTED"
    assert blocked["error_code"] == "ESTOP_ACTIVE"

    # RESET_ESTOP without operator confirmation rejected
    bad_reset = client.post(
        "/api/robot/commands",
        json={"action": "RESET_ESTOP", "parameters": {"operator_confirmed": False}},
    ).json()
    assert bad_reset["status"] == "REJECTED"

    # Confirmed RESET_ESTOP succeeds
    ok_reset = client.post(
        "/api/robot/commands",
        json={"action": "RESET_ESTOP", "parameters": {"operator_confirmed": True}},
    ).json()
    assert ok_reset["status"] == "COMPLETED"

    # Obstacle detection blocks forward movement
    client.post("/api/robot/simulator/faults", json={"obstacle": True})
    obs = client.post(
        "/api/robot/commands",
        json={"action": "MOVE", "parameters": {"direction": "forward"}},
    ).json()
    assert obs["status"] == "REJECTED"
    assert obs["error_code"] == "OBSTACLE_DETECTED"


def test_simulation_vs_physical_mode_isolation(client):
    # Switch to physical mode without rebuilding anything
    sw = client.post("/api/robot/mode", json={"operating_mode": "physical"})
    assert sw.status_code == 200
    assert sw.json()["operating_mode"] == "physical"

    # Must NOT silently return simulated telemetry when physical hardware is offline
    tel = client.get("/api/robot/telemetry/latest").json()
    assert tel["connected"] is False
    assert tel["telemetry"] is None

    # Physical commands must report ROBOT_OFFLINE
    ack = client.post(
        "/api/robot/commands",
        json={"action": "MOVE", "parameters": {"direction": "forward"}},
    ).json()
    assert ack["status"] == "FAILED"
    assert ack["error_code"] == "ROBOT_OFFLINE"

    # Switching back to simulation restores simulated connectivity cleanly
    sw_back = client.post("/api/robot/mode", json={"operating_mode": "simulation"})
    assert sw_back.status_code == 200
    assert client.get("/api/robot/telemetry/latest").json()["connected"] is True


def test_irrigation_calculation_dry_vs_wet_zones(client):
    dry = client.get("/api/irrigation/calculate/zone-a").json()
    assert dry["irrigation_needed"] is True
    assert dry["recommended_volume_liters"] > 0
    assert dry["estimated_duration_seconds"] > 0
    assert dry["safety_checks"]["within_volume_cap"] is True
    assert dry["safety_checks"]["within_runtime_cap"] is True

    wet = client.get("/api/irrigation/calculate/zone-c").json()
    assert wet["irrigation_needed"] is False
    assert wet["recommended_volume_liters"] == 0.0


def test_milestone_3_end_to_end_flow(client):
    # 1. Connect to simulated robot
    assert client.get("/api/robot/status").json()["status"]["connected"] is True
    # 2. Navigate to dry Zone A
    nav = client.post("/api/robot/navigate", json={"zone_id": "zone-a"})
    assert nav.status_code == 200
    # 3. Collect soil sample & store telemetry
    smp = client.post("/api/soil/sample", json={"zone_id": "zone-a"})
    assert smp.status_code == 200
    sample_data = smp.json()
    assert sample_data["sample"]["sample_id"].startswith("SMP-")
    assert sample_data["analysis"]["condition"] == "DRY"
    # 4. Generate irrigation recommendation
    plan = client.get("/api/irrigation/calculate/zone-a").json()
    assert plan["can_approve"] is True
    # 5. Approve bounded irrigation action
    apr = client.post("/api/irrigation/approve", json={"zone_id": "zone-a", "approved_by": "Al Dhafra Farmer"}).json()
    assert apr["status"] == "APPROVED"
    # 6. Execute approved action & receive ack
    exe = client.post(f"/api/irrigation/execute/{apr['approval_id']}").json()
    assert exe["ack"]["status"] == "COMPLETED"
    assert exe["approval"]["status"] == "COMPLETED"
    assert exe["approval"]["measured_volume_l"] > 0
    # 7. Event recorded in mission history
    events = client.get("/api/missions/events").json()
    event_types = [e["event_type"] for e in events]
    assert "CMD_SAMPLE_SOIL" in event_types
    assert "IRRIGATION_APPROVED" in event_types
    assert "CMD_PUMP_ON" in event_types


def test_plant_vision_and_uncertain_state(client):
    # Capture from simulated rover in Zone A (chlorosis stress profile)
    cap = client.post("/api/plant-health/capture?zone_id=zone-a")
    assert cap.status_code == 200
    body = cap.json()
    assert body["status_classification"] in ("suspected_chlorosis_stress", "suspected_necrotic_lesions", "low_visible_stress")
    assert body["annotated_image_b64"] is not None

    # Upload a dark/blank image -> must return uncertain_or_unsupported
    blank = np.zeros((200, 200, 3), dtype=np.uint8)
    _, buf = cv2.imencode(".jpg", blank)
    up = client.post(
        "/api/plant-health/analyze",
        files={"file": ("dark.jpg", buf.tobytes(), "image/jpeg")},
        data={"zone_id": "zone-a"},
    )
    assert up.status_code == 200
    assert up.json()["status_classification"] == "uncertain_or_unsupported"


def test_bilingual_assistant_and_crop_suitability_and_plain_water_treatment(client):
    # English & Arabic assistant queries
    en = client.post("/api/assistant/query", json={"message": "Should I irrigate zone-a?", "language": "en"}).json()
    assert en["language"] == "en"
    assert en["proposed_action"]["requires_human_approval"] is True
    assert len(en["sources"]) >= 1

    ar = client.post("/api/assistant/query", json={"message": "ما هي أفضل المحاصيل المناسبة؟", "language": "ar"}).json()
    assert ar["language"] == "ar"
    assert "نخيل" in ar["reply"] or "المحاصيل" in ar["reply"]

    # Crop suitability
    crops = client.get("/api/crops/suitability?zone_id=zone-a").json()
    assert len(crops["recommendations"]) >= 4
    assert len(crops["limitations"]) >= 1

    # Precision treatment mission enforces plain_water_only
    trt = client.post(
        "/api/treatments/missions",
        json={"zone_id": "zone-a", "target_x_m": 12.0, "target_y_m": 12.0, "water_volume_ml": 250},
    ).json()
    assert trt["agent_type"] == "plain_water_only"
    done = client.post(f"/api/treatments/missions/{trt['mission_id']}/approve-execute", json={"approved_by": "Farmer"}).json()
    assert done["status"] == "COMPLETED"
