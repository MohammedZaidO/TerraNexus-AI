# TerraNexus AI — Master Evidence Register

**Repository:** [MohammedZaidO/TerraNexus-AI](https://github.com/MohammedZaidO/TerraNexus-AI)  
**Frozen Software Release:** [`v2.0.0-software`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v2.0.0-software) (`c9c9eff908fec33c859cb2b4249b65bbfd36502c`)  
**Recoverable Fallback:** [`v1.0.0-milestone3`](https://github.com/MohammedZaidO/TerraNexus-AI/releases/tag/v1.0.0-milestone3) (`ad62c415282d8d643c19348c782dc8e093687a3a`)  
**Fresh Non-Destructive Audit Date:** 19 December 2026 (UTC `15:42`)

---

## 1. Verified Evidence Inventory

| Evidence ID | Category | Artifact / Source | Verified Quantitative / Factual Record | Provenance Status |
|---|---|---|---|---|
| **EV-01** | Physical Hardware Telemetry | `frontend/public/demo-data/TerraNexus_AI_Physical_Evidence.json`, `MILESTONE_3_EVIDENCE.md` | Windows 11 laptop + Arduino Uno on `COM6` @ `115200 baud`: `34` packets received, `0` duplicates, `0` parse errors, `0` reconnects; `26.7°C`, `64% RH`, Soil ADC `613`, Air VPD `1.261 kPa`, freshness `1s`, calibration `UNCALIBRATED`. | **Genuine Physical Measurement** (replayed with explicit `RECORDED` label in web demo). |
| **EV-02** | Backend Automated Tests | `backend/tests/` (`pytest -v`) | Fresh run (19 Dec 2026): **`24/24` passed** in `3.09s` (protocol schema, sensor fault nulls, dedup, auth, safety interlocks, hardware reliability, irrigation experiment CRUD/export, FAO-56 SciPy LP, ONNX CV, multimodal fusion, 6-part bilingual assistant). | **Freshly Verified (19 Dec 2026)** |
| **EV-03** | Live Public Production Audit | [https://terra-nexus-ai.vercel.app/](https://terra-nexus-ai.vercel.app/) | Fresh headless Chromium audit (19 Dec 2026): **`12/12` routes** `HTTP 200` with zero login wall & active demo banner; **`7/7` ONNX/WASM/evidence assets** `HTTP 200`; browser ONNX WASM inference + webcam/file upload verified; `COM6` replay, FAO-56 LP, 6-part AI Agronomist + export, Research Candidate C badges, and AED calculator all verified; **`84/84` EN/AR responsive checks** (`320–1440px`) `0px` overflow; `0` failed requests, `0` external paid/localhost calls, `0` page errors. | **Freshly Verified (19 Dec 2026)** |
| **EV-04** | Audited Field Tomato CV Benchmark | `backend/ml/models/field_cv_benchmark.json`, `plantdoc_test_manifest.json` | Fixed deduplicated PlantDoc split (`744` raw → `721` unique; `469` train / `107` val / `145` untouched test). Validation-selected **Candidate C (DEPLOYED)**: `60/145 = 41.38%` overall acc, `0.3432` Macro F1, `0.1198` ECE, `44/145 = 30.34%` coverage, `32/44 = 72.73%` selective acc. Unselected comparison Candidate D: `61/145 = 42.07%` overall, `33/44 = 75.00%` selective, `30.34%` coverage. | **Audited Benchmark Artifact** (experimental screening only; not diagnostic). |
| **EV-05** | Security, Links & Licensing | `git ls-files`, `LICENSE`, `THIRD_PARTY_LICENSES.md`, `README.md` | `0` tracked `.env`/`.db`/key/secret files (only `*.h.example` templates); MIT repo license; third-party licenses audited (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0 1.0`, `CC BY 4.0`); live URL (`HTTP/2 200`), YouTube demo (`https://youtu.be/XFVKTUw3sGo`, `HTTP/2 303`), and GitHub repo (`HTTP/2 200`) verified. | **Freshly Verified (19 Dec 2026)** |
| **EV-06** | Qualitative Participant Feedback | `EXTERNAL_USER_TESTING.md` (Section 1) | Two external participants (Abdullah & Ubaid) responded positively to UI organization, functionality, automation, and perceived potential to reduce manual workload by >50% (explicitly classified as non-experimental perception, not measured savings or 100% model accuracy). | **Genuine Qualitative Feedback (Non-Experimental)** |
| **EV-07** | Written Stakeholder Acknowledgements | `docs/STAKEHOLDER_ACKNOWLEDGEMENTS.md` | Verbatim participant-supplied written statements with explicit publication consent from **TN-001 (Abdullah bin Khalid)** and **TN-002 (Ubaid ur Rahman)**; self-reported roles/locations; no screenshots/photos/formal contracts. | **Participant-Supplied Written Statements (Non-Binding)** |
| **EV-08** | Existing Demonstration Video | [https://youtu.be/XFVKTUw3sGo](https://youtu.be/XFVKTUw3sGo), `docs/video/TerraNexus_AI_Milestone3_Demo_1080p.mp4` | Existing working demonstration video verified accessible online; updated 3-minute final competition production script, storyboard & SRT prepared in `docs/video/FINAL_COMPETITION_VIDEO_PACKAGE.md`. | **Verified Public Video + Production Package** |

---

## 2. Explicitly Pending Evidence (Not Yet Executed — Never Fabricated)

| Pending ID | Item | Current Status | Execution Guide |
|---|---|---|---|
| **PEND-01** | Physical two-point `COM6` dry/moist soil calibration | **Pending** (`COM6` remains honestly marked `UNCALIBRATED`) | `docs/SCIENTIFIC_VALIDATION.md` §4.2 & `LAUNCH_CALIBRATION_WIZARD.bat` |
| **PEND-02** | 30–60 minute Arduino Uno `COM6` reliability soak test | **Pending** (short 34-packet verification completed; multi-hour soak pending) | `docs/SCIENTIFIC_VALIDATION.md` §4.3 |
| **PEND-03** | Measured physical `mL` paired pot irrigation trial | **Pending** (logger & CSV/JSON export ready; real benchtop measurements pending) | `docs/SCIENTIFIC_VALIDATION.md` §4.4 |
| **PEND-04** | Structured 5-minute timed external-user usability sessions | **Pending** (unfilled templates preserved in `EXTERNAL_USER_TESTING.md` §§3–4) | `EXTERNAL_USER_TESTING.md` §2 |
| **PEND-05** | Formal Al Dhafra farm pilot agreement / local entity MOU | **None Claimed** (leave optional Tatweer partnership field empty) | `docs/PILOT_ADOPTION_PLAN.md` |
