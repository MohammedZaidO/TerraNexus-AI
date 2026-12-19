# TerraNexus AI — Final Tatweer Hackathon Edition 2 Submission Package

**Competition:** Tatweer Hackathon Edition 2 — Environment Track  
**Team:** The Elites  
**Region:** Al Dhafra, Abu Dhabi, UAE  
**Submission Date:** 19 December 2026  
**Frozen Software Baseline:** [`v2.0.0-software`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v2.0.0-software) (`c9c9eff908fec33c859cb2b4249b65bbfd36502c`) | Fallback: [`v1.0.0-milestone3`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v1.0.0-milestone3) (`ad62c415282d8d643c19348c782dc8e093687a3a`)

---

## 1. Official English Project Description (Verified `< 2,000` Characters Including Spaces)

> **Copy-paste ready for Tatweer submission portal (`1,913` characters including spaces):**

TerraNexus AI is an evidence-aware agricultural intelligence platform built for small and medium greenhouse and open-field farms in Al Dhafra, UAE, where extreme heat, high vapor pressure deficit (VPD), and finite irrigation water make fixed watering schedules wasteful and risky. Designed for local farmers, producers, and greenhouse operators, our working MVP runs 100% offline locally on Windows with an Arduino Uno USB sensor node (COM6, 115,200 baud; 34 genuine telemetry packets verified with 0 parse errors) and is publicly accessible without login on Vercel across 12 interactive routes with full English (LTR) and Arabic (RTL) mobile responsiveness (84/84 checks passed). Unlike generic AI dashboards, TerraNexus AI prioritizes scientific transparency: it strictly separates recorded hardware telemetry from simulated scenarios, flags uncalibrated soil ADC readings (613) instead of fabricating moisture percentages, pairs FAO-56 tomato crop coefficients with a SciPy HiGHS constrained water-allocation optimizer behind mandatory human approval gates, and runs real in-browser ONNX MobileNetV2 leaf screening with calibrated uncertainty abstention (validation-selected Candidate C: 41.38% overall field accuracy, 72.73% selective accuracy at 30.34% coverage on 145 deduplicated PlantDoc images — positioned honestly as experimental screening, not diagnosis). Two local UAE agricultural stakeholders, Abdullah bin Khalid (Abu Dhabi farmer, ~8 yrs self-reported) and Ubaid ur Rahman (Al Dhafra/Liwa producer and market operator, ~7 yrs self-reported), supplied written feedback with publication consent highlighting irrigation management, soil/water visibility, consolidated farm data, and everyday simplicity. Physical two-point soil calibration, soak testing, and measured mL water trials remain transparently pending ahead of an estimated ~155 AED starter kit and 30/60/90-day shadow-mode pilot roadmap.

---

## 2. Verified Judge-Accessible Links

| Submission Field | Exact Verified URL | Verification Status (19 Dec 2026) |
|---|---|---|
| **GitHub Repository** | [https://github.com/MohammedZaidO/TerraNexus-AI](https://github.com/MohammedZaidO/TerraNexus-AI) | `HTTP/2 200` (Public) |
| **Working Public MVP (No Login)** | [https://terra-nexus-ai.vercel.app/](https://terra-nexus-ai.vercel.app/) | `HTTP/2 200` (`12/12` routes, `84/84` EN/AR checks, `7/7` ONNX/WASM assets) |
| **Official Product Showcase Video** | [https://youtu.be/K7rVNXAIJ4k](https://youtu.be/K7rVNXAIJ4k) | `HTTP 200` (Public YouTube showcase; [Historical Milestone Video](https://youtu.be/XFVKTUw3sGo) preserved) |
| **Frozen Software Release Tag** | [https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v2.0.0-software](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v2.0.0-software) | Tag verified @ `c9c9eff` |
| **Stakeholder Acknowledgements** | `docs/STAKEHOLDER_ACKNOWLEDGEMENTS.md` (in repo) | Verbatim written statements + publication consent |
| **Requirements Traceability** | `docs/STAKEHOLDER_REQUIREMENTS_TRACEABILITY.md` (in repo) | Linked to implemented code & honest gaps |
| **Master Evidence Register** | `docs/EVIDENCE_REGISTER.md` (in repo) | Fresh 19 Dec 2026 audit + pending items |
| **Scientific & Physical Validation** | `docs/SCIENTIFIC_VALIDATION.md` (in repo) | Audited CV denominators + pending physical protocols |
| **Commercial & Pilot Roadmap** | `docs/COMMERCIAL_FEASIBILITY.md` & `docs/PILOT_ADOPTION_PLAN.md` | Labeled AED planning estimates + 30/60/90-day plan |
| **3-Minute Final Video Package** | `docs/video/FINAL_COMPETITION_VIDEO_PACKAGE.md` & `.srt` | Storyboard, narration, typographic cards, SRT |
| **Optional Formal Partnership Field** | **Leave Blank (Recommended)** | No formal institutional MOU/contract claimed; informal stakeholder network support disclosed honestly |
