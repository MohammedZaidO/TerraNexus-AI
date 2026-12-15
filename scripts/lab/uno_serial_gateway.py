#!/usr/bin/env python3
"""
Standalone TerraNode UNO USB Serial Gateway CLI.
Useful when running the Arduino Uno on a separate bench USB port or verifying serial JSON
without opening the Arduino IDE Serial Monitor.

Usage:
  python scripts/lab/uno_serial_gateway.py --list
  python scripts/lab/uno_serial_gateway.py --port COM4 --api-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from urllib import request

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    print("ERROR: pyserial is required. Install with: pip install pyserial", file=sys.stderr)
    sys.exit(1)


def main() -> int:
    parser = argparse.ArgumentParser(description="TerraNode UNO USB Serial Gateway")
    parser.add_argument("--list", action="store_true", help="List available COM/serial ports and exit")
    parser.add_argument("--port", default="auto", help="COM port (e.g. COM4, /dev/ttyACM0, or 'auto')")
    parser.add_argument("--baud", type=int, default=115200, help="Baud rate (default: 115200)")
    parser.add_argument("--api-url", default="", help="Optional TerraNexus backend URL to POST readings")
    parser.add_argument("--device-token", default="", help="Optional X-TerraScout-Device-Token header")
    args = parser.parse_args()

    ports = list(list_ports.comports())
    if args.list:
        if not ports:
            print("No serial ports found.")
            return 0
        for p in ports:
            print(f"{p.device:16s}  {p.description}  [{p.hwid}]")
        return 0

    port = args.port
    if port.lower() == "auto":
        if not ports:
            print("ERROR: No USB serial ports detected.", file=sys.stderr)
            return 1
        port = ports[0].device

    print(f"[TerraNode Gateway] Opening {port} at {args.baud} baud (Ctrl+C to stop)...")
    last_seq = -1
    while True:
        try:
            with serial.Serial(port, baudrate=args.baud, timeout=1.0) as ser:
                print(f"[TerraNode Gateway] Connected to {port}.")
                while True:
                    raw = ser.readline()
                    if not raw:
                        continue
                    line = raw.decode("utf-8", errors="ignore").strip()
                    if not line.startswith("{"):
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        print(f"[WARN] Malformed JSON: {line}")
                        continue
                    if data.get("type") == "ack":
                        print(f"[ACK] {data}")
                        continue
                    seq = data.get("sequence_id")
                    if isinstance(seq, int) and seq <= last_seq and data.get("uptime_ms", 999999) > 5000:
                        continue
                    if isinstance(seq, int):
                        last_seq = seq
                    print(f"[UNO #{seq}] soil_raw={data.get('soil_moisture_raw')} soil%={data.get('soil_moisture_percent')} T={data.get('air_temperature_c')}C RH={data.get('air_humidity_percent')}% Q={data.get('sensor_quality')}")
                    if args.api_url:
                        req = request.Request(
                            f"{args.api_url.rstrip('/')}/api/serial/ingest",
                            data=json.dumps({"raw_line": line}).encode("utf-8"),
                            headers={
                                "Content-Type": "application/json",
                                **({"X-TerraScout-Device-Token": args.device_token} if args.device_token else {}),
                            },
                            method="POST",
                        )
                        try:
                            with request.urlopen(req, timeout=3.0):
                                pass
                        except Exception as exc:
                            print(f"[WARN] Backend forward failed: {exc}")
        except KeyboardInterrupt:
            print("\n[TerraNode Gateway] Stopped.")
            return 0
        except Exception as exc:
            print(f"[WARN] Port {port} disconnected ({exc}). Reconnecting in 3s...")
            time.sleep(3.0)


if __name__ == "__main__":
    raise SystemExit(main())
