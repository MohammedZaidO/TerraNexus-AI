# TerraNexus AI 2.0 — Commercial Scalability & UAE Unit Economics (AED)

> **Transparency & Assumption Disclosure**: All prices below are **clearly labeled planning estimates** based on typical UAE retail/distributor component pricing (e.g., Besomi Electronics Dubai, Zero Ohm Abu Dhabi, RS Components UAE) and published Abu Dhabi Distribution Company (ADDC) tariff reference ranges. **TerraNexus AI does not claim any government subsidies, institutional endorsements, commercial partnerships, or verified field water savings.**

---

## 1. Deployment Tiers & Hardware Bill of Materials (AED)

### Tier 1 — Starter Stationary Greenhouse Node (Single Bay / Benchtop)
Designed for rapid farmer onboarding using an existing laptop or smartphone.

| Component | Qty | Est. Unit Cost (AED) | Subtotal (AED) | Notes / Upgrade Path |
|---|---:|---:|---:|---|
| Arduino Uno R3 (ATmega328P) or ESP32 DevKit | 1 | 35–55 | 45 | Current verified prototype uses Arduino Uno R3 |
| Capacitive Soil Moisture Sensor v1.2 (corrosion-resistant) | 1 | 15–22 | 18 | Recommended over resistive probe for >7-day field use |
| DHT22 / SHT31 Temperature & Humidity Sensor | 1 | 22–38 | 30 | Prototype uses DHT11; SHT31 recommended for ±2% RH durability |
| IP65 Weatherproof Enclosure + Cable Glands + Wiring | 1 | 35–50 | 42 | Dust/sand protection for Al Dhafra conditions |
| USB Power / 5V Adapter | 1 | 15–25 | 20 | Connects to existing farm laptop or low-cost gateway |
| **Estimated Tier 1 Hardware BOM** | — | — | **~155 AED** | **Estimate (~$42 USD); excludes farmer's existing laptop/phone** |

### Tier 2 — Multi-Zone Greenhouse Kit (1 Hectare / 4–8 Zones)
Designed for commercial Al Dhafra greenhouse blocks requiring multi-zone coverage without USB tethering.

| Component | Qty | Est. Unit Cost (AED) | Subtotal (AED) |
|---|---:|---:|---:|
| Solar-Powered ESP32 / LoRaWAN Field Nodes (Capacitive Soil + SHT31 + IP65 + 5W Solar + LiFePO4) | 6 | 240 | 1,440 |
| Local Farm Gateway (Raspberry Pi / Mini-PC + LoRa Concentrator + Local SQLite Offline Server) | 1 | 750 | 750 |
| Optional Latching Solenoid Valve + Flow-Meter Feedback Kit (Human-Approved Mode) | 4 | 260 | 1,040 |
| Installation, Sensor Calibration & Farmer Onboarding (1-day technician estimate) | 1 | 650 | 650 |
| **Estimated Tier 2 Turnkey 1-Ha Deployment (CapEx)** | — | — | **~3,880 AED** |

---

## 2. Operating Costs, Licensing & Total Cost of Ownership (3-Year TCO Estimate)

| Cost Item | Tier 1 (Single Bay) | Tier 2 (1-Ha Multi-Zone) | Notes |
|---|---:|---:|---|
| Year 0 Hardware + Installation (CapEx) | 155 AED | 3,880 AED | Planning estimate |
| Annual Maintenance & Probe Replacement (Est. 15% of sensor BOM/yr) | 25 AED/yr | 320 AED/yr | Capacitive probes replaced every 18–24 months |
| Software Licensing (Optional Cooperative / Farm SaaS) | 0 AED (Open Starter) | 720 AED/yr (60 AED/mo) | Offline-first core; optional cloud sync & Arabic/Urdu alerts |
| **Estimated 3-Year Total Cost of Ownership (TCO)** | **~230 AED** | **~7,000 AED** | **Before any potential water/energy cost reductions** |

---

## 3. Water & Energy Cost Sensitivity Analysis (Explicitly Modeled — Not Measured Field Savings)

Reference UAE tariff parameters (user-configurable in `/irrigation` and `/analytics`):
- **Water Tariff Assumption**: `7.84 AED/m³` (ADDC non-subsidized/commercial reference range; subsidized agricultural groundwater/farm tariffs may be lower — users can adjust this slider directly in the app!).
- **Pumping Energy Assumption**: `0.45 kWh/m³` at `0.305 AED/kWh` (`~0.137 AED/m³`).
- **Baseline 1-Ha Greenhouse Tomato Water Use (Estimate)**: `~6,000 m³/year` (arid greenhouse reference; varies widely by cooling pad, season, and cultivar).

| Hypothetical Water Reduction Scenario *(Unverified Model)* | Annual Water Saved (m³) | Est. Annual Cost Reduction at 7.84 AED/m³ (Water + Pumping) | Est. Simple Payback on Tier 2 CapEx (3,880 AED) |
|---|---:|---:|---:|
| **Conservative (5%)** | 300 m³ | ~2,393 AED/yr | ~1.6 years |
| **Moderate (10%)** | 600 m³ | ~4,786 AED/yr | ~0.8 years |
| **Lower-Tariff Farm Scenario (2.50 AED/m³, 10% reduction)** | 600 m³ | ~1,582 AED/yr | ~2.5 years |

> **Important Scientific Caveat**: Actual payback depends heavily on the farm's real water tariff (groundwater pumping vs. desalinated municipal water) and measured water reduction during a controlled pilot. TerraNexus AI never claims these hypothetical reductions as verified field results.

---

## 4. Offline Deployment & Connectivity Realities in Al Dhafra

- **Intermittent Rural Connectivity**: TerraNexus AI's core (USB/local gateway, SQLite storage, CPU ONNX tomato vision, SciPy HiGHS optimizer, and deterministic bilingual EN/AR agronomist) runs **100% offline** with zero mandatory cloud APIs.
- **Farmer Adoption Friction & Mitigation**:
  - Dedicated **Farmer Mode** with Arabic RTL, voice input/output, and simple action cards.
  - **Human-in-the-loop safety**: No autonomous valve switching without explicit farmer confirmation.
  - **Simple Windows calibration wizard** (`LAUNCH_CALIBRATION_WIZARD.bat`) eliminating terminal commands.
