"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Droplets, FlaskConical, Info } from "lucide-react";
import { useApp } from "./AppContext";

interface StrategyRow {
  total_water_l: number;
  max_daily_water_used_l: number;
  crop_stress_violation_hours: number;
  estimated_cost_aed: number;
}

interface BenchmarkScenario {
  id: string;
  daily_water_budget_l: number;
  counterfactual: {
    hours: number;
    daily_water_budget_l: number;
    constrained_strategies: {
      moisture_threshold_constrained: StrategyRow;
      terranexus_evidence_aware: StrategyRow;
    };
  };
}

export function IrrigationPlanComparison() {
  const { lang } = useApp();
  const isAr = lang === "ar";
  const [scenarios, setScenarios] = useState<Record<string, BenchmarkScenario>>({});
  const [loadError, setLoadError] = useState<string | null>(null);
  const [activeCase, setActiveCase] = useState<"normal_conditions" | "limited_water_supply">(
    "normal_conditions"
  );

  useEffect(() => {
    let mounted = true;
    fetch("/demo-data/water_intelligence_benchmark.json")
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((doc) => {
        if (!mounted) return;
        const map: Record<string, BenchmarkScenario> = {};
        for (const s of doc.scenarios || []) {
          map[s.id] = s;
        }
        setScenarios(map);
      })
      .catch(() => {
        if (!mounted) return;
        setLoadError(
          isAr
            ? "تعذر تحميل ملف مقارنة خطط الري."
            : "Could not load the released irrigation benchmark fixture."
        );
      });
    return () => {
      mounted = false;
    };
  }, [isAr]);

  const sc = scenarios[activeCase];
  const thresh = sc?.counterfactual?.constrained_strategies?.moisture_threshold_constrained;
  const tn = sc?.counterfactual?.constrained_strategies?.terranexus_evidence_aware;
  const cap = sc?.counterfactual?.daily_water_budget_l ?? (activeCase === "normal_conditions" ? 750 : 450);

  return (
    <section
      id="compare-irrigation-plans"
      aria-labelledby="compare-plans-heading"
      data-testid="irrigation-plan-comparison"
      className="rounded-2xl border-2 border-sky-700/25 bg-white p-5 shadow-sm dark:border-sky-800/60 dark:bg-graphite-900 sm:p-6"
    >
      {/* Distinct visual provenance header: 72-hour simulation */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-sand-200 pb-3 dark:border-graphite-800">
        <div className="flex flex-wrap items-center gap-2">
          <span
            data-testid="simulation-72h-badge"
            className="inline-flex items-center gap-1.5 rounded-full border border-sky-700/30 bg-sky-50 px-3 py-1 text-xs font-bold text-sky-900 dark:border-sky-700/60 dark:bg-sky-950/50 dark:text-sky-200"
          >
            <FlaskConical className="h-3.5 w-3.5" />
            {isAr ? "محاكاة 72 ساعة" : "72-hour simulation"}
          </span>
          <span className="text-xs font-medium text-graphite-700 dark:text-sand-300">
            {isAr
              ? "ليست وفورات ميدانية مقاسة — قراءة مباشرة من ملف المعايير المنشور"
              : "Not measured field savings — read from the released benchmark fixture"}
          </span>
        </div>
        <Link
          href="/irrigation"
          className="inline-flex items-center gap-1 text-xs font-bold text-forest-800 hover:underline dark:text-emerald-300"
        >
          {isAr ? "جميع السيناريوهات الـ 8" : "All 8 scenarios"}
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      <div className="mt-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2
            id="compare-plans-heading"
            className="text-lg font-extrabold text-forest-900 dark:text-sand-50 sm:text-xl"
          >
            {isAr ? "مقارنة خطط الري تحت نفس السقف اليومي" : "Compare irrigation plans under a common daily cap"}
          </h2>
          <p className="mt-1 text-xs text-graphite-700 dark:text-sand-300">
            {isAr
              ? "بدّل بين الحالتين المنشورتين بنقرة واحدة وقارن اللترات المطبّقة وساعات إجهاد المحصول معاً."
              : "Switch between both published cases in one tap to see applied litres and modelled crop-stress hours side by side."}
          </p>
        </div>

        {/* One-action case switcher */}
        <div
          role="group"
          aria-label={isAr ? "اختيار حالة المحاكاة" : "Select published simulation case"}
          className="inline-flex flex-wrap gap-1.5 rounded-xl border border-sand-300 bg-sand-50 p-1 dark:border-graphite-700 dark:bg-graphite-800"
        >
          <button
            type="button"
            onClick={() => setActiveCase("normal_conditions")}
            data-testid="case-switch-normal"
            aria-pressed={activeCase === "normal_conditions"}
            className={`min-h-[38px] rounded-lg px-3 py-1.5 text-xs font-bold transition ${
              activeCase === "normal_conditions"
                ? "bg-forest-800 text-sand-50 shadow-sm"
                : "text-graphite-700 hover:bg-sand-200 dark:text-sand-300 dark:hover:bg-graphite-700"
            }`}
          >
            {isAr ? "ظروف طبيعية (750 لتر/يوم)" : "Normal conditions (750 L/day)"}
          </button>
          <button
            type="button"
            onClick={() => setActiveCase("limited_water_supply")}
            data-testid="case-switch-tight"
            aria-pressed={activeCase === "limited_water_supply"}
            className={`min-h-[38px] rounded-lg px-3 py-1.5 text-xs font-bold transition ${
              activeCase === "limited_water_supply"
                ? "bg-forest-800 text-sand-50 shadow-sm"
                : "text-graphite-700 hover:bg-sand-200 dark:text-sand-300 dark:hover:bg-graphite-700"
            }`}
          >
            {isAr ? "ميزانية مائية محدودة (450 لتر/يوم)" : "Tight budget (450 L/day)"}
          </button>
        </div>
      </div>

      {loadError ? (
        <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
          {loadError}
        </div>
      ) : !thresh || !tn ? (
        <div className="mt-4 h-36 animate-pulse rounded-xl bg-sand-100 dark:bg-graphite-800" />
      ) : (
        <>
          {/* Side-by-side policy comparison cards with visible 72-hour simulation tag beside numbers */}
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {[
              {
                key: "threshold",
                nameEn: "Threshold schedule",
                nameAr: "جدول العتبة التقليدي",
                row: thresh,
                highlight: false,
              },
              {
                key: "terranexus",
                nameEn: "TerraNexus plan",
                nameAr: "خطة TerraNexus",
                row: tn,
                highlight: true,
              },
            ].map((item) => {
              const stressZero = item.row.crop_stress_violation_hours === 0;
              return (
                <div
                  key={item.key}
                  data-testid={`plan-card-${item.key}`}
                  className={`min-w-0 rounded-xl border p-4 ${
                    item.highlight
                      ? "border-forest-700/50 bg-forest-50/50 dark:border-emerald-700/60 dark:bg-emerald-950/20"
                      : "border-sand-300 bg-sand-50/60 dark:border-graphite-700 dark:bg-graphite-800/60"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-extrabold text-forest-900 dark:text-sand-50">
                      {isAr ? item.nameAr : item.nameEn}
                    </h3>
                    <span className="rounded bg-sky-100 px-2 py-0.5 font-mono text-[10px] font-bold text-sky-900 dark:bg-sky-950/60 dark:text-sky-200">
                      {isAr ? "محاكاة 72 ساعة" : "72-hour simulation"}
                    </span>
                  </div>

                  <dl className="mt-3 grid grid-cols-3 gap-2 font-mono text-xs">
                    <div className="rounded-lg border border-sand-200 bg-white p-2 dark:border-graphite-700 dark:bg-graphite-900">
                      <dt className="text-[10px] text-graphite-700 dark:text-sand-400">
                        {isAr ? "السقف اليومي" : "Daily cap"}
                      </dt>
                      <dd className="mt-0.5 text-sm font-bold text-forest-900 dark:text-sand-50">
                        {cap} L/d
                      </dd>
                    </div>
                    <div className="rounded-lg border border-sand-200 bg-white p-2 dark:border-graphite-700 dark:bg-graphite-900">
                      <dt className="text-[10px] text-graphite-700 dark:text-sand-400">
                        {isAr ? "اللترات المطبّقة" : "Applied litres"}
                      </dt>
                      <dd className="mt-0.5 text-sm font-extrabold text-forest-900 dark:text-sand-50">
                        {item.row.total_water_l.toLocaleString("en-US", {
                          minimumFractionDigits: 1,
                          maximumFractionDigits: 1,
                        })}{" "}
                        L
                      </dd>
                    </div>
                    <div className="rounded-lg border border-sand-200 bg-white p-2 dark:border-graphite-700 dark:bg-graphite-900">
                      <dt className="text-[10px] text-graphite-700 dark:text-sand-400">
                        {isAr ? "إجهاد المحصول" : "Stress hours"}
                      </dt>
                      <dd
                        className={`mt-0.5 text-sm font-extrabold ${
                          stressZero
                            ? "text-emerald-700 dark:text-emerald-300"
                            : "text-terracotta-600 dark:text-orange-300"
                        }`}
                      >
                        {item.row.crop_stress_violation_hours} h
                      </dd>
                    </div>
                  </dl>
                </div>
              );
            })}
          </div>

          {/* Plain-language explanation of why litres alone is incomplete */}
          <div className="mt-3 rounded-xl border border-sand-300 bg-[#faf7f0] p-3.5 text-xs leading-relaxed text-graphite-800 dark:border-graphite-700 dark:bg-graphite-800/70 dark:text-sand-200">
            <div className="flex items-start gap-2">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-forest-700 dark:text-emerald-300" />
              <div>
                <strong className="text-forest-900 dark:text-sand-50">
                  {isAr
                    ? "لماذا لا تكفي اللترات وحدها لتقييم خطة الري؟"
                    : "Why reporting litres alone gives an incomplete picture:"}
                </strong>{" "}
                {activeCase === "normal_conditions" ? (
                  isAr ? (
                    <>
                      في الظروف الطبيعية (سقف 750 لتر/يوم، محاكاة 72 ساعة)، تستخدم خطة TerraNexus{" "}
                      <strong>2,131.5 لتر</strong> مقابل <strong>2,250.0 لتر</strong> لجدول العتبة (فارق 118.5 لتر) مع{" "}
                      <strong>0 ساعة إجهاد</strong> لكلتيهما. لكن انخفاض اللترات لا يكون مفيداً إلا إذا بقيت ساعات الإجهاد صفراً.
                    </>
                  ) : (
                    <>
                      Under normal conditions (750 L/day cap, 72-hour simulation), TerraNexus applies{" "}
                      <strong>2,131.5 L</strong> vs. <strong>2,250.0 L</strong> for the threshold schedule (-118.5 L) with{" "}
                      <strong>0 modelled stress hours</strong> for both. Lower water use is only helpful when crop stress stays at zero.
                    </>
                  )
                ) : isAr ? (
                  <>
                    تحت الميزانية المحدودة (سقف 450 لتر/يوم، محاكاة 72 ساعة)، تستهلك كل من خطة العتبة وخطة TerraNexus{" "}
                    <strong>1,350.0 لتر</strong> بالضبط وتتعرضان لـ <strong>46 ساعة إجهاد محاكي</strong>. عرض اللترات وحدها كان سيُخفي أن السقف المائي غير كافٍ لمنع إجهاد المحصول.
                  </>
                ) : (
                  <>
                    Under a tight 450 L/day budget (72-hour simulation), both the threshold schedule and TerraNexus apply{" "}
                    <strong>1,350.0 L</strong> and still incur <strong>46 modelled crop-stress hours</strong>. Showing litres alone would hide that the water cap itself is causing crop stress.
                  </>
                )}
              </div>
            </div>
          </div>

          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-graphite-700 dark:text-sand-400">
            <span className="inline-flex items-center gap-1">
              <Droplets className="h-3.5 w-3.5 text-forest-700 dark:text-emerald-300" />
              {isAr
                ? "مقارنة عادلة: نفس الطقس والتربة وكفاءة التنقيط (90%) والسقف اليومي لكلتا الخطتين."
                : "Fair comparison: identical weather, soil AWC, drip efficiency (90%), and daily cap for both plans."}
            </span>
            <span className="font-mono">
              {isAr ? "محاكاة 72 ساعة • توازن الكتلة 0.000 لتر" : "72-hour simulation • 0.000 L mass-balance residual"}
            </span>
          </div>
        </>
      )}
    </section>
  );
}
