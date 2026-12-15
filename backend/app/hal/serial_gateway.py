"""
TerraNode UNO USB Serial Gateway (PySerial).

Connects directly to an Arduino Uno running TerraNode_UNO.ino over USB at 115200 baud:
- Automatic COM port discovery (Arduino VID 0x2341, CH340 0x1A86, CP210x 0x10C4, FTDI 0x0403)
- Manual COM port selection, connect, disconnect
- Newline-delimited JSON ingestion with schema validation & duplicate sequence_id filtering
- Laptop UTC timestamp assignment (no RTC required on Uno)
- Sensor failure, uncalibrated & stale-data detection
- Automatic reconnection with bounded backoff
- Historical SQLite persistence in `uno_readings` (strictly isolated from simulated telemetry)
- Two-point relative soil moisture calibration (EEPROM passthrough + backend fallback)
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import csv
import io
import json
import statistics
import threading
import time
from typing import Any

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # pragma: no cover
    serial = None
    list_ports = None

from app.core.database import SessionLocal
from app.models.db_models import UnoSensorReading


ARDUINO_VIDS = {0x2341, 0x2A03, 0x1A86, 0x10C4, 0x0403}
STALE_THRESHOLD_SECONDS = 12.0
DEFAULT_BAUD = 115200


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def list_serial_ports() -> list[dict[str, Any]]:
    """Return available OS serial ports with Arduino Uno likelihood scoring."""
    if list_ports is None:
        return []
    ports = []
    for p in list_ports.comports():
        vid = getattr(p, "vid", None)
        desc = (p.description or "").strip()
        hwid = (p.hwid or "").strip()
        likely_arduino = (
            (vid in ARDUINO_VIDS)
            or ("arduino" in desc.lower())
            or ("ch340" in desc.lower())
            or ("usb-serial" in desc.lower())
            or ("ttyacm" in (p.device or "").lower())
            or ("ttyusb" in (p.device or "").lower())
        )
        ports.append(
            {
                "device": p.device,
                "description": desc or "Serial Port",
                "hwid": hwid,
                "vid": f"0x{vid:04X}" if vid is not None else None,
                "pid": f"0x{p.pid:04X}" if getattr(p, "pid", None) is not None else None,
                "likely_arduino": likely_arduino,
            }
        )
    ports.sort(key=lambda item: (not item["likely_arduino"], item["device"]))
    return ports


@dataclass
class UnoGatewayState:
    connected: bool = False
    reconnecting: bool = False
    is_replay: bool = False
    replay_label: str | None = None
    port: str | None = None
    baudrate: int = DEFAULT_BAUD
    zone_id: str = "zone-b"
    plant_id: str = "T-01"
    device_id: str | None = None
    last_received_at: datetime | None = None
    last_sequence_id: int | None = None
    last_uptime_ms: int | None = None
    total_readings: int = 0
    duplicate_packets: int = 0
    missed_packets: int = 0
    parse_errors: int = 0
    reconnect_attempts: int = 0
    last_error: str | None = None
    last_ack: dict[str, Any] | None = None
    latest_reading: dict[str, Any] | None = None
    calibration_dry_raw: int | None = None
    calibration_wet_raw: int | None = None
    recent_readings: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=240))
    recent_raw_lines: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=15))
    inter_packet_ms: deque[float] = field(default_factory=lambda: deque(maxlen=120))
    adc_median_window: deque[int] = field(default_factory=lambda: deque(maxlen=5))
    # Automated 30-60 minute reliability session recorder
    recording_active: bool = False
    recording_label: str | None = None
    recording_started_at: datetime | None = None
    recording_stopped_at: datetime | None = None
    recording_target_minutes: int = 30
    recording_start_missed: int = 0
    recording_start_duplicates: int = 0
    recording_start_parse_errors: int = 0
    recording_start_reconnects: int = 0
    recorded_samples: list[dict[str, Any]] = field(default_factory=list)


class UnoSerialGateway:
    """Thread-safe PySerial gateway for TerraNode_UNO.ino."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._state = UnoGatewayState()
        self._serial: Any = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def connect(
        self,
        port: str | None = None,
        baudrate: int = DEFAULT_BAUD,
        zone_id: str = "zone-b",
        plant_id: str = "T-01",
    ) -> dict[str, Any]:
        if serial is None:
            raise RuntimeError("pyserial is not installed in the backend environment.")

        selected_port = (port or "").strip()
        if not selected_port or selected_port.lower() == "auto":
            detected = list_serial_ports()
            if not detected:
                raise RuntimeError(
                    "No USB serial COM ports detected. Plug in the Arduino Uno USB data cable and retry."
                )
            selected_port = detected[0]["device"]

        self.disconnect()

        with self._lock:
            self._state.port = selected_port
            self._state.baudrate = baudrate
            self._state.zone_id = zone_id
            self._state.plant_id = plant_id
            self._state.last_error = None
            self._state.reconnecting = False
            self._stop_event.clear()

        # Verify port can be opened immediately so caller gets clear feedback
        try:
            ser = serial.Serial(selected_port, baudrate=baudrate, timeout=1.0, write_timeout=1.0)
        except Exception as exc:
            with self._lock:
                self._state.connected = False
                self._state.last_error = (
                    f"Could not open {selected_port}: {exc}. "
                    "Close Arduino IDE Serial Monitor if it is open on this port."
                )
            raise RuntimeError(self._state.last_error) from exc

        with self._lock:
            self._serial = ser
            self._state.connected = True
            self._state.is_replay = False
            self._state.replay_label = None
            self._state.reconnect_attempts = 0
            self._state.last_sequence_id = None
            self._state.last_uptime_ms = None

        self._thread = threading.Thread(target=self._reader_loop, name="terranode-uno-serial", daemon=True)
        self._thread.start()
        return self.get_status()

    def disconnect(self) -> dict[str, Any]:
        self._stop_event.set()
        with self._lock:
            ser = self._serial
            self._serial = None
            self._state.connected = False
            self._state.reconnecting = False
        if ser is not None:
            try:
                ser.close()
            except Exception:
                pass
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.5)
        self._thread = None
        return self.get_status()

    def send_command(self, command: str) -> dict[str, Any]:
        cmd = command.strip()
        if not cmd:
            raise ValueError("Empty serial command")
        with self._lock:
            if not self._serial or not self._state.connected:
                raise RuntimeError("Arduino Uno is not connected over USB serial.")
            self._serial.write((cmd + "\n").encode("utf-8"))
            self._serial.flush()
        return {"sent": True, "command": cmd, "port": self._state.port}

    def set_software_calibration(self, dry_raw: int, wet_raw: int, send_to_uno: bool = True) -> dict[str, Any]:
        if dry_raw == wet_raw or not (0 <= dry_raw <= 1023) or not (0 <= wet_raw <= 1023):
            raise ValueError("dry_raw and wet_raw must be distinct integers in [0, 1023].")
        with self._lock:
            self._state.calibration_dry_raw = int(dry_raw)
            self._state.calibration_wet_raw = int(wet_raw)
            connected = self._state.connected and self._serial is not None
        sent_uno = False
        if send_to_uno and connected:
            try:
                self.send_command(f"CAL_DRY:{dry_raw}")
                time.sleep(0.15)
                self.send_command(f"CAL_WET:{wet_raw}")
                sent_uno = True
            except Exception:
                sent_uno = False
        return {
            "dry_raw": dry_raw,
            "wet_raw": wet_raw,
            "sent_to_uno_eeprom": sent_uno,
            "calibration_basis": "relative_two_point_adc",
            "warning": "Relative soil moisture calibration (0-100%) is not volumetric water content (VWC) without gravimetric soil lab calibration.",
        }

    def ingest_raw_line(self, raw_line: str, persist: bool = True) -> dict[str, Any] | None:
        """Validate, deduplicate, timestamp, and persist one NDJSON line from TerraNode_UNO.ino."""
        line = raw_line.strip()
        if not line:
            return None
        with self._lock:
            self._state.recent_raw_lines.append({"received_at": _utcnow().isoformat(), "raw": line[:400]})
        if not line.startswith("{"):
            return None
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            with self._lock:
                self._state.parse_errors += 1
                self._state.last_error = f"Malformed JSON line: {exc}"
            return None

        if not isinstance(payload, dict):
            return None

        # Handle ACK / BOOT control messages cleanly
        if payload.get("type") == "ack":
            with self._lock:
                self._state.last_ack = {**payload, "received_at": _utcnow().isoformat()}
                if isinstance(payload.get("dry_raw"), int) and isinstance(payload.get("wet_raw"), int):
                    self._state.calibration_dry_raw = payload["dry_raw"]
                    self._state.calibration_wet_raw = payload["wet_raw"]
            return None

        # Validate telemetry schema
        schema_version = str(payload.get("schema_version") or "2.0-uno")
        device_id = str(payload.get("device_id") or "terranode-uno-01")
        seq = payload.get("sequence_id")
        uptime_ms = payload.get("uptime_ms")
        if not isinstance(seq, int) or seq < 0:
            with self._lock:
                self._state.parse_errors += 1
            return None

        now = _utcnow()
        with self._lock:
            # Reset duplicate tracker if Uno rebooted (uptime dropped)
            if (
                isinstance(uptime_ms, int)
                and self._state.last_uptime_ms is not None
                and uptime_ms < self._state.last_uptime_ms
            ):
                self._state.last_sequence_id = None

            if self._state.last_sequence_id is not None and seq <= self._state.last_sequence_id:
                self._state.duplicate_packets += 1
                return None

            if self._state.last_sequence_id is not None and seq > self._state.last_sequence_id + 1:
                gap = seq - self._state.last_sequence_id - 1
                if gap <= 500:
                    self._state.missed_packets += gap

            if self._state.last_received_at is not None:
                dt_ms = (now - self._state.last_received_at).total_seconds() * 1000.0
                if 50.0 <= dt_ms <= 60000.0:
                    self._state.inter_packet_ms.append(round(dt_ms, 1))

            self._state.last_sequence_id = seq
            if isinstance(uptime_ms, int):
                self._state.last_uptime_ms = uptime_ms
            self._state.device_id = device_id
            zone_id = self._state.zone_id
            plant_id = self._state.plant_id
            dry_raw = self._state.calibration_dry_raw
            wet_raw = self._state.calibration_wet_raw

        soil_raw = payload.get("soil_moisture_raw")
        soil_raw = int(soil_raw) if isinstance(soil_raw, (int, float)) and 0 <= soil_raw <= 1023 else None

        soil_raw_median: int | None = None
        if soil_raw is not None:
            with self._lock:
                self._state.adc_median_window.append(soil_raw)
                soil_raw_median = int(round(statistics.median(self._state.adc_median_window)))

        # Treat extreme ADC rail values as potential faults, never definitive proof of disconnect
        potential_sensor_fault = False
        potential_fault_reason: str | None = None
        if soil_raw is not None and (soil_raw <= 5 or soil_raw >= 1018):
            potential_sensor_fault = True
            potential_fault_reason = (
                f"Soil ADC near rail ({soil_raw}/1023) — potential open/short circuit or very dry air; "
                "inspect probe wiring (not definitive proof of disconnect)."
            )

        soil_pct = payload.get("soil_moisture_percent")
        soil_pct = round(float(soil_pct), 1) if isinstance(soil_pct, (int, float)) else None
        calibrated = soil_pct is not None

        # Software calibration fallback when Uno EEPROM has not been calibrated yet
        if soil_pct is None and soil_raw is not None and dry_raw is not None and wet_raw is not None and dry_raw != wet_raw:
            pct = ((dry_raw - soil_raw) / float(dry_raw - wet_raw)) * 100.0
            soil_pct = round(max(0.0, min(100.0, pct)), 1)
            calibrated = True

        temp_c = payload.get("air_temperature_c")
        temp_c = round(float(temp_c), 1) if isinstance(temp_c, (int, float)) and -40.0 <= temp_c <= 85.0 else None

        hum_pct = payload.get("air_humidity_percent")
        hum_pct = round(float(hum_pct), 1) if isinstance(hum_pct, (int, float)) and 0.0 <= hum_pct <= 100.0 else None

        light_raw = payload.get("light_raw")
        light_raw = int(light_raw) if isinstance(light_raw, (int, float)) and 0 <= light_raw <= 1023 else None

        water_raw = payload.get("water_level_raw")
        water_raw = int(water_raw) if isinstance(water_raw, (int, float)) and 0 <= water_raw <= 1023 else None

        quality = str(payload.get("sensor_quality") or "OK").upper()
        if temp_c is None or hum_pct is None:
            quality = "DEGRADED" if soil_raw is not None else "FAULT"
        elif not calibrated and quality == "OK":
            quality = "UNCALIBRATED"
        elif calibrated and quality == "UNCALIBRATED":
            quality = "OK"

        # Compute Air VPD (kPa) from measured temperature & humidity only (never fabricate)
        vpd_kpa = None
        if temp_c is not None and hum_pct is not None:
            import math
            svp = 0.6108 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
            vpd_kpa = round(max(0.0, svp * (1.0 - hum_pct / 100.0)), 3)

        record = {
            "schema_version": schema_version,
            "device_id": device_id,
            "zone_id": zone_id,
            "plant_id": plant_id,
            "sequence_id": seq,
            "uptime_ms": int(uptime_ms) if isinstance(uptime_ms, int) else None,
            "received_at": now.isoformat(),
            "data_source": "real_hardware_uno_usb",
            "is_simulated": False,
            "soil_moisture_raw": soil_raw,
            "soil_moisture_raw_median": soil_raw_median,
            "soil_moisture_percent": soil_pct,
            "soil_moisture_calibrated": calibrated,
            "potential_sensor_fault": potential_sensor_fault,
            "potential_fault_reason": potential_fault_reason,
            "air_temperature_c": temp_c,
            "air_humidity_percent": hum_pct,
            "air_vpd_kpa": vpd_kpa,
            "light_raw": light_raw,
            "water_level_raw": water_raw,
            "sensor_quality": quality,
        }

        with self._lock:
            self._state.last_received_at = now
            self._state.total_readings += 1
            self._state.latest_reading = record
            self._state.recent_readings.append(record)
            if self._state.recording_active and self._state.recording_started_at is not None:
                elapsed_s = (now - self._state.recording_started_at).total_seconds()
                if elapsed_s <= self._state.recording_target_minutes * 60:
                    self._state.recorded_samples.append(dict(record))
                else:
                    self._state.recording_active = False
                    self._state.recording_stopped_at = now

        if persist:
            db = SessionLocal()
            try:
                db.add(
                    UnoSensorReading(
                        device_id=device_id,
                        zone_id=zone_id,
                        plant_id=plant_id,
                        schema_version=schema_version,
                        sequence_id=seq,
                        uptime_ms=record["uptime_ms"],
                        timestamp=now,
                        data_source="real_hardware_uno_usb",
                        soil_moisture_raw=soil_raw,
                        soil_moisture_percent=soil_pct,
                        air_temperature_c=temp_c,
                        air_humidity_percent=hum_pct,
                        air_vpd_kpa=vpd_kpa,
                        light_raw=light_raw,
                        water_level_raw=water_raw,
                        sensor_quality=quality,
                    )
                )
                db.commit()
            except Exception as exc:
                db.rollback()
                with self._lock:
                    self._state.last_error = f"DB persist warning: {exc}"
            finally:
                db.close()

        return record

    def _reader_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                ser = self._serial
                port = self._state.port
                baud = self._state.baudrate

            if ser is None:
                # Reconnect loop
                if not port or self._stop_event.is_set():
                    break
                with self._lock:
                    self._state.reconnecting = True
                    self._state.reconnect_attempts += 1
                try:
                    new_ser = serial.Serial(port, baudrate=baud, timeout=1.0, write_timeout=1.0)
                    with self._lock:
                        self._serial = new_ser
                        self._state.connected = True
                        self._state.reconnecting = False
                        self._state.last_error = None
                        self._state.last_sequence_id = None
                    continue
                except Exception as exc:
                    with self._lock:
                        self._state.last_error = f"Reconnecting to {port} failed: {exc}"
                    self._stop_event.wait(3.0)
                    continue

            try:
                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="ignore")
                self.ingest_raw_line(line, persist=True)
            except Exception as exc:
                with self._lock:
                    self._state.connected = False
                    self._state.last_error = f"Serial link dropped on {port}: {exc}"
                    try:
                        ser.close()
                    except Exception:
                        pass
                    self._serial = None
                self._stop_event.wait(2.0)

    def load_recorded_evidence(self, evidence_path: str | None = None) -> dict[str, Any]:
        """Load verified recorded physical COM6 session for reproducible demo replay (never claims live USB)."""
        from pathlib import Path
        from app.engines.environmental import compute_vpd_kpa

        if evidence_path is None:
            default_path = Path(__file__).resolve().parents[3] / "evidence" / "TerraNexus_AI_Physical_Evidence.json"
            evidence_path = str(default_path)
        payload = json.loads(Path(evidence_path).read_text(encoding="utf-8"))
        hw = payload["hardware_profile"]
        summary = payload["verified_session_summary"]
        snap = summary["snapshot_reading"]
        raw_b = payload.get("recorded_raw_ndjson_capture_session_b", {})
        seq_a = payload.get("recorded_sequential_observations_session_a", [])

        self.disconnect()
        with self._lock:
            self._state.connected = False
            self._state.reconnecting = False
            self._state.is_replay = True
            self._state.replay_label = payload.get("label", "RECORDED PHYSICAL HARDWARE SESSION — COM6")
            self._state.port = hw.get("port", "COM6")
            self._state.baudrate = int(hw.get("baudrate", DEFAULT_BAUD))
            self._state.zone_id = hw.get("assigned_zone_id", "zone-b")
            self._state.plant_id = hw.get("assigned_plant_id", "T-01")
            self._state.device_id = hw.get("device_id", "terranode-uno-01")
            self._state.total_readings = int(summary.get("received_packets", 34))
            self._state.duplicate_packets = int(summary.get("duplicate_packets", 0))
            self._state.parse_errors = int(summary.get("parse_errors", 0))
            self._state.reconnect_attempts = int(summary.get("reconnect_attempts", 0))
            self._state.calibration_dry_raw = None
            self._state.calibration_wet_raw = None
            self._state.last_error = None
            self._state.last_ack = raw_b.get("boot_ack")
            self._state.recent_readings.clear()
            self._state.recent_raw_lines.clear()

            for frame in raw_b.get("frames", []):
                self._state.recent_raw_lines.append(
                    {
                        "received_at": frame["received_at"],
                        "raw": json.dumps({k: v for k, v in frame.items() if k != "received_at"}),
                    }
                )

            for obs in seq_a:
                vpd = compute_vpd_kpa(obs["air_temperature_c"], obs["air_humidity_percent"])
                self._state.recent_readings.append(
                    {
                        "device_id": self._state.device_id,
                        "zone_id": self._state.zone_id,
                        "plant_id": self._state.plant_id,
                        "sequence_id": obs["sequence_id"],
                        "soil_moisture_raw": obs["soil_moisture_raw"],
                        "soil_moisture_percent": None,
                        "soil_moisture_calibrated": False,
                        "air_temperature_c": obs["air_temperature_c"],
                        "air_humidity_percent": obs["air_humidity_percent"],
                        "air_vpd_kpa": vpd,
                        "light_raw": None,
                        "water_level_raw": None,
                        "sensor_quality": obs.get("sensor_quality", "UNCALIBRATED"),
                        "data_source": "recorded_physical_hardware_com6",
                        "is_simulated": False,
                        "is_replay": True,
                        "received_at": None,
                    }
                )

            snap_vpd = compute_vpd_kpa(snap["air_temperature_c"], snap["air_humidity_percent"])
            latest = {
                "device_id": self._state.device_id,
                "zone_id": self._state.zone_id,
                "plant_id": self._state.plant_id,
                "sequence_id": 34,
                "soil_moisture_raw": snap["soil_moisture_raw"],
                "soil_moisture_percent": None,
                "soil_moisture_calibrated": False,
                "air_temperature_c": snap["air_temperature_c"],
                "air_humidity_percent": snap["air_humidity_percent"],
                "air_vpd_kpa": snap_vpd,
                "light_raw": None,
                "water_level_raw": None,
                "sensor_quality": snap.get("sensor_quality", "UNCALIBRATED"),
                "data_source": "recorded_physical_hardware_com6",
                "is_simulated": False,
                "is_replay": True,
                "observed_freshness_seconds": summary.get("observed_freshness_seconds", 1.0),
                "received_at": None,
            }
            self._state.latest_reading = latest
            self._state.recent_readings.append(latest)
            self._state.last_received_at = None
        return self.get_status()

    def clear_recorded_evidence(self) -> dict[str, Any]:
        with self._lock:
            self._state.is_replay = False
            self._state.replay_label = None
            self._state.latest_reading = None
            self._state.recent_readings.clear()
            self._state.recent_raw_lines.clear()
            self._state.total_readings = 0
            self._state.last_ack = None
        return self.get_status()

    def start_recording(self, label: str = "COM6 Reliability Run", duration_minutes: int = 30) -> dict[str, Any]:
        dur = max(1, min(120, int(duration_minutes)))
        with self._lock:
            self._state.recording_active = True
            self._state.recording_label = label.strip() or "COM6 Reliability Run"
            self._state.recording_started_at = _utcnow()
            self._state.recording_stopped_at = None
            self._state.recording_target_minutes = dur
            self._state.recording_start_missed = self._state.missed_packets
            self._state.recording_start_duplicates = self._state.duplicate_packets
            self._state.recording_start_parse_errors = self._state.parse_errors
            self._state.recording_start_reconnects = self._state.reconnect_attempts
            self._state.recorded_samples = []
        return self.get_recording_status()

    def stop_recording(self) -> dict[str, Any]:
        with self._lock:
            if self._state.recording_active:
                self._state.recording_active = False
                self._state.recording_stopped_at = _utcnow()
        return self.get_recording_status()

    def get_recording_status(self) -> dict[str, Any]:
        with self._lock:
            now = _utcnow()
            started = self._state.recording_started_at
            stopped = self._state.recording_stopped_at
            if self._state.recording_active and started is not None:
                elapsed_s = (now - started).total_seconds()
                if elapsed_s >= self._state.recording_target_minutes * 60:
                    self._state.recording_active = False
                    self._state.recording_stopped_at = now
                    stopped = now
            end_ref = stopped if (not self._state.recording_active and stopped is not None) else now
            elapsed_s = round((end_ref - started).total_seconds(), 1) if started is not None else 0.0
            samples = list(self._state.recorded_samples)
            missed_delta = max(0, self._state.missed_packets - self._state.recording_start_missed)
            dup_delta = max(0, self._state.duplicate_packets - self._state.recording_start_duplicates)
            err_delta = max(0, self._state.parse_errors - self._state.recording_start_parse_errors)
            rec_delta = max(0, self._state.reconnect_attempts - self._state.recording_start_reconnects)
            adcs = [s["soil_moisture_raw"] for s in samples if s.get("soil_moisture_raw") is not None]
            temps = [s["air_temperature_c"] for s in samples if s.get("air_temperature_c") is not None]
            hums = [s["air_humidity_percent"] for s in samples if s.get("air_humidity_percent") is not None]
            vpds = [s["air_vpd_kpa"] for s in samples if s.get("air_vpd_kpa") is not None]
            faults = sum(1 for s in samples if s.get("potential_sensor_fault"))
            total_expected = len(samples) + missed_delta
            loss_pct = round((missed_delta / total_expected) * 100.0, 2) if total_expected > 0 else 0.0
            intervals = list(self._state.inter_packet_ms)
            mean_iv = round(statistics.mean(intervals), 1) if intervals else None
            jitter = round(statistics.pstdev(intervals), 1) if len(intervals) >= 2 else 0.0 if intervals else None
            return {
                "active": self._state.recording_active,
                "label": self._state.recording_label,
                "started_at": started.isoformat() if started else None,
                "stopped_at": stopped.isoformat() if stopped else None,
                "target_minutes": self._state.recording_target_minutes,
                "elapsed_seconds": elapsed_s,
                "sample_count": len(samples),
                "missed_packets": missed_delta,
                "packet_loss_percent": loss_pct,
                "duplicate_packets": dup_delta,
                "parse_errors": err_delta,
                "reconnects": rec_delta,
                "potential_fault_samples": faults,
                "mean_interval_ms": mean_iv,
                "jitter_ms": jitter,
                "adc_stats": {
                    "min": min(adcs) if adcs else None,
                    "median": round(statistics.median(adcs), 1) if adcs else None,
                    "max": max(adcs) if adcs else None,
                    "std": round(statistics.pstdev(adcs), 2) if len(adcs) >= 2 else (0.0 if adcs else None),
                },
                "temp_c_mean": round(statistics.mean(temps), 2) if temps else None,
                "humidity_pct_mean": round(statistics.mean(hums), 2) if hums else None,
                "vpd_kpa_mean": round(statistics.mean(vpds), 3) if vpds else None,
                "disclaimer": "Genuine recorded physical samples only; relative soil moisture is not volumetric water content (VWC).",
            }

    def export_recording_csv(self) -> str:
        with self._lock:
            samples = list(self._state.recorded_samples)
        buf = io.StringIO()
        fields = [
            "received_at", "device_id", "zone_id", "plant_id", "sequence_id", "uptime_ms",
            "soil_moisture_raw", "soil_moisture_raw_median", "soil_moisture_percent",
            "air_temperature_c", "air_humidity_percent", "air_vpd_kpa",
            "sensor_quality", "potential_sensor_fault", "data_source",
        ]
        writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in samples:
            writer.writerow(row)
        return buf.getvalue()

    def export_recording_json(self) -> dict[str, Any]:
        status = self.get_recording_status()
        with self._lock:
            samples = list(self._state.recorded_samples)
            cal = {
                "dry_raw": self._state.calibration_dry_raw,
                "wet_raw": self._state.calibration_wet_raw,
                "calibrated": (
                    self._state.calibration_dry_raw is not None
                    and self._state.calibration_wet_raw is not None
                    and self._state.calibration_dry_raw != self._state.calibration_wet_raw
                ),
            }
        return {
            "summary": status,
            "calibration": cal,
            "samples": samples,
        }

    def verify_eeprom_calibration(self) -> dict[str, Any]:
        """Send PING to Uno and verify whether Uno EEPROM matches backend calibration."""
        if not self._state.connected or self._serial is None:
            return {
                "verified": False,
                "connected": False,
                "reason": "Connect Arduino Uno over USB first to query EEPROM via PING.",
                "backend_calibration": {
                    "dry_raw": self._state.calibration_dry_raw,
                    "wet_raw": self._state.calibration_wet_raw,
                },
                "uno_eeprom_ack": self._state.last_ack,
            }
        self.send_command("PING")
        time.sleep(0.45)
        with self._lock:
            ack = self._state.last_ack
            b_dry = self._state.calibration_dry_raw
            b_wet = self._state.calibration_wet_raw
        u_dry = ack.get("dry_raw") if isinstance(ack, dict) else None
        u_wet = ack.get("wet_raw") if isinstance(ack, dict) else None
        u_cal = bool(ack.get("calibrated")) if isinstance(ack, dict) else False
        matched = u_cal and u_dry is not None and u_wet is not None and (b_dry is None or (u_dry == b_dry and u_wet == b_wet))
        return {
            "verified": matched,
            "connected": True,
            "uno_calibrated": u_cal,
            "uno_dry_raw": u_dry,
            "uno_wet_raw": u_wet,
            "backend_dry_raw": b_dry,
            "backend_wet_raw": b_wet,
            "last_ack": ack,
            "note": (
                "EEPROM calibration persisted and verified via PING ACK."
                if matched
                else "Uno EEPROM does not yet hold matching dry/wet calibration values; save calibration and retry."
            ),
        }

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            now = _utcnow()
            age_s = (
                round((now - self._state.last_received_at).total_seconds(), 1)
                if self._state.last_received_at is not None
                else None
            )
            stale = age_s is None or age_s > STALE_THRESHOLD_SECONDS
            if self._state.connected:
                source = "real_hardware_uno_usb"
            elif self._state.is_replay:
                source = "recorded_physical_hardware_com6"
            else:
                source = "disconnected"
            total_expected = self._state.total_readings + self._state.missed_packets
            loss_pct = (
                round((self._state.missed_packets / total_expected) * 100.0, 2)
                if total_expected > 0
                else 0.0
            )
            intervals = list(self._state.inter_packet_ms)
            mean_iv = round(statistics.mean(intervals), 1) if intervals else None
            jitter_ms = round(statistics.pstdev(intervals), 1) if len(intervals) >= 2 else (0.0 if intervals else None)
            latest = self._state.latest_reading
            return {
                "connected": self._state.connected,
                "reconnecting": self._state.reconnecting,
                "is_replay": self._state.is_replay,
                "replay_label": self._state.replay_label,
                "port": self._state.port,
                "baudrate": self._state.baudrate,
                "zone_id": self._state.zone_id,
                "plant_id": self._state.plant_id,
                "device_id": self._state.device_id,
                "data_source": source,
                "is_simulated": False,
                "freshness_seconds": age_s,
                "is_stale": stale,
                "total_readings": self._state.total_readings,
                "duplicate_packets": self._state.duplicate_packets,
                "missed_packets": self._state.missed_packets,
                "packet_loss_percent": loss_pct,
                "mean_interval_ms": mean_iv,
                "jitter_ms": jitter_ms,
                "parse_errors": self._state.parse_errors,
                "reconnect_attempts": self._state.reconnect_attempts,
                "potential_sensor_fault": bool(latest.get("potential_sensor_fault")) if isinstance(latest, dict) else False,
                "potential_fault_reason": latest.get("potential_fault_reason") if isinstance(latest, dict) else None,
                "recording_active": self._state.recording_active,
                "recording_sample_count": len(self._state.recorded_samples),
                "calibration": {
                    "dry_raw": self._state.calibration_dry_raw,
                    "wet_raw": self._state.calibration_wet_raw,
                    "calibrated": (
                        self._state.calibration_dry_raw is not None
                        and self._state.calibration_wet_raw is not None
                        and self._state.calibration_dry_raw != self._state.calibration_wet_raw
                    ),
                },
                "last_error": self._state.last_error,
                "last_ack": self._state.last_ack,
                "latest_reading": self._state.latest_reading,
                "recent_raw_lines": list(self._state.recent_raw_lines),
            }


uno_gateway = UnoSerialGateway()
