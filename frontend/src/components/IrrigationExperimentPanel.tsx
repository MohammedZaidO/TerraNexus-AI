"use client";

import React, { useEffect, useState } from "react";
import { Beaker, Download, PlusCircle, Trash2, Usb } from "lucide-react";
import { apiFetch, getApiBase } from "@/lib/api";
import { useApp } from "@/components/AppContext";

export function IrrigationExperimentPanel() {
  const { unoStatus } = useApp();
  const [data, setData] = useState<any>(null);
  const [experimentName, setExperimentName] = useState("Benchtop Tomato Trial");
  const [strategy, setStrategy] = useState("terranexus_guided");
  const [potId, setPotId] = useState("Pot-B");
  const [waterMl, setWaterMl] = useState("150");
  const [adcBefore, setAdcBefore] = useState("");
  const [adcAfter, setAdcAfter] = useState("");
  const [pctBefore, setPctBefore] = useState("");
  const [pctAfter, setPctAfter] = useState("");
  const [tempC, setTempC] = useState("");
  const [rhPct, setRhPct] = useState("");
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    try {
      const res = await apiFetch("/api/experiments/irrigation");
      setData(res);
    } catch {
      // ignore initial error
    }
  };

  useEffect(() => {
    load();
  }, []);

  const fillFromUno = () => {
    const latest = unoStatus?.latest_reading;
    if (!latest) {
      setErr("No live/recorded Uno reading available to autofill.");
      return;
    }
    setErr(null);
    if (latest.soil_moisture_raw != null) setAdcBefore(String(latest.soil_moisture_raw));
    if (latest.soil_moisture_percent != null) setPctBefore(String(latest.soil_moisture_percent));
    if (latest.air_temperature_c != null) setTempC(String(latest.air_temperature_c));
    if (latest.air_humidity_percent != null) setRhPct(String(latest.air_humidity_percent));
  };

  const addEntry = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      await apiFetch("/api/experiments/irrigation", {
        method: "POST",
        body: JSON.stringify({
          experiment_name: experimentName,
          strategy,
          pot_or_zone_id: potId,
          water_applied_ml: Number(waterMl),
          soil_adc_before: adcBefore ? Number(adcBefore) : null,
          soil_adc_after: adcAfter ? Number(adcAfter) : null,
          soil_moisture_pct_before: pctBefore ? Number(pctBefore) : null,
          soil_moisture_pct_after: pctAfter ? Number(pctAfter) : null,
          air_temperature_c: tempC ? Number(tempC) : null,
          air_humidity_percent: rhPct ? Number(rhPct) : null,
          notes: notes || null,
        }),
      });
      setNotes("");
      await load();
    } catch (e2: any) {
      setErr(e2?.message || "Failed to log measured irrigation entry");
    } finally {
      setBusy(false);
    }
  };

  const deleteEntry = async (id: number) => {
    try {
      await apiFetch(`/api/experiments/irrigation/${id}`, { method: "DELETE" });
      await load();
    } catch {
      // ignore
    }
  };

  const exportCsv = async () => {
    const res = await fetch(`${getApiBase()}/api/experiments/irrigation/export?format=csv`, {
      credentials: "include",
    });
    const text = await res.text();
    const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "terranexus_physical_irrigation_experiments.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const summary = data?.summary_by_strategy || {};

  return (
    <section className="rounded-2xl border-2 border-emerald-600/40 bg-white p-5 shadow-sm dark:border-emerald-800 dark:bg-graphite-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Beaker className="h-5 w-5 text-emerald-700 dark:text-emerald-400" />
          <div>
            <h2 className="text-base font-extrabold text-forest-900 dark:text-sand-50">
              Measured Physical Irrigation Experiments (Strictly Separate from Simulation)
            </h2>
            <p className="text-xs text-graphite-600 dark:text-sand-400">
              Log actual water applied in mL (graduated cylinder/cup) across Fixed-Schedule, Soil-Threshold, and TerraNexus-Guided pots.
            </p>
          </div>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={fillFromUno}
            className="flex items-center gap-1 rounded-lg border border-forest-600 px-2.5 py-1.5 text-xs font-bold text-forest-800 hover:bg-forest-50 dark:border-emerald-700 dark:text-emerald-300"
          >
            <Usb className="h-3.5 w-3.5" /> Autofill from Uno
          </button>
          <button
            type="button"
            onClick={exportCsv}
            className="flex items-center gap-1 rounded-lg border border-sand-400 px-2.5 py-1.5 text-xs font-bold text-graphite-800 hover:bg-sand-100 dark:border-graphite-600 dark:text-sand-100"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
        </div>
      </div>

      {/* Measured totals per strategy */}
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        {[
          { key: "fixed_schedule", label: "Fixed-Schedule Control" },
          { key: "soil_threshold", label: "Soil-Threshold Baseline" },
          { key: "terranexus_guided", label: "TerraNexus VPD + Soil Guided" },
        ].map((st) => {
          const s = summary[st.key] || { entries: 0, total_water_ml: 0, avg_moisture_gain_pct: null };
          return (
            <div key={st.key} className="rounded-xl border border-sand-200 bg-sand-50 p-3 dark:border-graphite-700 dark:bg-graphite-800/60">
              <div className="text-xs font-extrabold text-forest-900 dark:text-sand-50">{st.label}</div>
              <div className="mt-1 font-mono text-lg font-extrabold text-emerald-700 dark:text-emerald-300">
                {s.total_water_ml} mL
              </div>
              <div className="text-[11px] text-graphite-600 dark:text-sand-400">
                Entries: <b>{s.entries}</b> • Avg Δ Moisture: <b>{s.avg_moisture_gain_pct != null ? `+${s.avg_moisture_gain_pct}%` : "—"}</b>
              </div>
            </div>
          );
        })}
      </div>

      {err && (
        <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-900 dark:bg-red-950/40 dark:text-red-200">
          {err}
        </div>
      )}

      {/* Log measured physical entry */}
      <form onSubmit={addEntry} className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-6">
        <input
          value={experimentName}
          onChange={(e) => setExperimentName(e.target.value)}
          placeholder="Trial name"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <select
          value={strategy}
          onChange={(e) => setStrategy(e.target.value)}
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 text-xs dark:border-graphite-700 dark:bg-graphite-800"
        >
          <option value="fixed_schedule">Fixed Schedule</option>
          <option value="soil_threshold">Soil Threshold</option>
          <option value="terranexus_guided">TerraNexus Guided</option>
        </select>
        <input
          value={potId}
          onChange={(e) => setPotId(e.target.value)}
          placeholder="Pot / Zone ID"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          type="number"
          step="0.1"
          min="0"
          value={waterMl}
          onChange={(e) => setWaterMl(e.target.value)}
          placeholder="Water (mL)"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 font-mono text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          type="number"
          value={adcBefore}
          onChange={(e) => setAdcBefore(e.target.value)}
          placeholder="ADC Before"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 font-mono text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          type="number"
          value={adcAfter}
          onChange={(e) => setAdcAfter(e.target.value)}
          placeholder="ADC After"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 font-mono text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          type="number"
          step="0.1"
          value={pctBefore}
          onChange={(e) => setPctBefore(e.target.value)}
          placeholder="Rel % Before"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 font-mono text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          type="number"
          step="0.1"
          value={pctAfter}
          onChange={(e) => setPctAfter(e.target.value)}
          placeholder="Rel % After"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 font-mono text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          type="number"
          step="0.1"
          value={tempC}
          onChange={(e) => setTempC(e.target.value)}
          placeholder="Temp (°C)"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 font-mono text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          type="number"
          step="0.1"
          value={rhPct}
          onChange={(e) => setRhPct(e.target.value)}
          placeholder="RH (%)"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 font-mono text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Notes (optional)"
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 text-xs dark:border-graphite-700 dark:bg-graphite-800"
        />
        <button
          type="submit"
          disabled={busy}
          className="flex items-center justify-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-800 disabled:opacity-50"
        >
          <PlusCircle className="h-3.5 w-3.5" /> Log Measured Run
        </button>
      </form>

      {/* Recorded table */}
      <div className="mt-4 overflow-x-auto">
        {!data?.entries?.length ? (
          <p className="rounded-xl bg-sand-50 p-3 text-xs text-graphite-600 dark:bg-graphite-800/40 dark:text-sand-400">
            No physical irrigation experiment entries logged yet. Record actual water applied (mL) using the form above — zero fabricated measurements are shown.
          </p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-sand-200 text-graphite-600 dark:border-graphite-800 dark:text-sand-400">
                <th className="py-2 pe-2">Time</th>
                <th className="py-2 pe-2">Strategy</th>
                <th className="py-2 pe-2">Pot/Zone</th>
                <th className="py-2 pe-2">Water (mL)</th>
                <th className="py-2 pe-2">ADC (Before → After)</th>
                <th className="py-2 pe-2">Temp / RH / VPD</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-sand-200 dark:divide-graphite-800">
              {data.entries.map((row: any) => (
                <tr key={row.id}>
                  <td className="py-1.5 pe-2 font-mono text-[11px]">{row.recorded_at?.slice(0, 16).replace("T", " ")}</td>
                  <td className="py-1.5 pe-2 font-bold">{row.strategy}</td>
                  <td className="py-1.5 pe-2">{row.pot_or_zone_id}</td>
                  <td className="py-1.5 pe-2 font-mono font-bold text-emerald-700 dark:text-emerald-300">{row.water_applied_ml} mL</td>
                  <td className="py-1.5 pe-2 font-mono">
                    {row.soil_adc_before ?? "—"} → {row.soil_adc_after ?? "—"}
                  </td>
                  <td className="py-1.5 pe-2 font-mono">
                    {row.air_temperature_c ?? "—"}°C / {row.air_humidity_percent ?? "—"}% / {row.air_vpd_kpa ?? "—"} kPa
                  </td>
                  <td className="py-1.5">
                    <button
                      type="button"
                      onClick={() => deleteEntry(row.id)}
                      className="text-red-600 hover:text-red-800"
                      title="Delete entry"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
