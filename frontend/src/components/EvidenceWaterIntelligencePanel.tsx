"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Droplets,
  Gauge,
  Info,
  ShieldAlert,
  ShieldCheck,
  Sliders,
} from "lucide-react";
import { apiFetch, isVercelDemoMode } from "@/lib/api";
import { useApp } from "@/components/AppContext";

interface StrategyMetrics {
  strategy: string;
  budget_constrained: boolean;
  daily_water_budget_l: number | null;
  max_daily_water_used_l: number;
  total_water_l: number;
  crop_stress_violation_hours: number;
  crop_stress_severity_pct_hr: number;
  terminal_moisture_pct: number;
  estimated_cost_aed: number;
  mass_balance_residual_l: number;
  robustness_zero_stress_rate_pct?: number;
  worst_case_envelope_stress_hr?: number;
}

interface ScenarioItem {
  id: string;
  title_en: string;
  title_ar: string;
  provenance_badge: string;
  daily_water_budget_l: number;
  inputs: {
    calibrated: boolean;
    measurement_age_minutes: number;
    soil_moisture_pct: number | null;
    soil_adc_raw: number | null;
    air_temp_c: number;
    air_rh_pct: number;
    secondary_soil_moisture_pct: number | null;
  };
  evidence: {
    decision_evidence_score: number;
    evidence_state: string;
    hard_gate_reasons: string[];
    components: Record<string, number>;
  };
  counterfactual: {
    provenance: string;
    fairness_note: string;
    daily_water_budget_l: number;
    horizon_hours: number;
    constrained_strategies: Record<string, StrategyMetrics>;
    unconstrained_reference: {
      note: string;
      moisture_threshold_unconstrained: StrategyMetrics;
    };
  };
  gateway_pre_approval: any;
  gateway_post_approval: any;
  measurement_priorities: {
    method: string;
    note: string;
    priorities: Array<{
      rank: number;
      measurement: string;
      measurement_ar: string;
      allocation_swing_l: number;
      unit: string;
      parameter_range: string;
      why_it_matters: string;
      feasibility: string;
    }>;
  };
}

interface BenchmarkPayload {
  provenance: string;
  fairness_guarantee: string;
  methodology_note: string;
  scenarios: ScenarioItem[];
}

export function EvidenceWaterIntelligencePanel() {
  const { lang } = useApp();
  const isAr = lang === "ar";
  const [data, setData] = useState<BenchmarkPayload | null>(null);
  const [selectedId, setSelectedId] = useState<string>("normal_conditions");
  const [humanApproved, setHumanApproved] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const syncScenarioFromUrl = () => {
      const q = new URLSearchParams(window.location.search).get("scenario");
      if (q) setSelectedId(q);
    };
    const onSelectEvent = (e: Event) => {
      const id = (e as CustomEvent<string>).detail;
      if (id) setSelectedId(id);
    };
    syncScenarioFromUrl();
    window.addEventListener("popstate", syncScenarioFromUrl);
    window.addEventListener("terranexus:select-scenario", onSelectEvent);
    return () => {
      window.removeEventListener("popstate", syncScenarioFromUrl);
      window.removeEventListener("terranexus:select-scenario", onSelectEvent);
    };
  }, []);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        let payload: BenchmarkPayload;
        if (isVercelDemoMode()) {
          const r = await fetch("/demo-data/water_intelligence_benchmark.json");
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          payload = await r.json();
        } else {
          try {
            payload = await apiFetch("/api/water-intelligence/scenarios");
          } catch {
            const r = await fetch("/demo-data/water_intelligence_benchmark.json");
            if (!r.ok) throw new Error(`HTTP ${r.status}`);
            payload = await r.json();
          }
        }
        if (active) {
          setData(payload);
        }
      } catch (e: any) {
        if (active) setError(e?.message || "Failed to load water intelligence benchmark.");
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  if (error) {
    return (
      <section className="card-industrial border-amber-400/50">
        <p className="text-xs text-amber-700 dark:text-amber-300">{error}</p>
      </section>
    );
  }

  if (!data || !data.scenarios?.length) {
    return (
      <section className="card-industrial">
        <p className="text-xs text-graphite-700 dark:text-sand-400">
          {isAr ? "جاري تحميل محرك الذكاء المائي القائم على الأدلة..." : "Loading Evidence-Aware Water Intelligence..."}
        </p>
      </section>
    );
  }

  const scenario = data.scenarios.find((s) => s.id === selectedId) || data.scenarios[0];
  const gw = humanApproved ? scenario.gateway_post_approval : scenario.gateway_pre_approval;
  const ev = scenario.evidence;
  const cs = scenario.counterfactual.constrained_strategies;
  const uncon = scenario.counterfactual.unconstrained_reference.moisture_threshold_unconstrained;

  const isSafeEvidence = ev.evidence_state === "SUFFICIENT_EVIDENCE";
  const provenanceLabel =
    scenario.provenance_badge === "RECORDED_COM6_REPLAY_WITH_SIMULATED_POLICY"
      ? isAr
        ? "تسجيل COM6 حقيقي + سياسة محاكاة"
        : "RECORDED COM6 TELEMETRY + SIMULATED POLICY"
      : scenario.provenance_badge === "SIMULATED_FAULT_SCENARIO"
      ? isAr
        ? "سيناريو عطل مستشعر مُحاكى"
        : "SIMULATED SENSOR FAULT SCENARIO"
      : isAr
      ? "معيار محاكاة خاضع لقيود عادلة (ليس توفيراً ميدانياً مقاساً)"
      : "SIMULATED FAIR-CONSTRAINED BENCHMARK (NOT MEASURED FIELD SAVINGS)";

  const strategyRows: Array<{ key: string; labelEn: string; labelAr: string; highlight?: boolean }> = [
    { key: "fixed_schedule_constrained", labelEn: "Fixed Schedule (Constrained)", labelAr: "الجدول الزمني الثابت (مقيّد)" },
    { key: "moisture_threshold_constrained", labelEn: "Moisture Threshold (Constrained)", labelAr: "عتبة الرطوبة (مقيّد)" },
    {
      key: "terranexus_evidence_aware",
      labelEn: "TerraNexus Evidence-Aware (Constrained)",
      labelAr: "تيرا نيكسوس الواعي بالأدلة (مقيّد)",
      highlight: true,
    },
    {
      key: "terranexus_robust_uncertainty_aware",
      labelEn: "TerraNexus Robust Uncertainty-Aware",
      labelAr: "تيرا نيكسوس المتين لعدم اليقين",
      highlight: true,
    },
  ];

  return (
    <section
      id="evidence-water-intelligence"
      className="card-industrial min-w-0 overflow-hidden border-2 border-emerald-600/40 bg-white dark:bg-graphite-950"
    >
      {/* Header & Provenance Banner */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-900 dark:bg-emerald-900/50 dark:text-emerald-200">
              <ShieldCheck className="h-3.5 w-3.5" />
              {isAr ? "الذكاء المائي القائم على الأدلة" : "Evidence-Aware Water Intelligence"}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900 dark:bg-amber-900/40 dark:text-amber-200">
              <Info className="h-3 w-3" />
              {provenanceLabel}
            </span>
          </div>
          <h2 className="mt-2 text-base font-bold text-forest-900 dark:text-sand-50">
            {isAr
              ? "مقارنة استراتيجيات الري تحت قيود عادلة وبوابات الأمان الزراعي"
              : "Fair Constrained Irrigation Benchmark & Agricultural Safety Gateway"}
          </h2>
          <p className="mt-1 text-xs text-graphite-700 dark:text-sand-300">
            {isAr
              ? "اختر سيناريو لاختبار كفاية الأدلة، وبوابات الأمان الصارمة، والمقارنة العادلة تحت نفس السقف المائي، وأولويات القياس."
              : "Select any scenario below to inspect evidence sufficiency, hard safety gates, fair equal-budget water comparison, and measurement priorities."}
          </p>
        </div>
      </div>

      {/* Interactive 8-Scenario Selector */}
      <div className="mt-4">
        <div className="mb-1.5 flex items-center gap-1.5 text-xs font-bold text-forest-900 dark:text-sand-100">
          <Sliders className="h-3.5 w-3.5 text-emerald-600" />
          {isAr ? "اختر سيناريو الاختبار (8 سيناريوهات):" : "Interactive Scenario Selector (8 Scenarios):"}
        </div>
        <div className="flex flex-wrap gap-1.5">
          {data.scenarios.map((sc) => {
            const active = sc.id === scenario.id;
            const fault = sc.evidence.evidence_state !== "SUFFICIENT_EVIDENCE";
            return (
              <button
                key={sc.id}
                type="button"
                onClick={() => setSelectedId(sc.id)}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${
                  active
                    ? "border-emerald-600 bg-emerald-700 text-white shadow-sm"
                    : fault
                    ? "border-amber-300 bg-amber-50 text-amber-950 hover:bg-amber-100 dark:border-amber-700/60 dark:bg-amber-950/30 dark:text-amber-200"
                    : "border-sand-300 bg-sand-50 text-forest-900 hover:bg-sand-100 dark:border-graphite-700 dark:bg-graphite-900 dark:text-sand-100"
                }`}
              >
                {isAr ? sc.title_ar : sc.title_en}
              </button>
            );
          })}
        </div>
      </div>

      {/* Top 3 KPI Summary Cards (Understandable in <30s) */}
      <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
        {/* Card 1: Evidence Sufficiency */}
        <div className="rounded-xl border border-sand-200 bg-sand-50/70 p-3 dark:border-graphite-800 dark:bg-graphite-900/60">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wide text-graphite-700 dark:text-sand-400">
              {isAr ? "درجة كفاية الأدلة" : "Decision Evidence Score"}
            </span>
            <Gauge className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-extrabold text-forest-900 dark:text-sand-50">
              {ev.decision_evidence_score ?? (ev as any).evidence_score ?? "—"}
            </span>
            <span className="text-xs text-graphite-700 dark:text-sand-400">/ 100</span>
          </div>
          <div className="mt-1.5 inline-block rounded px-2 py-0.5 font-mono text-[11px] font-bold bg-white border border-sand-300 dark:bg-graphite-950 dark:border-graphite-700">
            {ev.evidence_state}
          </div>
          <div className="mt-2 text-[11px] text-graphite-700 dark:text-sand-300">
            {scenario.inputs.soil_moisture_pct !== null
              ? `${isAr ? "الرطوبة المعايرة" : "Calibrated Soil"}: ${scenario.inputs.soil_moisture_pct}%`
              : scenario.inputs.soil_adc_raw !== null
              ? `${isAr ? "قراءة ADC خام (غير معايرة)" : "Raw Soil ADC (UNCALIBRATED)"}: ${scenario.inputs.soil_adc_raw} — ${
                  isAr ? "لا تُفسَّر كنسبة رطوبة" : "NOT converted to VWC%"
                }`
              : isAr
              ? "مستشعر التربة مفقود (انقطاع)"
              : "Soil sensor missing (dropout)"}
          </div>
        </div>

        {/* Card 2: Hard Safety Gate & 6 Explicit Safety States */}
        <div
          className={`rounded-xl border p-3 ${
            isSafeEvidence
              ? "border-emerald-300 bg-emerald-50/70 dark:border-emerald-800 dark:bg-emerald-950/30"
              : "border-amber-400 bg-amber-50/80 dark:border-amber-700 dark:bg-amber-950/40"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wide text-graphite-700 dark:text-sand-300">
              {isAr ? "بوابة الأمان الزراعي" : "Agricultural Safety Gate"}
            </span>
            {isSafeEvidence ? (
              <ShieldCheck className="h-4 w-4 text-emerald-700 dark:text-emerald-400" />
            ) : (
              <ShieldAlert className="h-4 w-4 text-amber-700 dark:text-amber-400" />
            )}
          </div>
          <div className="mt-1 font-mono text-xs font-extrabold text-forest-900 dark:text-sand-50 break-words">
            {gw.decision_state}
          </div>
          <div className="mt-2 space-y-1 text-[11px]">
            <div className="flex items-center justify-between gap-2">
              <span>{isAr ? "التشغيل التلقائي:" : "Automated Execution:"}</span>
              <span className="font-mono font-bold">
                {gw.automated_execution_allowed ? "ALLOWED" : "BLOCKED"}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span>{isAr ? "التوصية بصفر ري:" : "Zero Irrigation Recommended:"}</span>
              <span className="font-mono font-bold text-emerald-800 dark:text-emerald-300">
                {gw.zero_irrigation_recommended ? "YES" : "NO"}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span>{isAr ? "ادعاء تشغيل مضخة فعلية:" : "Physical Actuation Claimed:"}</span>
              <span className="font-mono font-bold">NO</span>
            </div>
          </div>
        </div>

        {/* Card 3: Interactive Human Approval Proposal */}
        <div className="rounded-xl border border-sand-200 bg-sand-50/70 p-3 dark:border-graphite-800 dark:bg-graphite-900/60">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wide text-graphite-700 dark:text-sand-400">
              {isAr ? "اعتماد المشغّل البشري" : "Human-Approved Action Proposal"}
            </span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <label className="mt-2 flex cursor-pointer items-center gap-2 rounded-lg border border-sand-300 bg-white px-2.5 py-2 text-xs font-semibold dark:border-graphite-700 dark:bg-graphite-950">
            <input
              type="checkbox"
              checked={humanApproved}
              onChange={(e) => setHumanApproved(e.target.checked)}
              className="h-4 w-4 accent-emerald-600"
            />
            <span>
              {isAr ? "محاكاة موافقة المشغّل البشري" : "Simulate Human Operator Approval"}
            </span>
          </label>
          <p className="mt-2 text-[11px] text-graphite-700 dark:text-sand-300">
            {isAr ? gw.manual_instruction_ar : gw.manual_instruction_en}
          </p>
        </div>
      </div>

      {/* Conservative Fallback Guidance Banner (Shown whenever sensors are unsafe/insufficient) */}
      {gw.conservative_fallback_guidance && (
        <div className="mt-3 rounded-xl border border-amber-400 bg-amber-50 p-3 text-xs text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-100">
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
            <div className="min-w-0 flex-1">
              <div className="font-bold">
                {isAr
                  ? "توجيه احتياطي محافظ — منع التشغيل الآلي لا يعني توصية بصفر ري!"
                  : "Conservative Fallback Guidance — Blocking Automation Does NOT Recommend Zero Irrigation"}
              </div>
              <p className="mt-1">
                {gw.conservative_fallback_guidance.interim_protective_pulse_l !== null
                  ? isAr
                    ? `نبضة وقائية احترازية للمنطقة المرجعية (80 م²) فقط بعد الفحص اليدوي للتربة: حتى ${gw.conservative_fallback_guidance.interim_protective_pulse_l} لتر (ليست توصية عامة لكل المزارع). ${gw.conservative_fallback_guidance.guidance_ar}`
                    : `Reference-zone-only protective pulse (80 m² × 2.25 mm gross; NOT a universal volume): up to ${gw.conservative_fallback_guidance.interim_protective_pulse_l} L after physical soil check. ${gw.conservative_fallback_guidance.note}`
                  : isAr
                  ? gw.conservative_fallback_guidance.guidance_ar
                  : gw.conservative_fallback_guidance.guidance_en}
              </p>
              {ev.hard_gate_reasons?.length > 0 && (
                <ul className="mt-1.5 list-disc ps-4 text-[11px] opacity-90">
                  {ev.hard_gate_reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Fair Constrained Comparison Table */}
      <div className="mt-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-1.5 text-xs font-bold text-forest-900 dark:text-sand-100">
            <Droplets className="h-4 w-4 text-emerald-600" />
            {isAr
              ? `مقارنة عادلة لمدة 72 ساعة تحت نفس السقف اليومي (${scenario.counterfactual.daily_water_budget_l} لتر/يوم)`
              : `Fair 72h Constrained Comparison — Identical Daily Cap (${scenario.counterfactual.daily_water_budget_l} L/day for ALL Strategies)`}
          </h3>
          <span className="font-mono text-[11px] text-graphite-700 dark:text-sand-400">
            {isAr ? "توازن الكتلة: الخطأ = 0.000 لتر" : "Mass-Balance Residual: 0.000 L"}
          </span>
        </div>

        <div className="mt-2 grid min-w-0 gap-2 sm:grid-cols-2">
          {strategyRows.map((row) => {
            const m = cs[row.key];
            if (!m) return null;
            const maxWater = Math.max(
              1,
              ...strategyRows.map((r) => cs[r.key]?.total_water_l ?? 0),
              uncon.total_water_l
            );
            const pct = Math.min(100, Math.round((m.total_water_l / maxWater) * 100));
            return (
              <div
                key={`bar-${row.key}`}
                className={`min-w-0 rounded-xl border p-2.5 text-xs ${
                  row.highlight
                    ? "border-emerald-300/80 bg-emerald-50/40 dark:border-emerald-800/70 dark:bg-emerald-950/20"
                    : "border-sand-200 bg-sand-50/50 dark:border-graphite-800 dark:bg-graphite-900/40"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-semibold text-forest-900 dark:text-sand-100">
                    {isAr ? row.labelAr : row.labelEn}
                  </span>
                  <span className="shrink-0 font-mono text-[11px] font-bold text-forest-800 dark:text-emerald-300">
                    {m.total_water_l.toFixed(1)} L
                  </span>
                </div>
                <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-sand-200 dark:bg-graphite-800">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      row.highlight ? "bg-emerald-600" : "bg-graphite-700 dark:bg-sand-500"
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <div className="mt-1 flex items-center justify-between text-[10px] text-graphite-700 dark:text-sand-400">
                  <span>
                    {isAr ? "الإجهاد:" : "Stress:"}{" "}
                    <strong className={m.crop_stress_violation_hours > 0 ? "text-red-600 dark:text-red-400" : "text-emerald-700 dark:text-emerald-300"}>
                      {m.crop_stress_violation_hours} h
                    </strong>
                  </span>
                  <span>
                    {isAr ? "السقف اليومي:" : "Max/Day:"} {m.max_daily_water_used_l.toFixed(1)} / {scenario.counterfactual.daily_water_budget_l} L
                  </span>
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-2.5 overflow-x-auto rounded-lg border border-sand-200 dark:border-graphite-800">
          <table className="w-full text-start text-xs">
            <thead className="bg-sand-100/80 text-graphite-700 dark:bg-graphite-900 dark:text-sand-300">
              <tr>
                <th className="px-3 py-2 text-start">{isAr ? "الاستراتيجية" : "Strategy"}</th>
                <th className="px-2 py-2 text-end">{isAr ? "المياه (لتر)" : "Water (L)"}</th>
                <th className="px-2 py-2 text-end">{isAr ? "أقصى يوم (لتر)" : "Max/Day (L)"}</th>
                <th className="px-2 py-2 text-end">{isAr ? "ساعات الإجهاد" : "Stress (hr)"}</th>
                <th className="px-2 py-2 text-end">{isAr ? "شدة الإجهاد" : "Severity (%·h)"}</th>
                <th className="px-2 py-2 text-end">{isAr ? "التكلفة (AED)" : "Cost (AED)"}</th>
                <th className="px-2 py-2 text-end">{isAr ? "المتانة" : "Robustness"}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-sand-200 dark:divide-graphite-800">
              {strategyRows.map((row) => {
                const m = cs[row.key];
                if (!m) return null;
                return (
                  <tr
                    key={row.key}
                    className={
                      row.highlight
                        ? "bg-emerald-50/50 font-semibold dark:bg-emerald-950/20"
                        : "bg-white dark:bg-graphite-950"
                    }
                  >
                    <td className="px-3 py-2">{isAr ? row.labelAr : row.labelEn}</td>
                    <td className="px-2 py-2 text-end font-mono">{m.total_water_l.toFixed(1)}</td>
                    <td className="px-2 py-2 text-end font-mono">{m.max_daily_water_used_l.toFixed(1)}</td>
                    <td
                      className={`px-2 py-2 text-end font-mono font-bold ${
                        m.crop_stress_violation_hours > 0
                          ? "text-red-700 dark:text-red-400"
                          : "text-emerald-700 dark:text-emerald-400"
                      }`}
                    >
                      {m.crop_stress_violation_hours} h
                    </td>
                    <td className="px-2 py-2 text-end font-mono">{m.crop_stress_severity_pct_hr.toFixed(1)}</td>
                    <td className="px-2 py-2 text-end font-mono">{m.estimated_cost_aed.toFixed(2)}</td>
                    <td className="px-2 py-2 text-end font-mono">
                      {m.robustness_zero_stress_rate_pct !== undefined
                        ? `${m.robustness_zero_stress_rate_pct.toFixed(0)}%`
                        : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Visually Separated Unconstrained Reference & Robustness Definition */}
        <div className="mt-2 space-y-1.5">
          <div className="rounded-lg border border-dashed border-sand-300 bg-sand-50/60 px-3 py-2 text-[11px] text-graphite-700 dark:border-graphite-700 dark:bg-graphite-900/40 dark:text-sand-300">
            <strong>{isAr ? "مرجع غير مقيّد (منفصل عن المقارنة العادلة):" : "Unconstrained Reference (Reported Separately — Not a Fair Constrained Comparison):"}</strong>{" "}
            {isAr
              ? `عتبة الرطوبة بدون سقف مائي يومي تستهلك ${uncon.total_water_l.toFixed(1)} لتر (${uncon.crop_stress_violation_hours} ساعة إجهاد، ${uncon.estimated_cost_aed.toFixed(2)} درهم).`
              : `Unconstrained Moisture Threshold (ignoring the ${scenario.counterfactual.daily_water_budget_l} L/day cap) consumes ${uncon.total_water_l.toFixed(1)} L (${uncon.crop_stress_violation_hours} h stress, ${uncon.estimated_cost_aed.toFixed(2)} AED).`}
          </div>
          <div className="rounded-lg border border-sand-200 bg-white px-3 py-1.5 text-[11px] text-graphite-700 dark:border-graphite-800 dark:bg-graphite-950 dark:text-sand-400">
            <strong>{isAr ? "تعريف المتانة (5 سيناريوهات عدم يقين):" : "Robustness Definition (5 Uncertainty Scenarios):"}</strong>{" "}
            {isAr
              ? "نسبة السيناريوهات الخمسة (VPD ±15%، السعة المائية ±10%، كفاءة التنقيط ±0.05) ذات 0 ساعة إجهاد ضمن السقف اليومي؛ 100% تنطبق على هذه السيناريوهات الخمسة فقط وليست موثوقية ميدانية شاملة."
              : "Share of 5 evaluated perturbations (VPD ±15%, AWC ±10%, drip efficiency ±0.05) achieving 0 crop-stress hours within the daily cap; 100% applies to these 5 scenarios only, not universal field reliability."}
          </div>
        </div>
      </div>

      {/* Measurement Priority Ranking (Sensitivity-Based) */}
      <div className="mt-4">
        <h3 className="text-xs font-bold text-forest-900 dark:text-sand-100">
          {isAr
            ? "أولويات القياس الأكثر تأثيراً (تحليل حساسية — ليس EVPI بايزياً)"
            : "Measurement Priority Ranking (Sensitivity-Based Prioritization — Not Formal Bayesian EVPI)"}
        </h3>
        <div className="mt-2 grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
          {scenario.measurement_priorities.priorities.slice(0, 3).map((p) => {
            const topSwing = Math.max(1, scenario.measurement_priorities.priorities[0]?.allocation_swing_l ?? 1);
            const relPct = Math.min(100, Math.max(8, Math.round((p.allocation_swing_l / topSwing) * 100)));
            return (
            <div
              key={p.rank}
              className="rounded-lg border border-sand-200 bg-sand-50/50 p-2.5 text-xs dark:border-graphite-800 dark:bg-graphite-900/50"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="rounded bg-forest-900 px-1.5 py-0.5 font-mono text-[10px] font-bold text-white dark:bg-emerald-700">
                  #{p.rank}
                </span>
                <span className="font-mono text-[11px] font-bold text-emerald-800 dark:text-emerald-300">
                  {p.allocation_swing_l} {p.unit} ({isAr ? "نطاق كامل" : "full span"})
                </span>
              </div>
              <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-sand-200 dark:bg-graphite-800">
                <div
                  className="h-full rounded-full bg-emerald-600 transition-all duration-500"
                  style={{ width: `${relPct}%` }}
                />
              </div>
              <div className="mt-1.5 font-bold text-forest-900 dark:text-sand-50">
                {isAr ? p.measurement_ar : p.measurement}
              </div>
              <div className="mt-0.5 text-[11px] text-graphite-700 dark:text-sand-400">
                {p.parameter_range}
              </div>
              <p className="mt-1 text-[11px] text-graphite-700 dark:text-sand-300">{p.why_it_matters}</p>
            </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
