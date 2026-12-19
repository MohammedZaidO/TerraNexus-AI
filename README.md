# TerraNexus AI — Evidence-Aware Agricultural Intelligence

> **Knowing how much water to use. Knowing when not to act.**  
> *Every drop matters. Every plant understood.*

**Interactive MVP:** [https://terra-nexus-ai.vercel.app/](https://terra-nexus-ai.vercel.app/) · **Official Product Showcase:** [https://youtu.be/K7rVNXAIJ4k](https://youtu.be/K7rVNXAIJ4k) ([Historical Milestone Video](https://youtu.be/XFVKTUw3sGo)) · **Scientific Release:** [`v2.1.0-final-competition-verified`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v2.1.0-final-competition-verified)

---

## 1. Product Identity & Value Proposition

TerraNexus AI is a working agricultural intelligence platform engineered for small and medium greenhouse and open-field farms in Al Dhafra, UAE (Tatweer Hackathon Edition 2, Environment Track — Team **The Elites**). Unlike static monitoring dashboards or generic AI chatbots, TerraNexus AI evaluates whether available agricultural evidence is sufficient to support an irrigation decision, compares constrained irrigation strategies on a fair physics-guided water balance, and blocks unsupported automated actions while guiding safe human inspection.

## 2. The Agricultural Resource-Management Challenge

Protected and open-field farms across Al Dhafra operate under extreme summer heat (`> 40°C`), high vapor pressure deficit (VPD), and finite irrigation water budgets. Fixed timed schedules routinely over-irrigate during mild periods and under-irrigate during heatwaves, while blind sensor automation risks silent crop damage when low-cost soil probes drift, disconnect, or remain uncalibrated.

## 3. Working Product Capabilities

TerraNexus AI organizes its working software and hardware capabilities into four coherent operational workflows, accessible offline locally on Windows 11 or online via the zero-login Evaluation Workspace in English (LTR) and Arabic (RTL):

1. **Agricultural Command Center (`/`, `/twin`, `/hardware-setup`, `/soil`, `/crops`):** Real-time/recorded sensor telemetry, Agricultural Digital Twin, environmental VPD/heat stress indicators, and explicit provenance badges distinguishing live hardware, recorded replay, and simulated scenarios.
2. **Evidence-Aware Water Intelligence (`/irrigation`):** Decision evidence scoring, physics-guided root-zone water balance, SciPy HiGHS constrained allocation, 8-scenario fair counterfactual benchmark, 5-case uncertainty robustness evaluation, sensitivity-based measurement prioritization, and 6 explicit agricultural safety states.
3. **AI Agronomist & Experimental Crop Screening (`/assistant`, `/plant-health`):** Bilingual 6-part evidence-grounded agronomy assistant with printable/exportable reports, paired with in-browser ONNX MobileNetV2 tomato leaf screening with uncertainty abstention.
4. **Research & Commercial Intelligence (`/research`, `/analytics`):** Audited model and irrigation evaluation metrics, AED hardware economics, illustrative total cost of ownership, and a 30/60/90-day shadow-mode pilot adoption roadmap.

## 4. Physical Hardware Integration

TerraNexus AI integrates directly with an **Arduino Uno USB sensor node (`TerraNode UNO`, `COM6`, `115,200 baud`)** via local Windows launchers (`SETUP_WINDOWS.bat`, `START_TERRANEXUS.bat`, `LAUNCH_CALIBRATION_WIZARD.bat`).

- **Verified Recorded Physical Capture:** `34` genuine NDJSON telemetry packets, `0` duplicates, `0` parse errors, `0` reconnects (`26.7°C`, `64% RH`, Air VPD `1.261 kPa`, raw soil ADC `613`).
- **Provenance Honesty:** Raw ADC `613` is explicitly flagged `UNCALIBRATED` and is never converted into fabricated volumetric water content (`% VWC`). Recorded COM6 replay is always distinguished from currently connected live hardware.

## 5. Evidence-Aware Water Intelligence

The flagship decision workflow follows nine deterministic steps:
1. Observe environmental conditions → 2. Verify measurement provenance → 3. Assess evidence sufficiency → 4. Estimate crop-water requirements → 5. Compare constrained irrigation strategies → 6. Evaluate water availability and crop stress → 7. Assess uncertainty robustness → 8. Rank missing measurements → 9. Generate a human-approved decision proposal.

## 6. Scientific Evaluation

- **Constrained 72-Hour Irrigation Benchmark** ([Full Benchmark Report](docs/IRRIGATION_BENCHMARK_REPORT.md), simulated — not measured field savings; mass-balance residual `0.000 L` across all policies):
  - **Normal Conditions (`750 L/day` cap):** Fixed `2,250.0 L` (`0h` stress), Threshold `2,250.0 L` (`0h` stress), **TerraNexus Evidence-Aware `2,131.5 L` (`0h` stress; `-118.5 L` / `-5.27%`)**, Robust `2,250.0 L` (`100%` across 5 uncertainty scenarios).
  - **Extreme Heat `43°C` (`2,400 L/day` cap):** Fixed `2,520.0 L` (`61h` crop stress), Threshold `7,200.0 L` (`0h` stress), **TerraNexus Evidence-Aware `7,051.3 L` (`0h` stress; `-148.7 L` / `-2.07%` vs Threshold)**, Robust `7,152.5 L` (`100%` across 5 uncertainty scenarios).
  - **Limited Water (`450 L/day` cap):** All constrained strategies obey `1,350.0 L`; Fixed suffers `51h` stress, Threshold & TerraNexus both incur `46h` stress (`0%` robust feasibility because `450 L/day` cannot eliminate crop stress). Unconstrained demand (`5,012.5 L`) is reported separately.
- **Experimental Crop Health Screening** ([Scientific Validation](docs/SCIENTIFIC_VALIDATION.md)): Deployed validation-selected **Candidate C** on `n=145` untouched deduplicated PlantDoc tomato images achieves **`41.38%` overall field accuracy**, **`37.22%` balanced accuracy**, **`72.73%` selective accuracy** among accepted predictions, and **`30.34%` prediction coverage** (positioned strictly as supplementary experimental screening, not standalone diagnosis; Candidate D remains an unselected benchmark comparison).
- **Automated Verification:** `34/34` backend pytest tests passing, `12/12` public routes verified, `8/8` ONNX/WASM/evidence/benchmark assets verified, and `84/84` EN/AR responsive checks (`320px–1440px`, `0px` horizontal overflow).

## 7. Agricultural Safety Architecture

TerraNexus AI implements six explicit agricultural safety states: `SAFE_RECOMMENDATION`, `HUMAN_APPROVED_MANUAL_PLAN`, `INSUFFICIENT_EVIDENCE`, `AUTOMATED_EXECUTION_BLOCKED`, `MANUAL_INSPECTION_REQUIRED`, and `CONSERVATIVE_FALLBACK_GUIDANCE`.

- Blocking unsafe automation **never** implies a recommendation for zero irrigation (`zero_irrigation_recommended = False` on sensor faults).
- No unsupported fixed volume is prescribed as universally safe: the `180 L` (`2.25 mm` gross) protective check pulse is strictly scoped to the `80 m²` simulated reference zone; without verified zone parameters, manual inspection guidance is issued instead.
- Human operator approval alone does not override insufficient evidence, and no physical pump/valve actuation is claimed without verified hardware.

## 8. Genuine Stakeholder Consultation

Two UAE agricultural stakeholders provided verbatim written feedback with explicit publication consent ([Stakeholder Acknowledgements](docs/STAKEHOLDER_ACKNOWLEDGEMENTS.md)):
- **Abdullah bin Khalid** (Abu Dhabi farmer, ~8 yrs self-reported): highlighted irrigation management, soil/water visibility, and consolidated farm records.
- **Ubaid ur Rahman** (Al Dhafra/Liwa producer & local market operator, ~7 yrs self-reported): highlighted everyday simplicity, practical decision support, and bilingual accessibility.

*Note: Stakeholder roles/locations are self-reported, feedback is qualitative (not a measured field trial), and no formal commercial partnership or MOU is claimed.*

## 9. Commercial Feasibility

Estimated starter hardware kit is approximately **155 AED** (Arduino Uno + soil/air sensors + enclosure, planning estimate only; see [Commercial Feasibility](docs/COMMERCIAL_FEASIBILITY.md)). Local offline operation avoids recurring cloud/LLM subscription fees for small farms.

## 10. Pilot Adoption Strategy

A structured **30/60/90-day shadow-mode pilot roadmap** ([Pilot Adoption Plan](docs/PILOT_ADOPTION_PLAN.md)) begins with a single calibrated greenhouse zone running parallel to the farmer's existing schedule, requiring human-approved irrigation decisions and measured flow-meter verification before any multi-zone expansion.

## 11. Public Product Access & Local Windows Execution

- **Public Evaluation Workspace (No Login Required):** [https://terra-nexus-ai.vercel.app/](https://terra-nexus-ai.vercel.app/)
- **Local Windows 11 + Arduino Uno (`COM6`):** Run `SETUP_WINDOWS.bat` once, then `START_TERRANEXUS.bat` and `LAUNCH_CALIBRATION_WIZARD.bat` (zero paid API keys required).

## 12. Technical Documentation

| Document | Link |
|---|---|
| Scientific Validation Report | [docs/SCIENTIFIC_VALIDATION.md](docs/SCIENTIFIC_VALIDATION.md) |
| Fair Constrained Irrigation Benchmark | [docs/IRRIGATION_BENCHMARK_REPORT.md](docs/IRRIGATION_BENCHMARK_REPORT.md) |
| Stakeholder Acknowledgements | [docs/STAKEHOLDER_ACKNOWLEDGEMENTS.md](docs/STAKEHOLDER_ACKNOWLEDGEMENTS.md) |
| Stakeholder Requirements Traceability | [docs/STAKEHOLDER_REQUIREMENTS_TRACEABILITY.md](docs/STAKEHOLDER_REQUIREMENTS_TRACEABILITY.md) |
| Evidence Register | [docs/EVIDENCE_REGISTER.md](docs/EVIDENCE_REGISTER.md) |
| Commercial Feasibility (AED) | [docs/COMMERCIAL_FEASIBILITY.md](docs/COMMERCIAL_FEASIBILITY.md) |
| 30/60/90-Day Pilot Adoption Plan | [docs/PILOT_ADOPTION_PLAN.md](docs/PILOT_ADOPTION_PLAN.md) |
| Final Competition Submission Package | [FINAL_SUBMISSION.md](FINAL_SUBMISSION.md) |

## 13. Scientific & Operational Limitations

The following physical validations remain transparently pending and are not claimed as completed:
1. Physical two-point dry/wet soil calibration on local `COM6` hardware.
2. Continuous 30–60 minute Arduino Uno soak test.
3. Measured physical `mL` / flow-meter irrigation trial (all reported water savings are simulated counterfactual benchmarks).
4. Structured timed external-user usability sessions ([EXTERNAL_USER_TESTING.md](EXTERNAL_USER_TESTING.md)).

## 14. Team

**Team The Elites** — Tatweer Hackathon Edition 2, Environment Track, Al Dhafra, UAE.  
Preserved fallback releases: [`v2.0.0-software`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v2.0.0-software) · [`v1.0.0-milestone3`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v1.0.0-milestone3).
