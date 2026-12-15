# TerraNexus AI — API Documentation

Interactive OpenAPI/Swagger UI is automatically served at `http://localhost:8000/docs`.

## Core Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service status, protocol version (`1.0`), active operating mode |
| `GET` | `/api/dashboard/summary` | Command Center KPIs, live telemetry, alerts, zones, recommendations, mission events |
| `GET` | `/api/zones` | Al Dhafra farm zones with geometry, crop profile, and latest mode-isolated moisture |
| `GET` | `/api/robot/status` | Active adapter connection status, E-stop latch, and diagnostics |
| `POST` | `/api/robot/mode` | Switch `simulation` ↔ `physical` at runtime |
| `POST` | `/api/robot/navigate` | Navigate simulated rover to a farm zone |
| `POST` | `/api/robot/simulator/faults` | Toggle simulator faults (`obstacle`, `sensor_failure`, `network_disconnected`, `optional_ph_installed`) |
| `GET` | `/api/robot/telemetry/latest` | Latest telemetry frame for active mode (`null` if offline) |
| `GET` | `/api/robot/telemetry/history` | Historical telemetry series for charts |
| `POST` | `/api/robot/telemetry/ingest` | Ingest strict v1.0 `TelemetryMessage` (ESP32/MQTT bridge) |
| `POST` | `/api/robot/commands` | Dispatch command through deterministic safety gateway |
| `POST` | `/api/robot/commands/raw` | Dispatch full v1.0 `CommandMessage` |
| `GET` | `/api/robot/commands/history` | Command audit log & acknowledgements |
| `GET` | `/api/robot/camera/snapshot` | Live JPEG camera frame from active rover adapter |
| `POST` | `/api/soil/sample` | Execute `SAMPLE_SOIL`, calibrate raw ADC, store `SoilSample` with provenance |
| `GET` | `/api/soil/samples` | Historical soil sample records |
| `GET/PUT` | `/api/soil/calibration` | Read or update two-point moisture probe calibration (`dry_raw`, `wet_raw`, `offset`, `scale`) |
| `GET` | `/api/twin/state` | Farm Digital Twin state (zones, robot position, route trail, soil/plant/treatment markers) |
| `POST` | `/api/plant-health/capture` | Capture rover snapshot and run OpenCV visible stress analysis |
| `POST` | `/api/plant-health/analyze` | Upload leaf image for OpenCV analysis |
| `GET` | `/api/plant-health/inspections` | Plant inspection history |
| `GET` | `/api/irrigation/calculate/{zone_id}` | Transparent physics-guided water balance calculation |
| `POST` | `/api/irrigation/approve` | Issue expiring human `IrrigationApproval` |
| `POST` | `/api/irrigation/execute/{approval_id}` | Execute bounded `PUMP_ON` command via safety gateway |
| `GET` | `/api/irrigation/history` | Approval & expected-vs-measured execution history |
| `GET` | `/api/crops/suitability` | Ranked UAE crop suitability screening with limitations |
| `GET/POST` | `/api/treatments/missions` | List or create plain-water-only precision treatment missions |
| `POST` | `/api/treatments/missions/{id}/approve-execute` | Human-approve and execute plain-water nozzle mission |
| `POST` | `/api/assistant/query` | Bilingual EN/AR agricultural assistant with structured tools & non-LLM fallback |
| `GET` | `/api/analytics/business` | Measured operational outcomes vs hypothetical ROI scenario |
| `GET` | `/api/missions/events` | Unified mission event timeline |
| `GET` | `/api/reports/export?format=json\|csv` | Exportable farm report |
| `WS` | `/ws/telemetry` | Real-time telemetry WebSocket stream |
