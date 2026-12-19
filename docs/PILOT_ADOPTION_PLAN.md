# TerraNexus AI — Proposed 30 / 60 / 90-Day Pilot Adoption Plan (Al Dhafra)

> **Status:** Proposed non-binding adoption roadmap expanding on the 4-week shadow-mode foundation in [`docs/AL_DHAFRA_PILOT_PROPOSAL.md`](AL_DHAFRA_PILOT_PROPOSAL.md). **No pilot site, farm contract, or formal local entity partnership is currently claimed.**

---

## 1. Pilot Design Principles

1. **Zero-Risk Entry:** Phase 1 operates strictly in **shadow mode** (observe-only alongside existing farmer irrigation; zero autonomous valve actuation).
2. **Farmer Sovereignty:** The farm operator retains 100% manual override authority across all phases; all telemetry logs remain owned locally by the farm.
3. **Evidence Before Expansion:** Progression from Day 30 → Day 60 → Day 90 requires meeting explicit, measurable go/no-go criteria.

---

## 2. Phased 30 / 60 / 90-Day Execution & Measurable Success Criteria

| Phase | Window | Operational Scope | Core Deliverables | Measurable Go / No-Go Success Criteria |
|---|---|---|---|---|
| **Phase 1: Shadow-Mode Calibration & Baseline** | **Days 1–30** | Install `1–2` Starter/Pilot sensor kits (capacitive soil probe v1.2 + SHT31 in IP65 enclosure) in one active tomato greenhouse bay; run alongside existing farmer schedule with **zero irrigation changes**. | Two-point site soil calibration certificate; 30-day continuous telemetry & packet-reliability log; baseline daily manual water-volume log (meter or bucket check); `>= 30` real local leaf photos for offline CV audit. | • Sensor uptime **`>= 98%`** over 30 days.<br>• Packet loss **`< 1%`**, parse errors **`= 0`**.<br>• Soil calibration drift **`<= 5%`** at Day-30 check.<br>• Farmer completes 5-task usability walkthrough (`EXTERNAL_USER_TESTING.md`) with **`>= 4/5`** comprehension of Arabic/English alerts. |
| **Phase 2: Paired Human-Approved Comparison** | **Days 31–60** | Split into two comparable bays (or paired rows) with farmer consent: **Bay A (Control — existing fixed schedule)** vs. **Bay B (Treatment — farmer manually applies TerraNexus-proposed irrigation adjustments via human approval gate)**. | Paired daily water-applied log (`L/day` per bay via inline flow meter or measured timing); soil moisture stability & VPD stress logs; agronomy check on leaf vigor/yield indicators; documented UI friction fixes. | • **Zero** crop wilting or avoidable severe stress events in Bay B.<br>• Measured water-applied difference (`L`) documented transparently with error bars (whether positive, neutral, or negative).<br>• **`100%`** of irrigation actions human-approved and audit-logged.<br>• Local field leaf photo audit benchmarked against Candidate C baseline without leakage. |
| **Phase 3: Multi-Zone Edge Readiness & Commercial Decision** | **Days 61–90** | Evaluate expanding to `4–6` zones using solar ESP32/LoRaWAN nodes + local offline gateway; finalize site-specific AED ROI model using actual measured water tariff and Bay A vs. Bay B water data. | Complete 90-day Pilot Scientific & Economic Audit Report (EN/AR); calibrated site TCO & payback table using real tariffs; formal decision memo on paid/cooperative deployment. | • Demonstrated offline resilience (`>= 72 h` continuous operation with internet disconnected).<br>• Verified maintenance burden **`<= 30 min/month`** per bay.<br>• Farmer/operator written decision on whether to retain, expand, or discontinue based on measured evidence. |

---

## 3. Stakeholder Engagement Pathway (Informal Network Support)

Both external stakeholders (**TN-001 Abdullah bin Khalid** and **TN-002 Ubaid ur Rahman**) informally offered to share experience and connect the team with local producers/businesses where possible (`docs/STAKEHOLDER_ACKNOWLEDGEMENTS.md`). Following competition submission, the team will use this 30/60/90-day shadow-mode protocol as a transparent, low-risk starting point for any voluntary farm introductions — without assuming or implying prior commercial commitment.
