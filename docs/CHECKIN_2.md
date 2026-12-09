# TerraNexus AI — Check-in 2
The Elites | Environment | 10 December 2026

Status: engineering design, not a validated prototype.

## Objective
Support Al Dhafra farmers with adaptive soil sensing, crop suitability screening and farmer-approved irrigation. Use calibrated moisture and temperature measurements, weather and crop parameters to estimate root-zone water deficit. Water EC is a salinity risk indicator, not a direct measurement of soil ECe.

## Architecture
```mermaid
flowchart TD
 A[Mobile or stationary soil probe] --> B[ESP32 telemetry]
 B --> C[FastAPI and spatial database]
 C --> D[Physics-guided water balance]
 E[Curated agricultural references] --> F[Multilingual RAG assistant]
 D --> F
 F --> G[Farmer approval]
 G --> H[Deterministic safety gateway]
 H --> I[Pump and valve]
 I --> J[Flow and moisture verification]
 J --> C
```

## Hardware and implementation
ESP32, calibrated moisture and temperature probes, water EC meter, flow sensor, low-voltage pump, valve, protected driver and power supply. Optional Raspberry Pi, four-wheel chassis and motorised probe. Manual placement is the deadline fallback. LLM inference runs on a server, not the ESP32.

## Validation
Compare fixed scheduling and sensor-guided irrigation using repeated trials, delivered litres and moisture compliance. Compare adaptive sampling with uniform sampling against held-out measurements. No claims of yield or long-term salinity improvement without evidence.

## Milestones
10 Dec design; 11–14 Dec sensing, decision engine and approval integration; 15 Dec working core and two real user tests; 16–19 Dec validation and submission.

## Safety and disclosure
No direct LLM actuator control. Enforce approval expiry, maximum volume, timeout and sensor fault shutdown. AI assisted design and documentation; team implementation, review and real-world testing pending.
