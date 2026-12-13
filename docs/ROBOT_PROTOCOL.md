# TerraNexus AI — Shared Robot Communication Protocol (v1.0)

Protocol Version: `1.0`  
Canonical JSON Schema: `contracts/robot-protocol-v1.json`  
Target Robot: **TerraScout X1** (physical ESP32 / Raspberry Pi hardware and deterministic simulator)

## 1. Design Principles

1. **Identical Contract for Physical and Simulated Robots**: Both `SimulatedRobotAdapter` and `PhysicalRobotAdapter` implement the exact same v1.0 message schemas. Switching between simulation and physical hardware never requires rebuilding the frontend.
2. **Strict Missing-Value Semantics**: Any sensor channel that is disconnected, uncalibrated, not installed, or faulted **MUST** be serialized as JSON `null`. Substituting `0` or fabricated values is strictly forbidden.
3. **Never Silently Fall Back**: When `operating_mode` is `"physical"` and the hardware disconnects or faults, the system reports an offline/fault state and never silently substitutes simulated telemetry.
4. **Never Retain Actuator Commands**: MQTT `retain` MUST be `false` on all command topics, especially movement (`MOVE`, `SET_SPEED`, `SET_SERVO`) and irrigation (`PUMP_ON`).
5. **Human-in-the-Loop Safety**: LLMs never issue commands directly. Actuated irrigation and treatment commands require a valid `approval_id` and non-expired `expires_at` timestamp, enforced by the deterministic safety gateway.

## 2. MQTT Topic Structure

All topics share the prefix `terranexus/v1/robots/{robot_id}`:

| Topic | Direction | QoS | Retain | Purpose |
|---|---|---|---|---|
| `terranexus/v1/robots/{robot_id}/telemetry` | Robot → Server | 0 | `false` | Periodic & on-demand sensor telemetry frames |
| `terranexus/v1/robots/{robot_id}/commands` | Server → Robot | 1 | `false` | Bounded, expiring robot commands |
| `terranexus/v1/robots/{robot_id}/acks` | Robot → Server | 1 | `false` | Command lifecycle acknowledgements |
| `terranexus/v1/robots/{robot_id}/events` | Robot → Server | 1 | `false` | Asynchronous alerts (obstacle, E-stop, fault) |
| `terranexus/v1/robots/{robot_id}/status` | Robot → Server | 1 | `true` | Connection presence & MQTT Last Will (LWT) |

HTTP/WebSocket fallback endpoints on the FastAPI backend mirror these exact payloads when an MQTT broker is not deployed.

## 3. Telemetry Schema

Every telemetry frame carries `schema_version: "1.0"` and all 25 required keys (with `null` for unavailable readings):

| Field | Type | Notes |
|---|---|---|
| `schema_version` | `"1.0"` | Fixed protocol version |
| `robot_id` | `string` | Unique rover identifier (e.g. `terrascout-x1`) |
| `timestamp` | `ISO-8601 UTC` | Generation timestamp on robot |
| `sequence_id` | `integer >= 0` | Monotonic per-boot counter for deduplication |
| `data_source` | `physical_sensor \| simulated \| manual_entry` | Explicit provenance |
| `operating_mode` | `simulation \| physical` | Active mode isolation tag |
| `battery_voltage` | `number \| null` | Volts (0–60 V) |
| `battery_percent` | `number \| null` | Percentage (0–100%) |
| `soil_moisture_raw` | `number \| null` | Raw ADC count (0–4095) |
| `soil_moisture_percent` | `number \| null` | Calibrated volumetric/relative moisture (0–100%) |
| `air_temperature_c` | `number \| null` | °C |
| `air_humidity_percent` | `number \| null` | % RH |
| `soil_temperature_c` | `number \| null` | °C |
| `ec_ms_cm` | `number \| null` | Water/soil EC in mS/cm (salinity risk indicator) |
| `ph` | `number \| null` | Soil pH (0–14) — `null` when probe not installed |
| `obstacle_distance_cm` | `number \| null` | Ultrasonic/ToF front distance in cm |
| `latitude` | `number \| null` | WGS84 latitude (Al Dhafra ~23.13°N) |
| `longitude` | `number \| null` | WGS84 longitude (Al Dhafra ~53.77°E) |
| `local_x_m` | `number \| null` | Farm local coordinate X in meters |
| `local_y_m` | `number \| null` | Farm local coordinate Y in meters |
| `zone_id` | `string \| null` | Active farm zone identifier |
| `sample_id` | `string \| null` | Associated soil sample ID if captured during sampling |
| `pump_state` | `OFF \| ON \| FAULT \| UNKNOWN` | Current irrigation pump state |
| `emergency_stop` | `boolean` | `true` when hardware or software E-stop is latched |
| `sensor_quality` | `GOOD \| DEGRADED \| STALE \| FAULT \| UNAVAILABLE` | Overall data quality flag |

## 4. Command Schema & Supported Actions

```json
{
  "command_id": "cmd-9f8e7d6c-5b4a-4321-8765-abcdef123456",
  "robot_id": "terrascout-x1",
  "issued_at": "2026-12-14T08:00:00Z",
  "expires_at": "2026-12-14T08:00:15Z",
  "action": "PUMP_ON",
  "parameters": {
    "zone_id": "zone-a",
    "duration_seconds": 45,
    "max_volume_liters": 12.0
  },
  "approval_id": "apr-20261214-001"
}
```

### Supported Actions

| Action | Approval Required | Parameters | Safety Rules |
|---|---|---|---|
| `MOVE` | No | `direction` (`forward\|reverse\|left\|right`), `speed` (0.1–1.0), `duration_ms` (<=2000) | Blocked if `emergency_stop=true` or obstacle < 35 cm on `forward`. Deadman auto-stop on release. |
| `STOP` | No | `{}` | Always allowed; halts motors immediately. |
| `EMERGENCY_STOP` | No | `reason` (optional) | Always allowed, never expires; halts motors & pump and latches E-stop. |
| `RESET_ESTOP` | No | `operator_confirmed: true` | Clears E-stop latch only when explicitly confirmed. |
| `SET_SPEED` | No | `speed` (0.1–1.0) | Clamped to configured safety speed ceiling. |
| `SAMPLE_SOIL` | No | `zone_id` (optional) | Blocked during E-stop; lowers probe, reads calibrated sensors, assigns `sample_id`. |
| `READ_SENSORS` | No | `{}` | Triggers immediate telemetry frame. |
| `PUMP_ON` | **Yes** (`approval_id`) | `zone_id`, `duration_seconds` (<=300), `max_volume_liters` (<=150) | Requires valid `approval_id`, fresh telemetry (<30s), `emergency_stop=false`, and dry-run/runtime interlocks. |
| `PUMP_OFF` | No | `{}` | Always allowed; shuts off pump immediately. |
| `SET_SERVO` | No | `channel`, `angle_deg` (0–180) | Blocked during E-stop; bounded angle limits. |
| `CAPTURE_IMAGE` | No | `zone_id` (optional) | Captures rover camera frame for plant health analysis. |

## 5. Acknowledgement Lifecycle, Retries, Deduplication & Error Codes

### Ack States
`RECEIVED` → `VALIDATING` → `ACCEPTED` → `EXECUTING` → `COMPLETED`  
Terminal failure states: `REJECTED`, `EXPIRED`, `FAILED`, `CANCELLED`.

### Reliability Rules
- **Expiration**: Any command (except `EMERGENCY_STOP`, `STOP`, `PUMP_OFF`) with `now > expires_at` is rejected with `error_code: "COMMAND_EXPIRED"`.
- **Deduplication**:
  - Commands: `command_id` is tracked in a 10-minute sliding cache. Re-received IDs return the prior ack without re-executing actuators (`error_code: "DUPLICATE_COMMAND"`).
  - Telemetry: `(robot_id, sequence_id)` pairs are deduplicated. Delayed frames older than 30 seconds are flagged `STALE` and ignored for live safety interlocks.
- **Retries**: Idempotent read commands (`READ_SENSORS`, `CAPTURE_IMAGE`) may retry up to 2 times (500 ms, 1500 ms backoff). Non-idempotent physical commands (`MOVE`, `PUMP_ON`, `SAMPLE_SOIL`) are **never** automatically retried.
- **Standard Error Codes**:
  - `ESTOP_ACTIVE` — Action blocked while emergency stop is latched.
  - `APPROVAL_REQUIRED` — Missing or invalid `approval_id`.
  - `COMMAND_EXPIRED` — `expires_at` timestamp has passed.
  - `DUPLICATE_COMMAND` — `command_id` already processed.
  - `STALE_TELEMETRY` — Sensor telemetry older than 30 seconds.
  - `OBSTACLE_DETECTED` — Forward movement blocked by obstacle < 35 cm.
  - `SAFETY_LIMIT_EXCEEDED` — Speed, runtime, or volume exceeds safe bounds.
  - `ROBOT_OFFLINE` — Physical robot is disconnected (no silent fallback to simulation).
  - `SENSOR_FAULT` — Sensor quality is `FAULT` or required reading is `null`.
