"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Droplets, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/AppContext";
import { SciPyIrrigationPanel } from "@/components/SciPyIrrigationPanel";
import { IrrigationExperimentPanel } from "@/components/IrrigationExperimentPanel";
import { EvidenceWaterIntelligencePanel } from "@/components/EvidenceWaterIntelligencePanel";

export default function IrrigationPage() {
  const { lang, t, refreshGlobalStatus } = useApp();
  const [zones, setZones] = useState<any[]>([]);
  const [zoneId, setZoneId] = useState("zone-a");
  const [plan, setPlan] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [customVolume, setCustomVolume] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const load = useCallback(
    async (zId = zoneId) => {
      const [zs, p, hist] = await Promise.all([
        apiFetch("/api/zones"),
        apiFetch(`/api/irrigation/calculate/${zId}`),
        apiFetch("/api/irrigation/history?limit=20"),
      ]);
      setZones(zs);
      setPlan(p);
      setHistory(hist);
    },
    [zoneId]
  );

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const z = params.get("zone");
    if (z) setZoneId(z);
  }, []);

  useEffect(() => {
    load(zoneId).catch(() => {});
  }, [zoneId, load]);

  const approveAndRun = async () => {
    setBusy(true);
    setStatusMsg(null);
    try {
      const vol = customVolume ? Number(customVolume) : undefined;
      const apr = await apiFetch("/api/irrigation/approve", {
        method: "POST",
        body: JSON.stringify({
          zone_id: zoneId,
          approved_volume_liters: vol,
          approved_by: "Al Dhafra Farmer",
        }),
      });
      const exe = await apiFetch(`/api/irrigation/execute/${apr.approval_id}`, { method: "POST" });
      setStatusMsg(
        `[${exe.ack.status}] ${exe.ack.message} (Approval ${apr.approval_id})`
      );
      setCustomVolume("");
      await load(zoneId);
      await refreshGlobalStatus();
    } catch (e: any) {
      setStatusMsg(`Blocked: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <EvidenceWaterIntelligencePanel />
      <SciPyIrrigationPanel />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {t("navIrrigation")}
          </h1>
          <p className="text-xs text-graphite-700 dark:text-sand-300">
            {lang === "ar"
              ? "حساب شفاف لتوازن مياه منطقة الجذور مع بوابة أمان حتمية (حد أقصى للزمن والحجم، فحص حداثة البيانات، والتوقف الطارئ)."
              : "Transparent root-zone water balance with deterministic safety interlocks (max runtime, max volume, stale-data check, dry-run protection, E-stop)."}
          </p>
        </div>

        <select
          value={zoneId}
          onChange={(e) => setZoneId(e.target.value)}
          data-testid="irrigation-zone-select"
          className="rounded-xl border border-sand-300 bg-white px-3.5 py-2 text-sm font-semibold dark:border-graphite-700 dark:bg-graphite-800"
        >
          {zones.map((z) => (
            <option key={z.id} value={z.id}>
              {lang === "ar" ? z.name_ar : z.name_en} ({z.condition})
            </option>
          ))}
        </select>
      </div>

      {statusMsg && (
        <div
          data-testid="irrigation-ack-banner"
          className="flex items-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-xs font-bold text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}

      {plan && (
        <div className="grid gap-5 lg:grid-cols-12">
          <section className="card-industrial space-y-4 lg:col-span-7">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
                {lang === "ar" ? plan.zone_name_ar : plan.zone_name_en}
              </h2>
              <span className="rounded-full bg-forest-100 px-2.5 py-1 font-mono text-xs font-bold text-forest-900 dark:bg-forest-900 dark:text-emerald-200">
                Confidence {Math.round(plan.confidence * 100)}%
              </span>
            </div>

            <p className="text-sm text-graphite-900 dark:text-sand-100">
              {lang === "ar" ? plan.summary_ar : plan.summary_en}
            </p>

            <div className="grid grid-cols-3 gap-3 font-mono">
              <div className="rounded-xl bg-sand-50 p-3 dark:bg-graphite-800">
                <div className="text-[10px] uppercase text-graphite-700 dark:text-sand-400">
                  Recommended Volume
                </div>
                <div className="mt-1 text-xl font-extrabold text-forest-800 dark:text-emerald-300">
                  {plan.recommended_volume_liters} L
                </div>
              </div>
              <div className="rounded-xl bg-sand-50 p-3 dark:bg-graphite-800">
                <div className="text-[10px] uppercase text-graphite-700 dark:text-sand-400">
                  Est. Duration
                </div>
                <div className="mt-1 text-xl font-extrabold text-forest-800 dark:text-emerald-300">
                  {plan.estimated_duration_seconds} s
                </div>
              </div>
              <div className="rounded-xl bg-sand-50 p-3 dark:bg-graphite-800">
                <div className="text-[10px] uppercase text-graphite-700 dark:text-sand-400">
                  Moisture Deficit
                </div>
                <div className="mt-1 text-xl font-extrabold text-terracotta-600 dark:text-orange-300">
                  {plan.moisture_deficit_percent ?? 0}%
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-end gap-3 border-t border-sand-200 pt-4 dark:border-graphite-800">
              <label className="text-xs">
                <span className="font-semibold">
                  {lang === "ar" ? "تعديل الحجم (اختياري، لتر)" : "Override Volume (optional, L)"}
                </span>
                <input
                  type="number"
                  min={1}
                  max={150}
                  step={0.5}
                  placeholder={String(plan.recommended_volume_liters || 10)}
                  value={customVolume}
                  onChange={(e) => setCustomVolume(e.target.value)}
                  className="mt-1 block w-40 rounded-xl border border-sand-300 bg-sand-50 px-3 py-2 font-mono text-sm dark:border-graphite-700 dark:bg-graphite-800"
                />
              </label>

              <button
                onClick={approveAndRun}
                disabled={busy || (!plan.can_approve && !customVolume)}
                data-testid="irrigation-approve-execute-btn"
                className="inline-flex items-center gap-2 rounded-xl bg-forest-800 px-5 py-2.5 text-sm font-bold text-sand-50 shadow hover:bg-forest-700 disabled:opacity-50"
              >
                <Droplets className="h-4 w-4" />
                {busy ? "..." : t("approveIrrigation")}
              </button>
            </div>
          </section>

          <section className="card-industrial space-y-3 lg:col-span-5">
            <div className="flex items-center gap-2 text-sm font-bold text-forest-900 dark:text-sand-50">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              <span>{lang === "ar" ? "الافتراضات وفحوصات الأمان" : "Calculation Assumptions & Safety Interlocks"}</span>
            </div>
            <ul className="list-disc space-y-1.5 ps-5 text-xs text-graphite-700 dark:text-sand-300">
              {(plan.assumptions || []).map((a: string, i: number) => (
                <li key={i}>{a}</li>
              ))}
            </ul>
            {plan.missing_inputs?.length > 0 && (
              <div className="rounded-xl bg-amber-50 p-3 text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                <strong>Missing inputs:</strong> {plan.missing_inputs.join(", ")}
              </div>
            )}
          </section>
        </div>
      )}

      {/* Measured Physical Irrigation Experiments (strictly separate from simulation) */}
      <IrrigationExperimentPanel />

      {/* Approval & Execution History */}
      <section className="card-industrial">
        <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
          {lang === "ar" ? "سجل الاعتماد والتنفيذ (المتوقع مقابل المقاس)" : "Approval & Execution History (Expected vs Measured)"}
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-sand-200 text-graphite-700 dark:border-graphite-800 dark:text-sand-400">
                <th className="py-2 pe-3">Approval ID</th>
                <th className="py-2 pe-3">Zone</th>
                <th className="py-2 pe-3">Status</th>
                <th className="py-2 pe-3">Approved (L)</th>
                <th className="py-2 pe-3">Measured (L)</th>
                <th className="py-2 pe-3">Duration</th>
                <th className="py-2">Approved By</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-sand-200 dark:divide-graphite-800">
              {history.map((h) => (
                <tr key={h.approval_id}>
                  <td className="py-2 pe-3 font-mono font-bold">{h.approval_id}</td>
                  <td className="py-2 pe-3">{h.zone_id}</td>
                  <td className="py-2 pe-3 font-mono font-bold">{h.status}</td>
                  <td className="py-2 pe-3 font-mono">{h.approved_volume_l} L</td>
                  <td className="py-2 pe-3 font-mono font-bold text-forest-800 dark:text-emerald-300">
                    {h.measured_volume_l !== null ? `${h.measured_volume_l} L` : "—"}
                  </td>
                  <td className="py-2 pe-3 font-mono">{h.estimated_duration_s} s</td>
                  <td className="py-2">{h.approved_by}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
