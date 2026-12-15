# TerraNexus AI — System Architecture

## High-Level Overview

```mermaid
flowchart LR
  subgraph Field["TerraScout X1 (Physical or Simulator)"]
    SIM[SimulatedRobotAdapter]
    PHY[PhysicalRobotAdapter - ESP32/RPi MQTT+HTTP]
  end

  subgraph Core["FastAPI Backend + Safety Gateway"]
    HAL[RobotManager & Safety Gateway]
    DB[(SQLite Local / PostgreSQL+PostGIS)]
    SOIL[Soil Calibration & Lab Engine]
    IRR[Physics-Guided Water Balance]
    CV[OpenCV Plant Stress Vision]
    CROP[UAE Crop Suitability Engine]
    AI[Bilingual EN/AR Assistant + Tools]
  end

  subgraph UI["Next.js TypeScript PWA"]
    FARM[Farmer Mode - Large Touch + Voice]
    EXP[Expert Mode - Telemetry + Calibration + Twin]
  end

  SIM -->|Protocol v1.0| HAL
  PHY -->|MQTT/HTTP v1.0| HAL
  HAL --> DB
  HAL --> SOIL
  HAL --> IRR
  HAL --> CV
  SOIL --> CROP
  SOIL --> AI
  IRR --> AI
  AI -.->|Proposed Action Only| UI
  UI -->|Explicit Human Approval| HAL
```

## Key Architectural Guarantees

1. **Identical v1.0 Contract Across Hardware & Simulation**: `SimulatedRobotAdapter` and `PhysicalRobotAdapter` share `RobotAdapter` and `contracts/robot-protocol-v1.json`. Switching modes via `POST /api/robot/mode` requires no frontend rebuild.
2. **Strict Mode Isolation**: When `operating_mode="physical"` and hardware is offline, `PhysicalRobotAdapter` returns `connected=False` and `telemetry=None`. It never silently substitutes simulated data.
3. **Deterministic Safety Gateway (`RobotManager`)**:
   - Command deduplication (`command_id` 10-min cache)
   - Command expiration (`expires_at`, exempting `EMERGENCY_STOP`, `STOP`, `PUMP_OFF`)
   - Stale telemetry blocking (>30s) and sensor-fault blocking (`sensor_quality="FAULT"`)
   - Mandatory human `approval_id` for `PUMP_ON` and plain-water precision treatment missions
   - Never retains MQTT movement or pump commands (`retain=false`)
4. **Honest Data Provenance**: Unavailable sensor channels (`ph`, `npk`, faulted probes) remain JSON `null`. Measured outcomes are strictly separated from hypothetical ROI projections.
