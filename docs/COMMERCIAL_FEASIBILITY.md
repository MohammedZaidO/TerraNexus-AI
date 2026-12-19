# TerraNexus AI — Commercial Feasibility for Small & Medium Al Dhafra Farms

> **Planning & Honesty Disclosure:** All unit costs, tariff ranges, and payback figures below are **clearly labeled planning estimates** grounded in UAE distributor reference pricing (see detailed Tier 1 & Tier 2 hardware BOM tables in [`docs/COMMERCIAL_SCALABILITY_AED.md`](COMMERCIAL_SCALABILITY_AED.md)). **TerraNexus AI claims zero paying customers, zero signed farm pilots, zero confirmed revenue, and zero invented market-size figures.**

---

## 1. Target Segment & Local Adoption Reality (Al Dhafra, UAE)

Small and medium greenhouse and open-field farms across Al Dhafra (including Liwa and Madinat Zayed) face three structural operational pressures echoed by stakeholders TN-001 (Abdullah bin Khalid) and TN-002 (Ubaid ur Rahman):
1. **High evaporative demand and finite groundwater/desalinated irrigation budgets** where fixed timed schedules risk over-watering or undetected stress.
2. **Low tolerance for complex software or expensive cloud subscriptions** — farm operators need simple, bilingual Arabic/English daily guidance that works reliably even when rural mobile connectivity drops.
3. **Zero appetite for risky black-box automation** — farmers require transparent evidence and human-approved actions before changing valve schedules.

---

## 2. Staged Installation, Expansion & Maintenance Architecture

| Stage | Scope | Hardware & Setup Summary | Est. CapEx *(Planning Estimate)* | Maintenance & Calibration Requirements |
|---|---|---|---|---|
| **Stage 1: Single-Zone Starter Kit** | 1 greenhouse bay / benchtop | Arduino Uno R3 (or ESP32) + Capacitive Soil Probe v1.2 + SHT31/DHT22 + IP65 box + USB cable connected to farm's existing laptop (`~155 AED` BOM; see `COMMERCIAL_SCALABILITY_AED.md` §1). | **~155 AED** *(excludes existing laptop)* | Two-point soil calibration at setup (`15 min` via `LAUNCH_CALIBRATION_WIZARD.bat`); clean/inspect probe monthly; replace capacitive probe every `18–24` months (`~25 AED/yr`). |
| **Stage 2: Multi-Zone Edge Block (1 Ha / 4–8 Zones)** | 1 commercial greenhouse block | 6 solar ESP32/LoRaWAN field nodes + 1 local offline gateway (Raspberry Pi / Mini-PC + LoRa concentrator + SQLite) + optional human-approved latching solenoid & flow-meter kits (`~3,880 AED` turnkey est.). | **~3,880 AED** *(incl. 1-day setup est.)* | Quarterly sensor drift check against reference meter; solar panel dust wipe every `2–4` weeks (Al Dhafra sand/dust); `~320 AED/yr` estimated maintenance/spares. |
| **Stage 3: Cooperative / Multi-Farm Rollout** | 5+ neighboring farms | Shared technician calibration kit + optional cloud sync/backup (`~60 AED/mo` illustrative SaaS tier); core monitoring & irrigation LP remain **100% offline-capable**. | Custom per site *(not yet priced commercially)* | Annual technician audit + localized cultivar/soil parameter updates. |

---

## 3. Offline/Edge Deployment, Bilingual Accessibility & Farmer Training

- **100% Offline Core:** Local FastAPI + SQLite + CPU ONNX Runtime + SciPy HiGHS LP + deterministic bilingual AI Agronomist run locally with **zero paid APIs and zero cloud dependency**.
- **Arabic-English Accessibility:** Full English (LTR) and Arabic (RTL) interface verified across `84/84` responsive checks (`320px` small smartphones through `1440px` desktops, `0px` overflow), with dedicated **Farmer Mode** (plain-language daily action cards) vs. **Expert Mode** (full VPD, LP constraints, and research audit).
- **Training Requirements (Estimated):**
  - **Starter Kit Operator:** `45–60 minutes` hands-on onboarding (launching `START_TERRANEXUS.bat`, reading calibrated moisture/VPD status, running `LAUNCH_CALIBRATION_WIZARD.bat`, reviewing/approving irrigation proposals).
  - **Multi-Zone Technician:** `0.5 day` training on LoRa node placement, IP65 weatherproofing, two-point soil calibration, and CSV audit export.

---

## 4. Configurable Water-Cost Assumptions, 3-Year TCO & Break-Even Sensitivity *(Illustrative Models Only)*

Water cost varies dramatically across UAE farms depending on whether the operation uses subsidized agricultural groundwater (pumping electricity only) or higher-tariff municipal/desalinated water (up to ADDC non-subsidized reference `7.84 AED/m³`). Users can configure exact local water (`AED/m³`) and electricity (`AED/kWh`) tariffs directly in `/irrigation` and `/analytics`.

Using the Tier 2 1-Ha planning estimate (**`3,880 AED` CapEx**, **`~7,000 AED` 3-Year TCO** including `320 AED/yr` maintenance and optional `720 AED/yr` software tier, baseline `~6,000 m³/yr` illustrative greenhouse tomato water use, `0.45 kWh/m³` pumping @ `0.305 AED/kWh` = `0.137 AED/m³`):

| Effective Water + Pumping Cost (`AED/m³`) | Hypothetical Water Reduction *(Unverified)* | Est. Annual Water Saved (`m³`) | Est. Annual Cost Saved (`AED/yr`) | Est. Simple Payback on `3,880 AED` CapEx | Est. 3-Year Net Position vs. `7,000 AED` TCO |
|---:|---:|---:|---:|---:|---:|
| **`0.50 AED/m³`** *(Groundwater pumping-dominant)* | `10%` | `600 m³` | `300 AED/yr` | `~12.9 yrs` *(CapEx not recovered on water cost alone)* | `-6,100 AED` *(requires yield/labor value)* |
| **`2.50 AED/m³`** *(Low/subsidized tariff)* | `10%` | `600 m³` | `1,582 AED/yr` | `~2.5 yrs` | `-2,254 AED` |
| **`5.00 AED/m³`** *(Mid commercial tariff)* | `10%` | `600 m³` | `3,082 AED/yr` | `~1.3 yrs` | `+2,246 AED` |
| **`7.84 AED/m³`** *(ADDC non-subsidized ref.)* | `5%` *(Conservative)* | `300 m³` | `2,393 AED/yr` | `~1.6 yrs` | `+179 AED` |
| **`7.84 AED/m³`** *(ADDC non-subsidized ref.)* | `10%` *(Moderate)* | `600 m³` | `4,786 AED/yr` | `~0.8 yrs` | `+7,358 AED` |

> **Honest Commercial Takeaway:** On farms paying near-zero direct water tariffs (subsidized groundwater), hardware payback cannot rely solely on water-bill savings — adoption must be justified by **Tier 1 low-cost entry (`~155 AED`)**, reduced manual monitoring effort, and preventing crop stress/yield loss. On farms facing commercial/desalinated water costs (`>= 5.00 AED/m³`), even conservative `5–10%` verified water reductions would make Tier 2 economically viable within `1–2 years` — **subject to physical pilot verification**.
