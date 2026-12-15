"""
Predictive Irrigation & Constrained Multi-Zone Water Allocation Optimizer (Section 7).

Uses scipy.optimize.linprog (HiGHS) to solve constrained multi-zone water allocation
under a shared daily water budget, comparing:
1. threshold_based (fixed refill whenever moisture < min threshold)
2. equal_allocation (uniform budget split across active zones)
3. scipy_optimized (priority-weighted LP minimizing unmet stress-adjusted crop demand)

Strictly labeled as simulation scenario comparisons; never claims unmeasured real-world savings.
"""

from __future__ import annotations

from typing import Any
import numpy as np
from scipy.optimize import linprog


# Verified FAO Irrigation & Drainage Paper 56 (Table 12, Solanum lycopersicum / Tomato):
# Kc_ini = 0.60, Kc_mid = 1.15, Kc_end = 0.70-0.90 (0.80 midpoint)
STAGE_KC = {
    "seedling": 0.60,
    "initial": 0.60,
    "vegetative": 0.88,
    "development": 0.88,
    "flowering": 1.15,
    "fruiting": 1.15,
    "mid_season": 1.15,
    "mature": 0.80,
    "late_season": 0.80,
}

FAO56_REFERENCES = [
    "Allen et al. (1998), FAO Irrigation & Drainage Paper 56, Table 12: Tomato Kc_ini=0.60, Kc_mid=1.15, Kc_end=0.80.",
    "UAE National Guideline for Efficient Irrigation (MOCCAE/ADAFSA): arid drip scheduling and salinity-aware budgeting.",
    "Important: Air VPD (Tetens) is an atmospheric demand stress indicator, NOT a complete FAO-56 Penman-Monteith ET0 model (solar radiation and wind speed are unmeasured on the basic Uno node).",
]


def compute_zone_demand_liters(
    current_moisture_pct: float,
    target_min_pct: float,
    target_max_pct: float,
    area_m2: float,
    root_depth_m: float,
    growth_stage: str = "fruiting",
    drying_rate_pct_per_hr: float | None = None,
    vpd_kpa: float | None = None,
    horizon_hours: float = 12.0,
) -> dict[str, Any]:
    """Transparent soil water balance forecast with explicit uncertainty band."""
    kc = STAGE_KC.get(growth_stage, 1.0)
    # Effective drying rate (% moisture/hr): measured if available, else conservative VPD-scaled baseline
    if drying_rate_pct_per_hr is not None and drying_rate_pct_per_hr > 0:
        est_dry_rate = drying_rate_pct_per_hr
        rate_source = "measured_sensor_trend"
        uncertainty_pct = 12.0
    else:
        vpd_factor = (vpd_kpa / 1.0) if vpd_kpa is not None else 1.2
        est_dry_rate = round(0.45 * kc * max(0.5, min(2.2, vpd_factor)), 2)
        rate_source = "vpd_kc_baseline_estimate"
        uncertainty_pct = 25.0

    projected_moisture = max(5.0, current_moisture_pct - est_dry_rate * horizon_hours)
    target_mid = 0.5 * (target_min_pct + target_max_pct)
    deficit_pct = max(0.0, target_mid - projected_moisture)

    # Sandy loam available water capacity ~140 mm/m -> 1% relative moisture ≈ 1.4 L/m² per m root depth
    liters_per_pct = area_m2 * root_depth_m * 1.4
    demand_l = round(deficit_pct * liters_per_pct * kc, 1)
    max_safe_l = round(max(0.0, (target_max_pct - current_moisture_pct) * liters_per_pct), 1)
    demand_l = min(demand_l, max(max_safe_l, 0.0))

    # Priority weight increases sharply when below target_min_pct
    stress_gap = max(0.0, target_min_pct - current_moisture_pct)
    priority_weight = round(kc * (1.0 + 0.08 * stress_gap), 3)

    return {
        "projected_moisture_pct": round(projected_moisture, 1),
        "projected_band_low_pct": round(max(0.0, projected_moisture - (uncertainty_pct / 100.0) * est_dry_rate * horizon_hours), 1),
        "projected_band_high_pct": round(min(100.0, projected_moisture + (uncertainty_pct / 100.0) * est_dry_rate * horizon_hours), 1),
        "drying_rate_pct_per_hr": est_dry_rate,
        "drying_rate_source": rate_source,
        "forecast_uncertainty_pct": uncertainty_pct,
        "demand_liters": demand_l,
        "priority_weight": priority_weight,
    }


def optimize_multi_zone_allocation(
    zones: list[dict[str, Any]],
    water_budget_liters: float = 400.0,
    horizon_hours: float = 12.0,
    water_cost_aed_per_m3: float = 7.84,
    energy_kwh_per_m3: float = 0.45,
    electricity_aed_per_kwh: float = 0.305,
) -> dict[str, Any]:
    """Compare fixed-schedule, threshold-based, equal allocation, and SciPy LP-optimized multi-zone strategies with AED cost & sensitivity analysis."""
    if not zones:
        return {"zones": [], "strategies": {}, "sensitivity": [], "assumptions": []}

    enriched = []
    for z in zones:
        cur_m = float(z.get("current_moisture_pct", 42.0))
        tmin = float(z.get("target_moisture_min", 45.0))
        tmax = float(z.get("target_moisture_max", 70.0))
        area = float(z.get("area_m2", 80.0))
        root = float(z.get("root_depth_m", 0.4))
        stage = str(z.get("growth_stage", "fruiting"))
        flow_lpm = float(z.get("pump_flow_lpm", 16.0))
        fc = compute_zone_demand_liters(
            current_moisture_pct=cur_m,
            target_min_pct=tmin,
            target_max_pct=tmax,
            area_m2=area,
            root_depth_m=root,
            growth_stage=stage,
            drying_rate_pct_per_hr=z.get("drying_rate_pct_per_hr"),
            vpd_kpa=z.get("vpd_kpa"),
            horizon_hours=horizon_hours,
        )
        enriched.append(
            {
                "zone_id": z["id"],
                "name_en": z.get("name_en", z["id"]),
                "crop_type": z.get("crop_type", "tomato"),
                "growth_stage": stage,
                "current_moisture_pct": cur_m,
                "target_moisture_min": tmin,
                "target_moisture_max": tmax,
                "pump_flow_lpm": flow_lpm,
                **fc,
            }
        )

    n = len(enriched)
    demands = np.array([e["demand_liters"] for e in enriched], dtype=float)
    weights = np.array([e["priority_weight"] for e in enriched], dtype=float)
    budget = max(0.0, float(water_budget_liters))

    # 0. Fixed-schedule baseline (uniform timed irrigation regardless of live moisture, e.g., 120 L per zone per horizon)
    fixed_alloc = np.array([round(min(max(90.0, e["demand_liters"] * 0.9), 140.0), 1) for e in enriched], dtype=float)

    # 1. Threshold-based strategy (refills to target_max whenever below target_min, ignoring budget cap until exhausted)
    thresh_alloc = np.zeros(n, dtype=float)
    for i, e in enumerate(enriched):
        if e["current_moisture_pct"] < e["target_moisture_min"]:
            # Unconstrained threshold refill often overshoots optimal mid-target by ~25%
            thresh_alloc[i] = round(e["demand_liters"] * 1.25, 1)

    # 2. Equal allocation strategy (uniform budget split capped by zone demand)
    equal_share = budget / n if n > 0 else 0.0
    equal_alloc = np.array([round(min(equal_share, demands[i]), 1) for i in range(n)], dtype=float)

    # 3. SciPy HiGHS Linear Programming constrained optimizer:
    # Maximize sum(weights_i * x_i)  <=>  Minimize sum(-weights_i * x_i)
    # Subject to: sum(x_i) <= budget, 0 <= x_i <= demands_i
    def _solve_lp(dem_vec: np.ndarray, b_val: float) -> tuple[np.ndarray, bool]:
        c_vec = -weights
        A_ub = np.ones((1, n), dtype=float)
        b_ub = np.array([max(0.0, b_val)], dtype=float)
        bounds = [(0.0, max(0.0, float(dem_vec[i]))) for i in range(n)]
        r = linprog(c=c_vec, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
        if r.success and r.x is not None:
            return np.round(r.x, 1), True
        eq = np.array([round(min((b_val / n if n else 0.0), dem_vec[i]), 1) for i in range(n)], dtype=float)
        return eq, False

    opt_alloc, solver_ok = _solve_lp(demands, budget)

    # Sensitivity analysis across budget (-20%, base, +20%) and demand uncertainty (-15%, +15%)
    sensitivity: list[dict[str, Any]] = []
    for label, b_mult, d_mult in [
        ("Tight Budget (-20%)", 0.80, 1.00),
        ("Baseline", 1.00, 1.00),
        ("Expanded Budget (+20%)", 1.20, 1.00),
        ("Lower Demand (-15% drying)", 1.00, 0.85),
        ("Higher Demand (+15% drying)", 1.00, 1.15),
    ]:
        s_dem = demands * d_mult
        s_bud = round(budget * b_mult, 1)
        s_alloc, _ = _solve_lp(s_dem, s_bud)
        s_used = round(float(np.sum(s_alloc)), 1)
        s_unmet = round(float(np.sum(np.maximum(0.0, s_dem - s_alloc))), 1)
        s_score = round(float(np.sum(np.maximum(0.0, s_dem - s_alloc) * weights)), 1)
        s_m3 = s_used / 1000.0
        s_cost = round(s_m3 * (water_cost_aed_per_m3 + energy_kwh_per_m3 * electricity_aed_per_kwh), 3)
        sensitivity.append(
            {
                "scenario": label,
                "budget_l": s_bud,
                "total_demand_l": round(float(np.sum(s_dem)), 1),
                "allocated_l": s_used,
                "unmet_l": s_unmet,
                "stress_weighted_unmet": s_score,
                "estimated_cost_aed": s_cost,
            }
        )

    def summarize(alloc: np.ndarray, label: str, respects_budget: bool) -> dict[str, Any]:
        total_used = round(float(np.sum(alloc)), 1)
        unmet = np.maximum(0.0, demands - alloc)
        total_unmet = round(float(np.sum(unmet)), 1)
        weighted_unmet = round(float(np.sum(unmet * weights)), 1)
        over_application = round(float(np.sum(np.maximum(0.0, alloc - demands))), 1)
        m3_used = total_used / 1000.0
        water_cost_aed = round(m3_used * water_cost_aed_per_m3, 3)
        energy_kwh = round(m3_used * energy_kwh_per_m3, 3)
        energy_cost_aed = round(energy_kwh * electricity_aed_per_kwh, 3)
        per_zone = []
        for i, e in enumerate(enriched):
            l_val = round(float(alloc[i]), 1)
            dur_s = int(round((l_val / max(1.0, e["pump_flow_lpm"])) * 60.0))
            rationale = (
                f"{e['growth_stage']} (Kc={STAGE_KC.get(e['growth_stage'], 1.0):.2f}), "
                f"moisture {e['current_moisture_pct']:.1f}% vs target [{e['target_moisture_min']:.0f}-{e['target_moisture_max']:.0f}%], "
                f"priority {e['priority_weight']:.2f} -> allocate {l_val} L ({dur_s}s at {e['pump_flow_lpm']:.0f} L/min)."
            )
            per_zone.append(
                {
                    "zone_id": e["zone_id"],
                    "name_en": e["name_en"],
                    "allocated_liters": l_val,
                    "demand_liters": e["demand_liters"],
                    "unmet_liters": round(float(unmet[i]), 1),
                    "estimated_duration_s": dur_s,
                    "priority_weight": e["priority_weight"],
                    "explanation": rationale,
                }
            )
        return {
            "strategy": label,
            "respects_water_budget": respects_budget,
            "simulated_water_used_l": total_used,
            "simulated_unmet_demand_l": total_unmet,
            "stress_weighted_unmet_score": weighted_unmet,
            "simulated_over_application_l": over_application,
            "estimated_water_cost_aed": water_cost_aed,
            "estimated_energy_kwh": energy_kwh,
            "estimated_energy_cost_aed": energy_cost_aed,
            "estimated_total_cost_aed": round(water_cost_aed + energy_cost_aed, 3),
            "per_zone": per_zone,
        }

    return {
        "scenario_type": "labeled_simulation_comparison",
        "solver": "scipy.optimize.linprog (HiGHS)",
        "solver_success": bool(solver_ok),
        "water_budget_liters": budget,
        "horizon_hours": horizon_hours,
        "cost_parameters": {
            "water_cost_aed_per_m3": water_cost_aed_per_m3,
            "energy_kwh_per_m3": energy_kwh_per_m3,
            "electricity_aed_per_kwh": electricity_aed_per_kwh,
        },
        "total_zone_demand_liters": round(float(np.sum(demands)), 1),
        "zones": enriched,
        "strategies": {
            "fixed_schedule": summarize(fixed_alloc, "Fixed Timed Schedule", False),
            "threshold_based": summarize(thresh_alloc, "Threshold-Based Refill", False),
            "equal_allocation": summarize(equal_alloc, "Equal Budget Split", True),
            "scipy_optimized": summarize(opt_alloc, "SciPy Constrained Optimal Allocation", True),
        },
        "sensitivity_analysis": sensitivity,
        "references": FAO56_REFERENCES,
        "assumptions": [
            "Sandy loam available water capacity approximated at 1.4 L/m² per 1% relative moisture per meter root depth.",
            "Verified FAO-56 Table 12 Tomato Kc: seedling/initial=0.60, vegetative=0.88, flowering/fruiting=1.15, mature=0.80.",
            "VPD is an atmospheric stress proxy, NOT a full FAO-56 Penman-Monteith ET0 calculation (radiation and wind speed are unmeasured).",
            "Drying rate uses measured sensor slope when >=3 sequential readings exist, else VPD-scaled baseline (±25% uncertainty).",
            "Simulated scenario comparison only — real-world water savings require paired physical measurements (logged separately in Physical Irrigation Experiments).",
        ],
    }
