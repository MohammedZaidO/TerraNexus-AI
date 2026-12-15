"use client";

import React, { useCallback, useEffect, useState } from "react";
import { FlaskConical, SlidersHorizontal } from "lucide-react";
import { apiFetch, fmtVal } from "@/lib/api";
import { useApp } from "@/components/AppContext";

export default function SoilLabPage() {
  const { lang, t, uiMode, unoStatus } = useApp();
  const [zones, setZones] = useState<any[]>([]);
  const [selectedZone, setSelectedZone] = useState("zone-a");
  const [samples, setSamples] = useState<any[]>([]);
  const [cal, setCal] = useState<any>(null);
  const [calForm, setCalForm] = useState({ dry_raw: 3200, wet_raw: 1200, offset: 0, scale: 1 });
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [zs, smps, c] = await Promise.all([
      apiFetch("/api/zones"),
      apiFetch("/api/soil/samples?limit=25"),
      apiFetch("/api/soil/calibration"),
    ]);
    setZones(zs);
    setSamples(smps);
    setCal(c);
    setCalForm({ dry_raw: c.dry_raw, wet_raw: c.wet_raw, offset: c.offset, scale: c.scale });
  }, []);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const collectSample = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await apiFetch("/api/soil/sample", {
        method: "POST",
        body: JSON.stringify({ zone_id: selectedZone }),
      });
      setFeedback(
        lang === "ar"
          ? `تم تسجيل العينة ${res.sample.sample_id} — ${res.analysis.recommendation_ar}`
          : `Sample ${res.sample.sample_id} recorded — ${res.analysis.recommendation_en}`
      );
      await load();
    } catch (e: any) {
      setFeedback(e.message);
    } finally {
      setBusy(false);
    }
  };

  const saveCalibration = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/api/soil/calibration", {
        method: "PUT",
        body: JSON.stringify({ ...calForm, calibrated_by: "Expert Operator" }),
      });
      setFeedback(lang === "ar" ? "تم حفظ معايرة الحساس." : "Sensor calibration updated.");
      await load();
    } catch (err: any) {
      setFeedback(err.message);
    }
  };

  const chartSamples = [...samples].slice(0, 12).reverse();
  const unoLatest = unoStatus?.latest_reading;

  return (
    <div className="space-y-5">
      {/* Live TerraNode UNO Physical Soil Strip */}
      {unoStatus?.connected && unoLatest && (
        <section className="rounded-2xl border-2 border-emerald-500/60 bg-emerald-50/70 p-4 shadow-sm dark:border-emerald-800 dark:bg-emerald-950/30">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs font-extrabold text-emerald-900 dark:text-emerald-200">
              LIVE PHYSICAL SOIL SENSOR — TerraNode UNO ({unoStatus.port}) • Zone {unoStatus.zone_id} / Plant {unoStatus.plant_id}
            </div>
            <span className="rounded-full bg-emerald-700 px-2.5 py-0.5 text-[11px] font-bold text-white">
              REAL USB DATA • {unoStatus.freshness_seconds ?? 0}s fresh
            </span>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3 font-mono sm:grid-cols-5">
            <div className="rounded-xl bg-white/90 p-2.5 dark:bg-graphite-900/80">
              <div className="text-[10px] uppercase text-graphite-500">Soil Raw ADC</div>
              <div className="text-base font-extrabold">{unoLatest.soil_moisture_raw ?? "null"}</div>
            </div>
            <div className="rounded-xl bg-white/90 p-2.5 dark:bg-graphite-900/80">
              <div className="text-[10px] uppercase text-graphite-500">Relative Moisture</div>
              <div className="text-base font-extrabold">
                {unoLatest.soil_moisture_percent != null ? `${unoLatest.soil_moisture_percent}%` : "Uncalibrated"}
              </div>
            </div>
            <div className="rounded-xl bg-white/90 p-2.5 dark:bg-graphite-900/80">
              <div className="text-[10px] uppercase text-graphite-500">Air Temp / RH</div>
              <div className="text-base font-extrabold">
                {unoLatest.air_temperature_c != null ? `${unoLatest.air_temperature_c}°C` : "null"} /{" "}
                {unoLatest.air_humidity_percent != null ? `${unoLatest.air_humidity_percent}%` : "null"}
              </div>
            </div>
            <div className="rounded-xl bg-white/90 p-2.5 dark:bg-graphite-900/80">
              <div className="text-[10px] uppercase text-graphite-500">Air VPD</div>
              <div className="text-base font-extrabold">
                {unoLatest.air_vpd_kpa != null ? `${unoLatest.air_vpd_kpa} kPa` : "null"}
              </div>
            </div>
            <div className="rounded-xl bg-white/90 p-2.5 dark:bg-graphite-900/80">
              <div className="text-[10px] uppercase text-graphite-500">EC / pH / NPK</div>
              <div className="text-xs font-bold text-graphite-500">null (Not Measured)</div>
            </div>
          </div>
        </section>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {t("navSoil")}
          </h1>
          <p className="text-xs text-graphite-700 dark:text-sand-300">
            {lang === "ar"
              ? "تمييز واضح بين القيم الخام، القيم المعايرة، والقياسات غير المتاحة (null) — دون استنتاج كيميائي غير مقاس."
              : "Explicit separation of raw ADC, calibrated measurements, and unavailable (null) channels — unmeasured pH/NPK are never fabricated."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedZone}
            onChange={(e) => setSelectedZone(e.target.value)}
            data-testid="soil-zone-select"
            className="rounded-xl border border-sand-300 bg-white px-3 py-2 text-sm font-semibold dark:border-graphite-700 dark:bg-graphite-800"
          >
            {zones.map((z) => (
              <option key={z.id} value={z.id}>
                {lang === "ar" ? z.name_ar : z.name_en}
              </option>
            ))}
          </select>
          <button
            onClick={collectSample}
            disabled={busy}
            data-testid="soil-collect-btn"
            className="inline-flex items-center gap-2 rounded-xl bg-forest-800 px-4 py-2 text-sm font-bold text-sand-50 hover:bg-forest-700 disabled:opacity-50"
          >
            <FlaskConical className="h-4 w-4" />
            {busy ? "..." : t("collectSample")}
          </button>
        </div>
      </div>

      {feedback && (
        <div
          data-testid="soil-feedback"
          className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200"
        >
          {feedback}
        </div>
      )}

      {/* Historical Moisture Trend (SVG) */}
      {chartSamples.length > 0 && (
        <section className="card-industrial">
          <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
            {lang === "ar" ? "مقارنة تاريخية لرطوبة التربة المعايرة (%)" : "Historical Calibrated Soil Moisture (%)"}
          </h2>
          <div className="mt-3 flex h-36 items-end gap-2 overflow-x-auto pt-4">
            {chartSamples.map((s) => {
              const pct = s.moisture_calibrated ?? 0;
              return (
                <div key={s.sample_id} className="flex min-w-[56px] flex-1 flex-col items-center gap-1">
                  <span className="font-mono text-[10px] font-bold">
                    {fmtVal(s.moisture_calibrated, "%")}
                  </span>
                  <div className="flex h-24 w-full items-end rounded-t-lg bg-sand-200/70 p-0.5 dark:bg-graphite-800">
                    <div
                      className="w-full rounded-t-md bg-forest-700 transition-all dark:bg-emerald-500"
                      style={{ height: `${Math.max(6, Math.min(100, pct))}%` }}
                    />
                  </div>
                  <span className="font-mono text-[9px] text-graphite-700 dark:text-sand-400">
                    {s.zone_id}
                  </span>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Calibration Panel (Expert Mode) */}
      {uiMode === "expert" && cal && (
        <section className="card-industrial">
          <div className="flex items-center gap-2 text-sm font-bold text-forest-900 dark:text-sand-50">
            <SlidersHorizontal className="h-4 w-4" />
            <span>{lang === "ar" ? "معايرة حساس رطوبة التربة" : "Soil Moisture Probe Two-Point Calibration"}</span>
          </div>
          <form onSubmit={saveCalibration} className="mt-3 grid gap-3 sm:grid-cols-5">
            <label className="text-xs">
              <span className="font-semibold">Dry Raw ADC</span>
              <input
                type="number"
                value={calForm.dry_raw}
                onChange={(e) => setCalForm({ ...calForm, dry_raw: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 font-mono dark:border-graphite-700 dark:bg-graphite-800"
              />
            </label>
            <label className="text-xs">
              <span className="font-semibold">Wet Raw ADC</span>
              <input
                type="number"
                value={calForm.wet_raw}
                onChange={(e) => setCalForm({ ...calForm, wet_raw: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 font-mono dark:border-graphite-700 dark:bg-graphite-800"
              />
            </label>
            <label className="text-xs">
              <span className="font-semibold">Offset</span>
              <input
                type="number"
                step="0.1"
                value={calForm.offset}
                onChange={(e) => setCalForm({ ...calForm, offset: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 font-mono dark:border-graphite-700 dark:bg-graphite-800"
              />
            </label>
            <label className="text-xs">
              <span className="font-semibold">Scale</span>
              <input
                type="number"
                step="0.05"
                value={calForm.scale}
                onChange={(e) => setCalForm({ ...calForm, scale: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 font-mono dark:border-graphite-700 dark:bg-graphite-800"
              />
            </label>
            <div className="flex items-end">
              <button
                type="submit"
                className="w-full rounded-xl bg-forest-800 py-2 text-xs font-bold text-sand-50 hover:bg-forest-700"
              >
                {lang === "ar" ? "حفظ المعايرة" : "Save Calibration"}
              </button>
            </div>
          </form>
        </section>
      )}

      {/* Samples Table */}
      <section className="card-industrial">
        <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
          {lang === "ar" ? "سجل عينات التربة" : "Soil Sample Records"}
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-sand-200 text-graphite-700 dark:border-graphite-800 dark:text-sand-400">
                <th className="py-2 pe-3">Sample ID</th>
                <th className="py-2 pe-3">Zone</th>
                <th className="py-2 pe-3">Raw ADC</th>
                <th className="py-2 pe-3">Calibrated %</th>
                <th className="py-2 pe-3">Soil Temp</th>
                <th className="py-2 pe-3">EC (Risk)</th>
                <th className="py-2 pe-3">pH (Opt)</th>
                <th className="py-2 pe-3">NPK (Opt)</th>
                <th className="py-2">Recommendation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-sand-200 dark:divide-graphite-800">
              {samples.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-4 text-center text-graphite-700 dark:text-sand-400">
                    {lang === "ar" ? "اضغط 'أخذ عينة تربة' لجمع أول عينة." : "Click 'Collect Soil Sample' to record your first sample."}
                  </td>
                </tr>
              ) : (
                samples.map((s) => (
                  <tr key={s.sample_id}>
                    <td className="py-2.5 pe-3 font-mono font-bold">{s.sample_id}</td>
                    <td className="py-2.5 pe-3">{s.zone_id}</td>
                    <td className="py-2.5 pe-3 font-mono">{fmtVal(s.moisture_raw)}</td>
                    <td className="py-2.5 pe-3 font-mono font-bold text-forest-800 dark:text-emerald-300">
                      {fmtVal(s.moisture_calibrated, "%")}
                    </td>
                    <td className="py-2.5 pe-3 font-mono">{fmtVal(s.soil_temperature_c, "°C")}</td>
                    <td className="py-2.5 pe-3 font-mono">{fmtVal(s.ec_ms_cm, " mS/cm")}</td>
                    <td className="py-2.5 pe-3 font-mono text-graphite-700 dark:text-sand-400">
                      {fmtVal(s.ph, "", "null")}
                    </td>
                    <td className="py-2.5 pe-3 font-mono text-graphite-700 dark:text-sand-400">
                      {s.npk_n_mg_kg === null ? "null" : `${s.npk_n_mg_kg}/${s.npk_p_mg_kg}/${s.npk_k_mg_kg}`}
                    </td>
                    <td className="py-2.5 max-w-xs">
                      {lang === "ar" ? s.recommendation_ar : s.recommendation_en}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
