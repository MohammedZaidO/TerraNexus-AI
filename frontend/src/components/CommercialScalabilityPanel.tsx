"use client";

import React, { useState } from "react";
import { Building2, Calculator, DollarSign, Info } from "lucide-react";

export function CommercialScalabilityPanel() {
  const [tier, setTier] = useState<"starter" | "greenhouse_1ha">("greenhouse_1ha");
  const [annualWaterM3, setAnnualWaterM3] = useState(6000);
  const [waterTariffAed, setWaterTariffAed] = useState(7.84);
  const [energyAedPerM3, setEnergyAedPerM3] = useState(0.14);
  const [reductionPct, setReductionPct] = useState(8);

  const capexAed = tier === "starter" ? 155 : 3880;
  const annualMaintAed = tier === "starter" ? 25 : 320;
  const annualLicenseAed = tier === "starter" ? 0 : 720;
  const tco3YrAed = capexAed + 3 * (annualMaintAed + annualLicenseAed);

  const effectiveWaterM3 = tier === "starter" ? Math.min(annualWaterM3, 600) : annualWaterM3;
  const savedM3 = (effectiveWaterM3 * reductionPct) / 100;
  const annualSavingsAed = savedM3 * (waterTariffAed + energyAedPerM3);
  const netAnnualBenefit = annualSavingsAed - (annualMaintAed + annualLicenseAed);
  const paybackYears = netAnnualBenefit > 0 ? capexAed / netAnnualBenefit : null;

  return (
    <section className="card-industrial space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Building2 className="h-5 w-5 text-forest-700 dark:text-emerald-400" />
          <div>
            <h2 className="text-sm font-extrabold uppercase tracking-wider text-forest-900 dark:text-sand-100">
              Commercial Scalability &amp; UAE Unit Economics (AED Planning Model)
            </h2>
            <p className="text-[11px] text-graphite-700 dark:text-sand-300">
              Editable Al Dhafra BOM, 3-Year TCO, and ROI payback sensitivity. Explicitly labeled estimates — zero claimed subsidies, partnerships, or guaranteed savings.
            </p>
          </div>
        </div>
        <div className="flex gap-1.5">
          <button
            type="button"
            onClick={() => setTier("starter")}
            className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
              tier === "starter" ? "bg-forest-700 text-white" : "border border-sand-300 bg-white text-forest-900 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-200"
            }`}
          >
            Starter Node (~155 AED)
          </button>
          <button
            type="button"
            onClick={() => setTier("greenhouse_1ha")}
            className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
              tier === "greenhouse_1ha" ? "bg-forest-700 text-white" : "border border-sand-300 bg-white text-forest-900 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-200"
            }`}
          >
            1-Ha Greenhouse Kit (~3,880 AED)
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="rounded-xl border border-sand-300 bg-sand-50 p-3 text-xs dark:border-graphite-700 dark:bg-graphite-800">
          <div className="font-bold">Baseline Water (m³/yr)</div>
          <input
            type="number"
            value={annualWaterM3}
            onChange={(e) => setAnnualWaterM3(Math.max(50, Number(e.target.value)))}
            className="mt-1 w-full rounded border border-sand-300 bg-white px-2 py-1 font-mono text-xs dark:border-graphite-600 dark:bg-graphite-900"
          />
        </label>
        <label className="rounded-xl border border-sand-300 bg-sand-50 p-3 text-xs dark:border-graphite-700 dark:bg-graphite-800">
          <div className="font-bold">Water Tariff (AED/m³)</div>
          <input
            type="number"
            step="0.1"
            value={waterTariffAed}
            onChange={(e) => setWaterTariffAed(Math.max(0, Number(e.target.value)))}
            className="mt-1 w-full rounded border border-sand-300 bg-white px-2 py-1 font-mono text-xs dark:border-graphite-600 dark:bg-graphite-900"
          />
        </label>
        <label className="rounded-xl border border-sand-300 bg-sand-50 p-3 text-xs dark:border-graphite-700 dark:bg-graphite-800">
          <div className="font-bold">Pumping Energy (AED/m³)</div>
          <input
            type="number"
            step="0.02"
            value={energyAedPerM3}
            onChange={(e) => setEnergyAedPerM3(Math.max(0, Number(e.target.value)))}
            className="mt-1 w-full rounded border border-sand-300 bg-white px-2 py-1 font-mono text-xs dark:border-graphite-600 dark:bg-graphite-900"
          />
        </label>
        <label className="rounded-xl border border-sand-300 bg-sand-50 p-3 text-xs dark:border-graphite-700 dark:bg-graphite-800">
          <div className="font-bold">Modeled Water Reduction (%)</div>
          <input
            type="range"
            min={2}
            max={20}
            value={reductionPct}
            onChange={(e) => setReductionPct(Number(e.target.value))}
            className="mt-2 w-full"
          />
          <div className="font-mono text-[11px] font-bold text-forest-800 dark:text-emerald-300">{reductionPct}% (hypothetical)</div>
        </label>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-xl border border-sand-300 bg-white p-3 dark:border-graphite-700 dark:bg-graphite-900">
          <div className="text-[10px] font-bold uppercase text-graphite-600 dark:text-sand-400">Est. Hardware + Setup CapEx</div>
          <div className="mt-1 font-mono text-lg font-extrabold text-forest-900 dark:text-sand-100">{capexAed.toLocaleString()} AED</div>
        </div>
        <div className="rounded-xl border border-sand-300 bg-white p-3 dark:border-graphite-700 dark:bg-graphite-900">
          <div className="text-[10px] font-bold uppercase text-graphite-600 dark:text-sand-400">3-Year TCO (incl. Maint/SaaS)</div>
          <div className="mt-1 font-mono text-lg font-extrabold text-forest-900 dark:text-sand-100">{tco3YrAed.toLocaleString()} AED</div>
        </div>
        <div className="rounded-xl border border-sand-300 bg-white p-3 dark:border-graphite-700 dark:bg-graphite-900">
          <div className="text-[10px] font-bold uppercase text-graphite-600 dark:text-sand-400">Modeled Annual Cost Delta</div>
          <div className="mt-1 font-mono text-lg font-extrabold text-emerald-700 dark:text-emerald-300">
            {Math.round(annualSavingsAed).toLocaleString()} AED/yr
          </div>
          <div className="text-[10px] text-graphite-600 dark:text-sand-400">{Math.round(savedM3)} m³/yr modeled</div>
        </div>
        <div className="rounded-xl border border-sand-300 bg-white p-3 dark:border-graphite-700 dark:bg-graphite-900">
          <div className="text-[10px] font-bold uppercase text-graphite-600 dark:text-sand-400">Est. Simple Payback</div>
          <div className="mt-1 font-mono text-lg font-extrabold text-forest-900 dark:text-sand-100">
            {paybackYears ? `${paybackYears.toFixed(1)} yrs` : "N/A (net <= 0)"}
          </div>
        </div>
      </div>

      <div className="flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-2.5 text-[11px] text-amber-950 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
        <Info className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          <strong>Disclosure:</strong> Planning estimates only (see <code>docs/COMMERCIAL_SCALABILITY_AED.md</code> &amp; 4-week shadow-mode pilot in <code>docs/AL_DHAFRA_PILOT_PROPOSAL.md</code>). Actual ROI depends on measured pilot water savings and local groundwater vs. municipal tariffs. Offline-first core operates without internet connectivity.
        </span>
      </div>
    </section>
  );
}
