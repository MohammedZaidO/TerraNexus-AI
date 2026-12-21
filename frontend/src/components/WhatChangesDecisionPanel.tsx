"use client";

import React, { useEffect, useState } from "react";
import { GitCompareArrows, ShieldAlert } from "lucide-react";
import { useApp } from "./AppContext";

interface GridPoint {
  daily_water_budget_l: number;
  evidence_state: string;
  threshold_water_l: number;
  threshold_stress_hours: number;
  terranexus_water_l: number;
  terranexus_stress_hours: number;
  water_diff_l: number;
  outcome_band: string;
}

interface GridTransition {
  from_cap_l: number;
  to_cap_l: number;
  from_outcome: string;
  to_outcome: string;
  from_point: GridPoint;
  to_point: GridPoint;
}

interface GridSweep {
  scenario_id: string;
  title_en: string;
  title_ar: string;
  held_fixed: {
    crop: string;
    horizon_hours: number;
    initial_moisture_pct: number | null;
    soil_adc_raw: number | null;
    air_temp_c: number;
    air_rh_pct: number;
    calibrated: boolean;
  };
  grid_resolution_l: number;
  tested_caps_l: number[];
  points: GridPoint[];
  transitions: GridTransition[];
  no_interpolation_note: string;
}

function outcomeLabel(band: string, isAr: boolean): string {
  switch (band) {
    case "CROP_STRESS_INCURRED":
      return isAr ? "إجهاد محصولي محاكي (>0 ساعة)" : "Modelled crop stress (>0 h)";
    case "ZERO_STRESS_EQUAL_WATER":
      return isAr ? "صفر إجهاد (نفس كمية المياه)" : "0 h stress (equal water)";
    case "ZERO_STRESS_WATER_SAVED":
      return isAr ? "صفر إجهاد مع توفير مائي محاكي" : "0 h stress with simulated water savings";
    case "AUTOMATION_BLOCKED_UNCALIBRATED":
      return isAr ? "التشغيل الآلي متوقف (حساس غير معاير)" : "Automation blocked (uncalibrated probe)";
    default:
      return band;
  }
}

export function WhatChangesDecisionPanel() {
  const { lang } = useApp();
  const isAr = lang === "ar";
  const [sweeps, setSweeps] = useState<GridSweep[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>("normal_conditions");
  const [selectedCapIdx, setSelectedCapIdx] = useState<number>(9); // 750 L/day in normal

  useEffect(() => {
    let active = true;
    fetch("/demo-data/decision_sensitivity_grid.json")
      .then((r) => (r.ok ? r.json() : null))
      .then((doc) => {
        if (!active || !doc?.sweeps) return;
        setSweeps(doc.sweeps);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const sweep = sweeps.find((s) => s.scenario_id === selectedScenarioId) || sweeps[0];
  useEffect(() => {
    if (!sweep) return;
    if (sweep.scenario_id === "normal_conditions") {
      const idx = sweep.points.findIndex((p) => p.daily_water_budget_l === 750);
      setSelectedCapIdx(idx >= 0 ? idx : 0);
    } else if (sweep.scenario_id === "limited_water_supply") {
      const idx = sweep.points.findIndex((p) => p.daily_water_budget_l === 450);
      setSelectedCapIdx(idx >= 0 ? idx : 0);
    } else {
      setSelectedCapIdx(0);
    }
  }, [sweep?.scenario_id]);

  if (!sweep) return null;
  const activePoint = sweep.points[selectedCapIdx] || sweep.points[0];

  return (
    <section
      aria-labelledby="what-changes-heading"
      data-testid="what-changes-decision-panel"
      className="rounded-2xl border border-sand-300 bg-[#faf7f0] p-5 shadow-sm dark:border-graphite-700 dark:bg-graphite-900 sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <GitCompareArrows className="h-4 w-4 text-forest-800 dark:text-emerald-300" />
          <h2
            id="what-changes-heading"
            className="text-base font-extrabold text-forest-900 dark:text-sand-50 sm:text-lg"
          >
            {isAr ? "ما الذي يغيّر هذا القرار؟" : "What would change this decision?"}
          </h2>
        </div>
        <span className="rounded-full border border-sky-700/30 bg-sky-50 px-2.5 py-0.5 font-mono text-[11px] font-bold text-sky-900 dark:border-sky-700/60 dark:bg-sky-950/50 dark:text-sky-200">
          {isAr
            ? `محاكاة 72 ساعة • دقة الشبكة ${sweep.grid_resolution_l} لتر/يوم`
            : `72-hour simulation • ${sweep.grid_resolution_l} L/day grid step`}
        </span>
      </div>

      <p className="mt-1.5 text-xs leading-relaxed text-graphite-700 dark:text-sand-300">
        {isAr
          ? "نُبقي المحصول ورطوبة البداية والطقس ثابتة، ونغيّر فقط السقف المائي اليومي عبر شبكة اختبار موثّقة باستخدام المحرك الفعلي. لا نُخمّن أي عتبة دقيقة بين نقطتين مختبَرتين."
          : "Crop, initial soil moisture, and 72-hour weather stay fixed while only the daily water cap varies across a documented grid run on the existing engine. No exact threshold is inferred between tested points."}
      </p>

      {/* Scenario tabs */}
      <div className="mt-3 flex flex-wrap gap-1.5">
        {sweeps.map((s) => (
          <button
            key={s.scenario_id}
            type="button"
            onClick={() => setSelectedScenarioId(s.scenario_id)}
            data-testid={`sweep-tab-${s.scenario_id}`}
            className={`rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${
              s.scenario_id === sweep.scenario_id
                ? "border-forest-800 bg-forest-800 text-sand-50"
                : "border-sand-300 bg-white text-forest-900 hover:bg-sand-100 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
            }`}
          >
            {isAr ? s.title_ar : s.title_en}
          </button>
        ))}
      </div>

      {/* Documented transitions (handles multiple transitions AND no transition) */}
      <div className="mt-4">
        <h3 className="text-xs font-bold uppercase tracking-wide text-graphite-700 dark:text-sand-400">
          {isAr
            ? `التحوّلات المرصودة على الشبكة (${sweep.transitions.length})`
            : `Adjacent tested transitions (${sweep.transitions.length})`}
        </h3>

        {sweep.transitions.length === 0 ? (
          <div
            data-testid="sweep-no-transition"
            className="mt-2 flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950 dark:border-amber-800/70 dark:bg-amber-950/30 dark:text-amber-100"
          >
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <strong>
                {isAr
                  ? "لا يوجد تحوّل عبر أي سقف مائي مختبَر (300 إلى 900 لتر/يوم)."
                  : "No transition across any tested daily cap (300 to 900 L/day)."}
              </strong>{" "}
              {isAr
                ? "يبقى التشغيل الآلي محجوباً (0.0 لتر آلي) لأن الحساس غير معاير (ADC 613). تغيير السقف المائي لا يمكنه تجاوز غياب المعايرة."
                : "Automatic volume generation remains blocked (0.0 L automated) because the COM6 probe is uncalibrated (ADC 613). Raising the water budget cannot override missing calibration."}
            </div>
          </div>
        ) : (
          <div className="mt-2 grid gap-2.5 sm:grid-cols-2">
            {sweep.transitions.map((tr, idx) => (
              <div
                key={`${tr.from_cap_l}-${tr.to_cap_l}`}
                data-testid={`sweep-transition-${idx}`}
                className="rounded-xl border border-sand-300 bg-white p-3 text-xs dark:border-graphite-700 dark:bg-graphite-950"
              >
                <div className="font-mono text-[11px] font-bold text-forest-800 dark:text-emerald-300">
                  {isAr
                    ? `التحوّل #${idx + 1}: ${tr.from_cap_l} → ${tr.to_cap_l} لتر/يوم (خطوة ${sweep.grid_resolution_l} لتر)`
                    : `Transition #${idx + 1}: ${tr.from_cap_l} → ${tr.to_cap_l} L/day (${sweep.grid_resolution_l} L step)`}
                </div>
                <div className="mt-2 grid grid-cols-2 gap-2 font-mono text-[11px]">
                  <div className="rounded-lg bg-sand-50 p-2 dark:bg-graphite-900">
                    <div className="font-bold text-forest-900 dark:text-sand-100">
                      {tr.from_cap_l} L/day
                    </div>
                    <div className="mt-0.5 text-graphite-700 dark:text-sand-300">
                      TN: {tr.from_point.terranexus_water_l} L • {tr.from_point.terranexus_stress_hours}h
                    </div>
                    <div className="mt-0.5 text-[10px] text-amber-800 dark:text-amber-300">
                      {outcomeLabel(tr.from_outcome, isAr)}
                    </div>
                  </div>
                  <div className="rounded-lg bg-forest-50/70 p-2 dark:bg-emerald-950/30">
                    <div className="font-bold text-forest-900 dark:text-sand-100">
                      {tr.to_cap_l} L/day
                    </div>
                    <div className="mt-0.5 text-graphite-700 dark:text-sand-300">
                      TN: {tr.to_point.terranexus_water_l} L • {tr.to_point.terranexus_stress_hours}h
                    </div>
                    <div className="mt-0.5 text-[10px] text-emerald-800 dark:text-emerald-300">
                      {outcomeLabel(tr.to_outcome, isAr)}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Interactive tested-point inspector */}
      <div className="mt-4 rounded-xl border border-sand-200 bg-white p-3 dark:border-graphite-800 dark:bg-graphite-950">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-bold text-forest-900 dark:text-sand-50">
            {isAr ? "افحص أي نقطة مختبَرة على الشبكة:" : "Inspect any tested grid point:"}
          </span>
          <span className="font-mono text-[11px] font-bold text-forest-800 dark:text-emerald-300">
            {activePoint.daily_water_budget_l} L/day → {outcomeLabel(activePoint.outcome_band, isAr)}
          </span>
        </div>
        <div className="mt-2 flex flex-wrap gap-1">
          {sweep.points.map((pt, idx) => (
            <button
              key={pt.daily_water_budget_l}
              type="button"
              onClick={() => setSelectedCapIdx(idx)}
              className={`rounded-md px-2 py-1 font-mono text-[11px] font-semibold transition ${
                idx === selectedCapIdx
                  ? "bg-forest-800 text-sand-50"
                  : "border border-sand-300 bg-sand-50 text-graphite-800 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-200"
              }`}
            >
              {pt.daily_water_budget_l}
            </button>
          ))}
        </div>
        <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-graphite-700 dark:text-sand-300">
          <span>
            Threshold: <strong>{activePoint.threshold_water_l} L</strong> ({activePoint.threshold_stress_hours}h stress)
          </span>
          <span>
            TerraNexus: <strong>{activePoint.terranexus_water_l} L</strong> ({activePoint.terranexus_stress_hours}h stress)
          </span>
          <span>
            Evidence: <strong>{activePoint.evidence_state}</strong>
          </span>
        </div>
      </div>

      <p className="mt-2 text-[11px] text-graphite-700 dark:text-sand-400">
        {isAr
          ? "ملاحظة منهجية: تُعرض فقط النقاط المختبَرة فعلياً على الشبكة؛ لا يتم استنتاج أي حد فاصل دقيق بين قيمتين متجاورتين."
          : sweep.no_interpolation_note}
      </p>
    </section>
  );
}
