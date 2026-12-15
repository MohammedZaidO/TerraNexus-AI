"use client";

import React, { useCallback, useEffect, useState } from "react";
import { TrendingUp } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/AppContext";
import { CommercialScalabilityPanel } from "@/components/CommercialScalabilityPanel";

export default function BusinessAnalyticsPage() {
  const { lang, t } = useApp();
  const [waterCost, setWaterCost] = useState(7.8);
  const [baselineL, setBaselineL] = useState(420);
  const [savingsPct, setSavingsPct] = useState(20);
  const [capex, setCapex] = useState(4800);
  const [data, setData] = useState<any>(null);

  const load = useCallback(async () => {
    const res = await apiFetch(
      `/api/analytics/business?water_cost_aed_per_m3=${waterCost}&baseline_daily_liters=${baselineL}&hypothetical_savings_pct=${savingsPct}&hardware_capex_aed=${capex}`
    );
    setData(res);
  }, [waterCost, baselineL, savingsPct, capex]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  if (!data) return <div className="p-6 text-sm">Loading Business Intelligence...</div>;

  const m = data.measured_outcomes;
  const h = data.hypothetical_projections;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
          {t("navAnalytics")}
        </h1>
        <p className="text-xs text-graphite-700 dark:text-sand-300">
          {lang === "ar"
            ? "فصل صارم بين النتائج المقاسة من سجلات المنصة والسيناريوهات المالية الافتراضية."
            : "Strict separation between measured platform outcomes and hypothetical financial ROI scenarios."}
        </p>
      </div>

      {/* Measured Outcomes */}
      <section className="card-industrial space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
            1. {lang === "ar" ? "النتائج المقاسة (سجلات النظام)" : "Measured Outcomes (Platform Logs)"}
          </h2>
          <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-900 dark:bg-emerald-950 dark:text-emerald-300">
            MEASURED
          </span>
        </div>
        <div className="grid grid-cols-2 gap-3 font-mono sm:grid-cols-4 lg:grid-cols-7">
          {[
            ["UNO Live Pkts", String(m.uno_hardware_readings_logged ?? 0)],
            ["Delivered Water", `${m.total_water_delivered_liters} L`],
            ["Expected Water", `${m.total_water_expected_liters} L`],
            ["Soil Samples", String(m.soil_samples_collected)],
            ["Plant Inspections", String(m.plant_inspections_completed)],
            ["Irrigations", String(m.irrigation_missions_completed)],
            ["Cmd Completion", `${m.command_completion_rate_pct}%`],
          ].map(([k, v]) => (
            <div key={k} className="rounded-xl bg-sand-50 p-3 dark:bg-graphite-800">
              <div className="text-[10px] uppercase text-graphite-700 dark:text-sand-400">{k}</div>
              <div className="mt-1 text-lg font-extrabold text-forest-900 dark:text-sand-50">{v}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Hypothetical Financial Scenario */}
      <section className="card-industrial space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-bold text-forest-900 dark:text-sand-50">
            <TrendingUp className="h-4 w-4 text-amber-600" />
            <span>
              2. {lang === "ar" ? "سيناريو العائد الافتراضي (غير مثبت ميدانياً)" : "Hypothetical ROI Scenario (Not Validated Field Savings)"}
            </span>
          </div>
          <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-900 dark:bg-amber-950 dark:text-amber-300">
            HYPOTHETICAL
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-4 text-xs">
          <label>
            <span className="font-semibold">Water Tariff (AED/m³)</span>
            <input
              type="number"
              step="0.2"
              value={waterCost}
              onChange={(e) => setWaterCost(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 font-mono dark:border-graphite-700 dark:bg-graphite-800"
            />
          </label>
          <label>
            <span className="font-semibold">Baseline Daily Usage (L)</span>
            <input
              type="number"
              step="20"
              value={baselineL}
              onChange={(e) => setBaselineL(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 font-mono dark:border-graphite-700 dark:bg-graphite-800"
            />
          </label>
          <label>
            <span className="font-semibold">Assumed Savings (%)</span>
            <input
              type="number"
              step="5"
              value={savingsPct}
              onChange={(e) => setSavingsPct(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 font-mono dark:border-graphite-700 dark:bg-graphite-800"
            />
          </label>
          <label>
            <span className="font-semibold">Hardware CapEx (AED)</span>
            <input
              type="number"
              step="200"
              value={capex}
              onChange={(e) => setCapex(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 font-mono dark:border-graphite-700 dark:bg-graphite-800"
            />
          </label>
        </div>

        <div className="grid grid-cols-2 gap-3 font-mono sm:grid-cols-4">
          <div className="rounded-xl border border-amber-300/70 bg-amber-50/50 p-3 dark:border-amber-900 dark:bg-amber-950/30">
            <div className="text-[10px] uppercase">Projected Water Saved / yr</div>
            <div className="mt-1 text-lg font-extrabold">{h.projected_annual_water_saved_m3} m³</div>
          </div>
          <div className="rounded-xl border border-amber-300/70 bg-amber-50/50 p-3 dark:border-amber-900 dark:bg-amber-950/30">
            <div className="text-[10px] uppercase">Projected Water Savings</div>
            <div className="mt-1 text-lg font-extrabold">{h.projected_annual_water_savings_aed} AED</div>
          </div>
          <div className="rounded-xl border border-amber-300/70 bg-amber-50/50 p-3 dark:border-amber-900 dark:bg-amber-950/30">
            <div className="text-[10px] uppercase">Total Annual Benefit</div>
            <div className="mt-1 text-lg font-extrabold">{h.projected_total_annual_benefit_aed} AED</div>
          </div>
          <div className="rounded-xl border border-amber-300/70 bg-amber-50/50 p-3 dark:border-amber-900 dark:bg-amber-950/30">
            <div className="text-[10px] uppercase">Est. Payback</div>
            <div className="mt-1 text-lg font-extrabold">{h.estimated_payback_months} mo</div>
          </div>
        </div>
      </section>

      <CommercialScalabilityPanel />
    </div>
  );
}
