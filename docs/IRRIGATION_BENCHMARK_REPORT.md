# TerraNexus AI — Fair Constrained Irrigation Benchmark Report

**Provenance:** Reproducible 72-hour physics-guided counterfactual simulation (`backend/scripts/run_water_intelligence_benchmark.py` -> `frontend/public/demo-data/water_intelligence_benchmark.json`). Simulated outcomes are illustrative decision-support benchmarks and **not** measured physical field savings.

## 1. Benchmark Fairness & Mass-Balance Protocol

Every constrained strategy (`fixed_schedule_constrained`, `moisture_threshold_constrained`, `terranexus_evidence_aware`, `terranexus_robust_uncertainty_aware`) is evaluated under identical:
- Environmental hourly temperature and relative humidity time series (`72 h`)
- Initial root-zone soil moisture (`%`)
- Crop coefficient (`FAO-56` fruiting tomato, `Kc = 1.15`), reference zone area (`80 m²`), root depth (`0.40 m`), available water capacity (`140 mm/m`), and drip delivery efficiency (`90%`)
- Daily water cap (`daily_water_budget_l`)
- Crop stress definition (`moisture < 32.0%`, tracked as duration in hours and severity in `%-hr`)
- Exact mass balance verified to `< 1e-3 L` residual (`0.000 L` observed across all scenarios):
  `S_final = S_init + (L_applied * drip_efficiency) - L_ET - L_drainage`

An **Unconstrained Moisture Threshold Reference** is reported strictly separately to show unconstrained physical water demand without violating comparison fairness.

## 2. Reproducible 72-Hour Results

| Scenario (Daily Cap) | Safety State (Post-Approval) | Fixed (L / Stress) | Threshold (L / Stress) | TerraNexus Evidence-Aware (L / Stress) | TerraNexus Robust (L / Rob%) | Unconstrained Ref |
|---|---|---:|---:|---:|---:|---:|
| Normal (`27°C, 58% RH`, `750 L/d`) | `HUMAN_APPROVED_MANUAL_PLAN` | `2,250.0 / 0h` | `2,250.0 / 0h` | **`2,131.5 / 0h`** (`-118.5 L`, `-5.27%`) | `2,250.0 / 100%` | `2,534.9 L` |
| Extreme Heat (`43°C, 35% RH`, `2,400 L/d`) | `HUMAN_APPROVED_MANUAL_PLAN` | `2,520.0 / 61h` | `7,200.0 / 0h` | **`7,051.3 / 0h`** (`-148.7 L`, `-2.07%` vs Threshold) | `7,152.5 / 100%` | `7,655.3 L` |
| High VPD (`35°C, 39.5% RH, 3.40 kPa`, `1,800 L/d`) | `HUMAN_APPROVED_MANUAL_PLAN` | `2,520.0 / 53h` | `4,877.3 / 0h` | `4,890.9 / 0h` | `4,955.5 / 100%` | `5,146.4 L` |
| Limited Water (`450 L/d`) | `HUMAN_APPROVED_MANUAL_PLAN` | `1,350.0 / 51h` | `1,350.0 / 46h` | `1,350.0 / 46h` (matches Threshold under deficit) | `1,350.0 / 0%` | `5,012.5 L` |
| Recorded COM6 (`ADC 613`, Uncalibrated) | `INSUFFICIENT_EVIDENCE` | `2,250.0 / 0h` | `2,250.0 / 0h` | `0.0 L` automated + manual fallback guidance | `0.0 L` automated | `2,491.8 L` |
| Sensor Dropout (Missing Soil) | `INSUFFICIENT_EVIDENCE` | `2,250.0 / 0h` | `2,250.0 / 0h` | `0.0 L` automated + manual fallback guidance | `0.0 L` automated | `3,765.1 L` |
| Stale Telemetry (`18 h` Old) | `MANUAL_INSPECTION_REQUIRED` | `2,250.0 / 0h` | `2,250.0 / 0h` | `0.0 L` automated + manual fallback guidance | `0.0 L` automated | `3,757.1 L` |
| Conflicting Dual Probes (`36%` vs `74%`) | `MANUAL_INSPECTION_REQUIRED` | `2,250.0 / 59h` | `2,250.0 / 35h` | `0.0 L` automated + manual fallback guidance | `0.0 L` automated | `4,233.2 L` |

## 3. Robustness & Measurement Prioritization Definitions

- **Robustness Percentage (`denominator = 5`):** Share of 5 deterministic uncertainty perturbations (`VPD × [0.85, 1.00, 1.15]`, `AWC × [0.90, 1.00, 1.10]`, `drip efficiency ±0.05`) achieving `0` crop-stress hours while obeying `daily_water_budget_l`. `100%` applies strictly to these 5 evaluated scenarios, not universal real-world reliability; `0%` under limited water reflects that `450 L/day` cannot eliminate crop stress in any envelope scenario.
- **Measurement Prioritization:** Sensitivity-based one-at-a-time perturbation span (`|demand_high - demand_low|`, full-range `L / 12h horizon` on the `80 m² × 0.40 m` reference zone), explicitly **not** formal Bayesian EVPI. For uncalibrated probes, `#1 Two-point soil moisture calibration` produces a `1,468.9 L / 12h` full-range span (`±734.5 L` half-range).
- **Agricultural Fallback Safety Scope:** Blocking unsafe automation sets `zero_irrigation_recommended = False`. The `180 L` protective pulse (`2.25 mm` gross depth) is strictly scoped to the `80 m²` simulated reference greenhouse zone when bounded by daily water capacity; when verified zone geometry is unavailable, `interim_protective_pulse_l` is `None` and qualified manual inspection guidance is issued instead.
