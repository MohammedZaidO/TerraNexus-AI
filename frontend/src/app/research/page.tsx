"use client";

import React, { useEffect, useState } from "react";
import { Activity, AlertTriangle, BarChart3, CheckCircle2, Cpu, Database, RefreshCw } from "lucide-react";
import { useApp } from "@/components/AppContext";
import { apiFetch } from "@/lib/api";

export default function ResearchValidationPage() {
  const { lang } = useApp();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch("/api/research/summary");
      setData(res);
    } catch (e: any) {
      setError(e?.message || "Failed to load research summary");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const pv = data?.ml_evaluation?.evaluations?.plantvillage_tomato_heldout;
  const pdoc = data?.ml_evaluation?.evaluations?.plantdoc_field_tomato;
  const irr = data?.irrigation_benchmark;
  const hw = data?.hardware_data_quality;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {lang === "ar" ? "البحث والتحقق العلمي" : "Research & Scientific Validation"}
          </h1>
          <p className="text-sm text-graphite-700 dark:text-sand-300">
            {lang === "ar"
              ? "مقاييس فعلية مقاسة على المعالج بدون أي أرقام مختلقة — شاملة تقييم PlantVillage و PlantDoc ومقارنة خوارزميات الري."
              : "Actual CPU-measured evaluation metrics, confusion matrix, independent field domain-shift analysis, and SciPy irrigation benchmarks — zero fabricated results."}
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-lg border border-sand-300 bg-white px-3 py-2 text-xs font-semibold hover:bg-sand-50 dark:border-graphite-700 dark:bg-graphite-900"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          {lang === "ar" ? "تحديث" : "Refresh"}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-200">
          {error}
        </div>
      )}

      {data && (
        <>
          {/* KPI Strip */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-sand-300 bg-white p-4 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
              <div className="flex items-center gap-2 text-xs font-semibold text-graphite-600 dark:text-sand-400">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                PlantVillage Held-Out (n={pv?.num_samples ?? 0})
              </div>
              <div className="mt-2 text-2xl font-extrabold text-forest-800 dark:text-emerald-400">
                {pv?.macro_f1 != null ? `${(pv.macro_f1 * 100).toFixed(1)}% Macro F1` : "Pending"}
              </div>
              <div className="mt-1 text-xs text-graphite-600 dark:text-sand-400">
                Acc: {pv?.accuracy != null ? `${(pv.accuracy * 100).toFixed(1)}%` : "—"} • Prec: {pv?.macro_precision != null ? `${(pv.macro_precision * 100).toFixed(1)}%` : "—"}
              </div>
            </div>

            <div className="rounded-xl border border-sand-300 bg-white p-4 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
              <div className="flex items-center gap-2 text-xs font-semibold text-graphite-600 dark:text-sand-400">
                <AlertTriangle className="h-4 w-4 text-amber-600" />
                PlantDoc Field Domain Shift (n={pdoc?.num_samples ?? 0})
              </div>
              <div className="mt-2 text-2xl font-extrabold text-amber-700 dark:text-amber-400">
                {pdoc?.accuracy != null ? `${(pdoc.accuracy * 100).toFixed(1)}% Acc` : "Pending"}
              </div>
              <div className="mt-1 text-xs text-graphite-600 dark:text-sand-400">
                Macro F1: {pdoc?.macro_f1 != null ? `${(pdoc.macro_f1 * 100).toFixed(1)}%` : "—"} (in-the-wild field photos)
              </div>
            </div>

            <div className="rounded-xl border border-sand-300 bg-white p-4 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
              <div className="flex items-center gap-2 text-xs font-semibold text-graphite-600 dark:text-sand-400">
                <Cpu className="h-4 w-4 text-sky-600" />
                CPU ONNX Inference Latency
              </div>
              <div className="mt-2 text-2xl font-extrabold text-sky-700 dark:text-sky-400">
                {pv?.latency_ms_p50 != null ? `${pv.latency_ms_p50} ms (p50)` : "—"}
              </div>
              <div className="mt-1 text-xs text-graphite-600 dark:text-sand-400">
                p95: {pv?.latency_ms_p95 ?? "—"} ms • {data.ml_evaluation?.onnx_size_mb} MB ONNX
              </div>
            </div>

            <div className="rounded-xl border border-sand-300 bg-white p-4 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
              <div className="flex items-center gap-2 text-xs font-semibold text-graphite-600 dark:text-sand-400">
                <Database className="h-4 w-4 text-purple-600" />
                Hardware & Inspection Quality
              </div>
              <div className="mt-2 text-2xl font-extrabold text-purple-700 dark:text-purple-400">
                {hw?.total_uno_readings_stored ?? 0} Uno Readings
              </div>
              <div className="mt-1 text-xs text-graphite-600 dark:text-sand-400">
                Dupes dropped: {hw?.duplicate_packets_dropped ?? 0} • Parse errs: {hw?.parse_errors ?? 0}
              </div>
            </div>
          </div>

          {/* Model Provenance & Dataset Details */}
          <div className="rounded-xl border border-sand-300 bg-white p-5 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
            <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
              Model Architecture, Provenance & Datasets
            </h2>
            <div className="mt-3 grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
              <div><span className="font-semibold">Version:</span> {data.ml_evaluation?.model_version}</div>
              <div><span className="font-semibold">Source & License:</span> {data.ml_evaluation?.source_repo} ({data.ml_evaluation?.license})</div>
              <div><span className="font-semibold">Architecture:</span> {data.ml_evaluation?.architecture}</div>
              <div><span className="font-semibold">Execution Target:</span> {data.ml_evaluation?.hardware_target}</div>
              <div><span className="font-semibold">Held-Out Dataset:</span> {pv?.dataset} (dHash duplicates removed: {pv?.duplicates_removed_dhash ?? 0})</div>
              <div><span className="font-semibold">Field Domain-Shift Dataset:</span> {pdoc?.dataset}</div>
            </div>
            {pdoc?.domain_shift_note && (
              <p className="mt-3 rounded-lg bg-amber-50 p-3 text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                <strong>Domain-Shift Disclosure:</strong> {pdoc.domain_shift_note}
              </p>
            )}
          </div>

          {/* 10x10 Confusion Matrix */}
          {pv?.confusion_matrix && (
            <div className="rounded-xl border border-sand-300 bg-white p-5 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
              <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
                Held-Out PlantVillage Tomato Confusion Matrix (10 Classes, n={pv.num_samples})
              </h2>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full border-collapse text-[11px]">
                  <thead>
                    <tr className="border-b border-sand-300 dark:border-graphite-700">
                      <th className="p-1.5 text-left font-bold">True \ Pred</th>
                      {pv.classes.map((c: string, i: number) => (
                        <th key={c} className="p-1 text-center font-semibold" title={c}>
                          C{i}
                        </th>
                      ))}
                      <th className="p-1.5 text-right font-bold">F1</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pv.confusion_matrix.map((row: number[], rIdx: number) => (
                      <tr key={rIdx} className="border-b border-sand-200 dark:border-graphite-800">
                        <td className="whitespace-nowrap p-1.5 font-medium">
                          C{rIdx}: {pv.classes[rIdx].replace(/_/g, " ")}
                        </td>
                        {row.map((val: number, cIdx: number) => (
                          <td
                            key={cIdx}
                            className={`p-1 text-center font-mono ${
                              rIdx === cIdx && val > 0
                                ? "bg-emerald-100 font-bold text-emerald-900 dark:bg-emerald-900/50 dark:text-emerald-200"
                                : val > 0
                                  ? "bg-red-100 font-bold text-red-900 dark:bg-red-900/50 dark:text-red-200"
                                  : "text-graphite-400"
                            }`}
                          >
                            {val}
                          </td>
                        ))}
                        <td className="p-1.5 text-right font-mono font-bold">
                          {pv.per_class?.[rIdx]?.f1 != null ? (pv.per_class[rIdx].f1 * 100).toFixed(0) + "%" : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* SciPy Irrigation Baseline Comparison */}
          {irr?.strategies && (
            <div className="rounded-xl border border-sand-300 bg-white p-5 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-5 w-5 text-forest-700" />
                <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
                  Irrigation Strategy Comparison (Labeled Simulation — {irr.solver}, Budget={irr.water_budget_liters} L)
                </h2>
              </div>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-sand-300 dark:border-graphite-700">
                      <th className="py-2 pr-3">Strategy</th>
                      <th className="py-2 pr-3">Respects Budget</th>
                      <th className="py-2 pr-3">Simulated Water Used (L)</th>
                      <th className="py-2 pr-3">Unmet Demand (L)</th>
                      <th className="py-2 pr-3">Stress-Weighted Unmet</th>
                      <th className="py-2">Over-Application (L)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.values(irr.strategies).map((s: any) => (
                      <tr key={s.strategy} className="border-b border-sand-200 dark:border-graphite-800">
                        <td className="py-2 pr-3 font-semibold">{s.strategy}</td>
                        <td className="py-2 pr-3">{s.respects_water_budget ? "Yes" : "No (Exceeds Cap)"}</td>
                        <td className="py-2 pr-3 font-mono">{s.simulated_water_used_l} L</td>
                        <td className="py-2 pr-3 font-mono">{s.simulated_unmet_demand_l} L</td>
                        <td className="py-2 pr-3 font-mono font-bold">{s.stress_weighted_unmet_score}</td>
                        <td className="py-2 font-mono">{s.simulated_over_application_l} L</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-graphite-600 dark:text-sand-400">
                {(irr.assumptions || []).map((a: string) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Audited Field CV 4-Candidate Benchmark on Fixed Untouched PlantDoc Test Split */}
          {data.ml_evaluation?.field_cv_benchmark && (
            <div className="rounded-xl border border-sand-300 bg-white p-5 dark:border-graphite-700 dark:bg-graphite-900">
              <h2 className="text-sm font-extrabold uppercase tracking-wider text-forest-900 dark:text-sand-100">
                Audited Field Tomato CV Benchmark (Fixed Untouched Deduplicated PlantDoc Test Split, n={data.ml_evaluation.field_cv_benchmark.dataset_audit?.split_counts?.test})
              </h2>
              <p className="mt-1 text-xs text-graphite-700 dark:text-sand-300">
                All 4 candidates evaluated on identical untouched samples after perceptual dHash duplicate audit ({data.ml_evaluation.field_cv_benchmark.dataset_audit?.exact_duplicate_pairs} exact + {data.ml_evaluation.field_cv_benchmark.dataset_audit?.near_duplicate_pairs_hamming_le_6} near-duplicate pairs removed from 744 raw rows). Hyperparameter C, temperature scaling, and winning model selection (Candidate C, val Macro F1=0.3992) were determined strictly on train/val only; rejection thresholds (conf &lt; 0.55 or entropy &gt; 0.72) fixed a priori. Selective accuracy applies ONLY to non-abstained predictions (coverage shown alongside overall accuracy).
              </p>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-sand-300 dark:border-graphite-700">
                      <th className="py-2 pr-3">Candidate Model</th>
                      <th className="py-2 pr-3">Overall Acc</th>
                      <th className="py-2 pr-3">Macro F1</th>
                      <th className="py-2 pr-3">ECE (↓)</th>
                      <th className="py-2 pr-3">Coverage (↑)</th>
                      <th className="py-2 pr-3">Abstention</th>
                      <th className="py-2 pr-3">Selective Acc (on Covered)</th>
                      <th className="py-2">CPU p50</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(data.ml_evaluation.field_cv_benchmark.candidates || {}).map(([k, c]: [string, any]) => {
                      const isDeployed = k.startsWith("candidate_c_");
                      const isUnselectedD = k.startsWith("candidate_d_");
                      return (
                      <tr key={k} className={`border-b border-sand-200 dark:border-graphite-800 ${isDeployed ? "bg-emerald-50/70 dark:bg-emerald-950/30" : ""}`}>
                        <td className="py-2 pr-3 font-semibold">
                          {k.replace(/_/g, " ")}
                          {isDeployed && <span className="ms-1.5 rounded bg-emerald-700 px-1.5 py-0.5 text-[10px] font-bold text-white">DEPLOYED (Val-Selected)</span>}
                          {isUnselectedD && <span className="ms-1.5 rounded bg-sand-200 px-1.5 py-0.5 text-[10px] font-semibold text-graphite-700 dark:bg-graphite-800 dark:text-sand-300">Unselected Comparison</span>}
                        </td>
                        <td className="py-2 pr-3 font-mono">{(c.accuracy * 100).toFixed(2)}%</td>
                        <td className="py-2 pr-3 font-mono font-bold">{c.macro_f1.toFixed(4)}</td>
                        <td className="py-2 pr-3 font-mono">{c.ece.toFixed(4)}</td>
                        <td className="py-2 pr-3 font-mono">{((c.prediction_coverage ?? (1 - c.abstention_rate)) * 100).toFixed(2)}%</td>
                        <td className="py-2 pr-3 font-mono">{(c.abstention_rate * 100).toFixed(2)}%</td>
                        <td className="py-2 pr-3 font-mono font-bold text-emerald-700 dark:text-emerald-300">
                          {c.selective_accuracy != null ? `${(c.selective_accuracy * 100).toFixed(2)}%` : "—"}
                        </td>
                        <td className="py-2 font-mono">{c.latency_ms_p50 ?? c.cpu_latency_p50_ms} ms</td>
                      </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Known Limitations & Pending Experiments */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-xl border border-amber-300 bg-amber-50/60 p-5 dark:border-amber-900 dark:bg-amber-950/30">
              <h3 className="text-sm font-bold text-amber-900 dark:text-amber-200">Known Limitations</h3>
              <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs text-amber-900 dark:text-amber-200">
                {(data.ml_evaluation?.known_limitations || []).map((l: string) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-xl border border-sky-300 bg-sky-50/60 p-5 dark:border-sky-900 dark:bg-sky-950/30">
              <h3 className="text-sm font-bold text-sky-900 dark:text-sky-200">Pending Field Experiments (Not Yet Run)</h3>
              <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs text-sky-900 dark:text-sky-200">
                {(data.pending_field_experiments || []).map((p: string) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
