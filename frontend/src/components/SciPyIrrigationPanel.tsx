"use client";

import React, { useEffect, useState } from "react";
import { BarChart3, Play } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/AppContext";

export function SciPyIrrigationPanel() {
  const { unoStatus } = useApp();
  const [budget, setBudget] = useState(300);
  const [horizon, setHorizon] = useState(12);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const run = async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/api/irrigation/optimize", {
        method: "POST",
        body: JSON.stringify({ water_budget_liters: budget, horizon_hours: horizon }),
      });
      setResult(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    run();
  }, []);

  return (
    <div className="rounded-2xl border border-forest-300 bg-white p-5 shadow-sm dark:border-emerald-900 dark:bg-graphite-900">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-5 w-5 text-forest-700 dark:text-emerald-400" />
          <div>
            <h2 className="text-base font-extrabold text-forest-900 dark:text-sand-50">
              Constrained Multi-Zone Water Allocation Optimizer (SciPy HiGHS LP)
            </h2>
            <p className="text-xs text-graphite-600 dark:text-sand-400">
              Simulated comparison of Threshold-Based vs Equal Budget Split vs Priority-Weighted SciPy Optimization.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <label className="font-semibold">
            Water Budget (L):
            <input
              type="number"
              min={50}
              max={2000}
              step={25}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              className="ml-1.5 w-20 rounded border border-sand-300 px-2 py-1 dark:border-graphite-700 dark:bg-graphite-800"
            />
          </label>
          <label className="font-semibold">
            Horizon (h):
            <input
              type="number"
              min={4}
              max={48}
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
              className="ml-1.5 w-16 rounded border border-sand-300 px-2 py-1 dark:border-graphite-700 dark:bg-graphite-800"
            />
          </label>
          <button
            onClick={run}
            disabled={loading}
            className="inline-flex items-center gap-1 rounded-lg bg-forest-700 px-3 py-1.5 font-bold text-white hover:bg-forest-800"
          >
            <Play className="h-3.5 w-3.5" /> {loading ? "Solving..." : "Run Optimizer"}
          </button>
        </div>
      </div>

      {unoStatus?.connected && unoStatus?.latest_reading && (
        <div className="mt-3 rounded-xl border border-emerald-400/50 bg-emerald-50/70 px-3 py-2 text-xs text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-200">
          <strong>Live TerraNode UNO ({unoStatus.port})</strong> feeding Zone {unoStatus.zone_id}: Soil{" "}
          <strong>
            {unoStatus.latest_reading.soil_moisture_percent != null
              ? `${unoStatus.latest_reading.soil_moisture_percent}%`
              : `Uncalibrated (RAW ${unoStatus.latest_reading.soil_moisture_raw})`}
          </strong>
          , Temp <strong>{unoStatus.latest_reading.air_temperature_c ?? "null"}°C</strong>, VPD{" "}
          <strong>{unoStatus.latest_reading.air_vpd_kpa ?? "null"} kPa</strong>. Output below is an{" "}
          <strong>irrigation proposal</strong> (no physical pump actuation required).
        </div>
      )}

      {result?.strategies && (
        <div className="mt-4 space-y-3">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-sand-300 dark:border-graphite-700">
                  <th className="py-2 pr-3">Strategy</th>
                  <th className="py-2 pr-3">Respects Cap</th>
                  <th className="py-2 pr-3">Water Used (L)</th>
                  <th className="py-2 pr-3">Unmet Demand (L)</th>
                  <th className="py-2 pr-3">Stress-Weighted Deficit</th>
                  <th className="py-2">Over-Application (L)</th>
                </tr>
              </thead>
              <tbody>
                {Object.values(result.strategies).map((s: any) => (
                  <tr key={s.strategy} className="border-b border-sand-200 dark:border-graphite-800">
                    <td className="py-2 pr-3 font-bold">{s.strategy}</td>
                    <td className="py-2 pr-3">{s.respects_water_budget ? "Yes" : "No"}</td>
                    <td className="py-2 pr-3 font-mono">{s.simulated_water_used_l} L</td>
                    <td className="py-2 pr-3 font-mono">{s.simulated_unmet_demand_l} L</td>
                    <td className="py-2 pr-3 font-mono font-bold text-forest-800 dark:text-emerald-400">
                      {s.stress_weighted_unmet_score}
                    </td>
                    <td className="py-2 font-mono">{s.simulated_over_application_l} L</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] text-graphite-500">
            Simulated scenario comparison only — does not claim real-world water savings without physical flow-meter validation.
          </p>
        </div>
      )}
    </div>
  );
}
