"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Camera, Leaf, Upload } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/AppContext";

export default function PlantHealthPage() {
  const { lang, t } = useApp();
  const [zones, setZones] = useState<any[]>([]);
  const [zoneId, setZoneId] = useState("zone-a");
  const [inspections, setInspections] = useState<any[]>([]);
  const [latest, setLatest] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [zs, ins] = await Promise.all([
      apiFetch("/api/zones"),
      apiFetch("/api/plant-health/inspections?limit=12"),
    ]);
    setZones(zs);
    setInspections(ins);
    if (ins.length > 0 && !latest) setLatest(ins[0]);
  }, [latest]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const captureFromRover = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await apiFetch(`/api/plant-health/capture?zone_id=${zoneId}`, { method: "POST" });
      setLatest(res);
      await load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const uploadImage = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("zone_id", zoneId);
      const res = await apiFetch("/api/plant-health/analyze", { method: "POST", body: form });
      setLatest(res);
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {t("navPlant")}
          </h1>
          <p className="text-xs text-graphite-700 dark:text-sand-300">
            {lang === "ar"
              ? "تحليل OpenCV لمؤشرات الإجهاد المرئي فقط — ليس تشخيصاً مرضياً نهائياً دون مراجعة مهندس زراعي."
              : "OpenCV visible stress screening (chlorosis & necrotic spotting) — not a definitive clinical disease diagnosis."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={zoneId}
            onChange={(e) => setZoneId(e.target.value)}
            className="rounded-xl border border-sand-300 bg-white px-3 py-2 text-sm font-semibold dark:border-graphite-700 dark:bg-graphite-800"
          >
            {zones.map((z) => (
              <option key={z.id} value={z.id}>
                {lang === "ar" ? z.name_ar : z.name_en}
              </option>
            ))}
          </select>
          <button
            onClick={captureFromRover}
            disabled={busy}
            data-testid="plant-capture-btn"
            className="inline-flex items-center gap-2 rounded-xl bg-forest-800 px-4 py-2 text-sm font-bold text-sand-50 hover:bg-forest-700 disabled:opacity-50"
          >
            <Camera className="h-4 w-4" />
            {busy ? "..." : t("captureAnalyze")}
          </button>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-sand-300 bg-white px-4 py-2 text-sm font-bold text-forest-900 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100">
            <Upload className="h-4 w-4" />
            <span>{t("uploadLeaf")}</span>
            <input type="file" accept="image/*" onChange={uploadImage} className="hidden" />
          </label>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-300 bg-red-50 p-3 text-xs font-semibold text-red-900 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200">
          {error}
        </div>
      )}

      {latest && (
        <section className="card-industrial grid gap-5 md:grid-cols-2">
          <div>
            <div className="mb-2 text-xs font-bold uppercase text-graphite-700 dark:text-sand-400">
              {lang === "ar" ? "صورة الدليل البصري" : "Annotated Computer Vision Evidence"}
            </div>
            {latest.annotated_image_b64 ? (
              <img
                src={`data:image/jpeg;base64,${latest.annotated_image_b64}`}
                alt="Annotated plant leaf"
                className="w-full rounded-xl border border-sand-300 dark:border-graphite-700"
              />
            ) : (
              <div className="flex h-52 items-center justify-center rounded-xl bg-sand-100 text-xs">
                No image preview
              </div>
            )}
          </div>
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-forest-100 px-3 py-1 font-mono text-xs font-bold text-forest-900 dark:bg-forest-900 dark:text-emerald-200">
                <Leaf className="h-3.5 w-3.5" />
                {latest.status_classification}
              </span>
              <span className="font-mono text-xs font-bold">
                Confidence: {Math.round(latest.confidence * 100)}% • Stress: {latest.stress_score}/100
              </span>
            </div>
            <p className="text-sm leading-relaxed text-graphite-900 dark:text-sand-100">
              {lang === "ar" ? latest.summary_ar : latest.summary_en}
            </p>
            <ul className="list-disc space-y-1 ps-5 text-xs text-graphite-700 dark:text-sand-300">
              {(latest.indicators || []).map((ind: string, i: number) => (
                <li key={i}>{ind}</li>
              ))}
            </ul>
            <div className="rounded-xl bg-sand-50 p-3 font-mono text-[11px] dark:bg-graphite-800">
              Leaf coverage: {latest.evidence?.leaf_coverage_pct}% • Chlorosis: {latest.evidence?.chlorosis_pct}% • Necrosis: {latest.evidence?.necrosis_pct}%
            </div>
          </div>
        </section>
      )}

      <section className="card-industrial">
        <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
          {lang === "ar" ? "سجل فحوصات النبات" : "Inspection History (Linked to Digital Twin)"}
        </h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {inspections.map((ins) => (
            <button
              key={ins.inspection_id}
              onClick={() => setLatest(ins)}
              className="rounded-xl border border-sand-300 bg-sand-50 p-3 text-left text-xs hover:border-forest-700 dark:border-graphite-700 dark:bg-graphite-800"
            >
              <div className="flex justify-between font-mono font-bold">
                <span>{ins.inspection_id}</span>
                <span>{ins.zone_id}</span>
              </div>
              <div className="mt-1 font-semibold text-forest-800 dark:text-emerald-300">
                {ins.status_classification}
              </div>
              <div className="mt-1 text-[11px] text-graphite-700 dark:text-sand-400">
                Stress {ins.stress_score}/100 • Conf {Math.round(ins.confidence * 100)}%
              </div>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
