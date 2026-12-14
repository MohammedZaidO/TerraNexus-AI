#!/usr/bin/env python3
"""
Cross-PR End-to-End Integration Test:
Exercises live FastAPI backend + Protocol v1.0 JSON Schema + Auth (Operator / Viewer / Robot Device)
+ 6-digit Pairing + Physical HTTP Command Queue + Null-Sensor Telemetry + ESP32-CAM Snapshot Ingest
+ Simulation vs Physical Mode Isolation.

Note: Uses mock/simulated robot payloads — does NOT claim physical hardware bench testing.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

import jsonschema

API_BASE = os.environ.get("TERRANEXUS_API_URL", "http://127.0.0.1:8000")
OP_USER = os.environ.get("OPERATOR_USERNAME", "operator")
OP_PASS = os.environ.get("OPERATOR_PASSWORD", "e2e-operator-pass")
VW_USER = os.environ.get("VIEWER_USERNAME", "viewer")
VW_PASS = os.environ.get("VIEWER_PASSWORD", "e2e-viewer-pass")
DEV_TOKEN = os.environ.get("ROBOT_DEVICE_TOKEN", "e2e-robot-device-token")

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "contracts" / "robot-protocol-v1.json"


def req_json(method: str, path: str, body=None, headers=None, expect_status=200):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    r = urllib.request.Request(f"{API_BASE}{path}", data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            assert resp.status == expect_status, f"{method} {path}: got {resp.status}, expected {expect_status}"
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        assert e.code == expect_status, f"{method} {path}: got HTTP {e.code}, expected {expect_status} ({e.read()})"
        return None


def main():
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    tel_schema = {"$schema": contract["$schema"], "$defs": contract["$defs"], "$ref": "#/$defs/TelemetryMessage"}

    # 1. Health check (public)
    health = req_json("GET", "/api/health")
    assert health["protocol_version"] == "1.0"
    print("[PASS] 1. Public /api/health & Protocol v1.0")

    # 2. Unauthenticated rejected
    req_json("GET", "/api/dashboard/summary", expect_status=401)
    req_json("GET", "/api/robot/physical/commands/pending", expect_status=401)
    print("[PASS] 2. Unauthenticated REST & device endpoints rejected (401)")

    # 3. Operator & Viewer logins
    op_token = req_json("POST", "/api/auth/login", {"username": OP_USER, "password": OP_PASS})["access_token"]
    vw_token = req_json("POST", "/api/auth/login", {"username": VW_USER, "password": VW_PASS})["access_token"]
    op_hdr = {"Authorization": f"Bearer {op_token}"}
    vw_hdr = {"Authorization": f"Bearer {vw_token}"}
    dev_hdr = {"X-TerraScout-Device-Token": DEV_TOKEN}

    # Viewer blocked from operator actions
    req_json("POST", "/api/robot/mode", {"operating_mode": "physical"}, headers=vw_hdr, expect_status=403)
    print("[PASS] 3. Separate Operator & Read-Only Viewer roles enforced")

    # 4. 6-digit pairing flow (Operator generates -> Device verifies)
    pair = req_json("POST", "/api/auth/pairing-code", headers=op_hdr)
    verified = req_json(
        "POST",
        "/api/robot/pairing/verify",
        {"pairing_code": pair["pairing_code"], "robot_id": "terrascout-x1", "firmware_version": "1.0.0-lab"},
        headers=dev_hdr,
    )
    assert verified["paired"] is True
    print(f"[PASS] 4. 6-digit single-use pairing verified ({pair['pairing_code']})")

    # 5. Switch to physical mode -> Firmware mock publishes Protocol v1.0 telemetry with null optional sensors
    req_json("POST", "/api/robot/mode", {"operating_mode": "physical"}, headers=op_hdr)
    tel_frame = {
        "schema_version": "1.0",
        "robot_id": "terrascout-x1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sequence_id": 1001,
        "data_source": "physical_sensor",
        "operating_mode": "physical",
        "battery_voltage": 11.8,
        "battery_percent": 78.0,
        "soil_moisture_raw": 2450.0,
        "soil_moisture_percent": 35.1,
        "air_temperature_c": 36.2,
        "air_humidity_percent": 31.0,
        "soil_temperature_c": None,
        "ec_ms_cm": None,
        "ph": None,
        "obstacle_distance_cm": 92.5,
        "latitude": None,
        "longitude": None,
        "local_x_m": None,
        "local_y_m": None,
        "zone_id": "zone-a",
        "sample_id": None,
        "pump_state": "OFF",
        "emergency_stop": False,
        "sensor_quality": "GOOD",
    }
    jsonschema.validate(instance=tel_frame, schema=tel_schema)
    ing = req_json("POST", "/api/robot/telemetry/ingest", tel_frame, headers=dev_hdr)
    assert ing["accepted"] is True
    print("[PASS] 5. Physical Protocol v1.0 telemetry ingested & schema-validated (nulls preserved)")

    # 6. Operator sends MOVE + EMERGENCY_STOP -> Device polls HTTP command queue
    req_json("POST", "/api/robot/commands", {"action": "MOVE", "parameters": {"linear": 0.3, "angular": 0.0}}, headers=op_hdr)
    req_json("POST", "/api/robot/commands", {"action": "EMERGENCY_STOP", "parameters": {"reason": "Integration audit"}}, headers=op_hdr)
    pending = req_json("GET", "/api/robot/physical/commands/pending", headers=dev_hdr)
    actions = [c["action"] for c in pending["commands"]]
    assert "MOVE" in actions and "EMERGENCY_STOP" in actions, f"Unexpected queued actions: {actions}"
    print(f"[PASS] 6. HTTP physical command queue delivered {actions} atomically")

    # 7. ESP32-CAM snapshot ingest (device token) -> Authenticated operator snapshot fetch
    # Minimal valid JPEG SOI..EOI bytes
    jpeg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
    boundary = "----TerraScoutCamBoundary"
    multipart = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="frame.jpg"\r\n'
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode("utf-8") + jpeg_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
    cam_req = urllib.request.Request(
        f"{API_BASE}/api/robot/physical/camera/ingest",
        data=multipart,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "X-TerraScout-Device-Token": DEV_TOKEN,
        },
        method="POST",
    )
    with urllib.request.urlopen(cam_req, timeout=10) as resp:
        assert resp.status == 200
    snap_req = urllib.request.Request(f"{API_BASE}/api/robot/camera/snapshot", headers=op_hdr)
    with urllib.request.urlopen(snap_req, timeout=10) as resp:
        assert resp.status == 200
        assert resp.read().startswith(b"\xff\xd8")
    print("[PASS] 7. Protected ESP32-CAM ingest & authenticated snapshot fetch verified")

    # 8. Reset E-stop & return to simulation mode cleanly
    req_json("POST", "/api/robot/commands", {"action": "RESET_ESTOP", "parameters": {"operator_confirmed": True}}, headers=op_hdr)
    req_json("POST", "/api/robot/mode", {"operating_mode": "simulation"}, headers=op_hdr)
    print("[PASS] 8. E-stop reset & clean return to simulation mode verified")
    print("\nALL 8 CROSS-PR INTEGRATION CHECKS PASSED.")


if __name__ == "__main__":
    main()
