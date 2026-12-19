"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, Compass, X } from "lucide-react";

interface TourStep {
  route: string;
  titleEn: string;
  titleAr: string;
  bodyEn: string;
  bodyAr: string;
}

const TOUR_STEPS: TourStep[] = [
  {
    route: "/",
    titleEn: "1. Agricultural Command Center",
    titleAr: "1. مركز القيادة الزراعية",
    bodyEn:
      "Start here to inspect farm-zone environmental status, moisture conditions, and the agricultural digital twin overview for the Al Dhafra reference farm.",
    bodyAr:
      "ابدأ من هنا لاستعراض حالة مناطق المزرعة المرجعية في الظفرة، ومؤشرات الرطوبة، والتوأم الرقمي الزراعي.",
  },
  {
    route: "/hardware-setup",
    titleEn: "2. Physical Sensor Intelligence (COM6)",
    titleAr: "2. ذكاء المستشعرات الفيزيائية (COM6)",
    bodyEn:
      "Inspect 34 genuine recorded Arduino Uno packets (26.7°C, 64% RH, 1.261 kPa VPD, raw soil ADC 613 — explicitly flagged UNCALIBRATED) kept strictly distinct from simulation.",
    bodyAr:
      "استعرض 34 حزمة حقيقية مسجّلة من Arduino Uno على منفذ COM6 (26.7°م، رطوبة 64%، وقراءة ADC خام 613 غير معايرة) منفصلة تماماً عن المحاكاة.",
  },
  {
    route: "/irrigation?scenario=normal_conditions",
    titleEn: "3. Evidence-Aware Water Intelligence",
    titleAr: "3. الذكاء المائي القائم على الأدلة",
    bodyEn:
      "Under identical 750 L/day conditions and exact mass balance (0.000 L residual), TerraNexus allocates 2,131.5 L vs. 2,250.0 L fixed — a 118.5 L (5.27%) simulated reduction with 0 stress hours.",
    bodyAr:
      "تحت نفس السقف اليومي (750 لتر/يوم) وتوازن كتلة دقيق، يخصص النظام 2,131.5 لتر مقابل 2,250 لتر للجدول الثابت — توفير محاكى قدره 118.5 لتر (5.27%) دون أي إجهاد.",
  },
  {
    route: "/irrigation?scenario=extreme_heat_43C",
    titleEn: "4. Extreme Heat (43°C) & Robustness",
    titleAr: "4. الحرارة الشديدة (43°م) والمتانة",
    bodyEn:
      "During 43°C extreme heat under a 2,400 L/day cap, fixed schedules suffer 61 crop-stress hours while TerraNexus delivers 7,051.3 L with 0 stress hours across all 5 evaluated uncertainty scenarios.",
    bodyAr:
      "عند 43°م تحت سقف 2,400 لتر/يوم، يعاني الجدول الثابت من 61 ساعة إجهاد بينما يحقق النظام 0 ساعة إجهاد عبر جميع سيناريوهات عدم اليقين الخمسة.",
  },
  {
    route: "/irrigation?scenario=uncalibrated_com6_adc_613",
    titleEn: "5. Agricultural Safety & Calibration Priority",
    titleAr: "5. الأمان الزراعي وأولوية المعايرة",
    bodyEn:
      "Uncalibrated COM6 ADC 613 and conflicting sensors block automation without ever recommending zero irrigation, offering reference-zone-scoped manual guidance and ranking two-point calibration #1 (1,468.9 L / 12h span).",
    bodyAr:
      "تُوقف القراءات غير المعايرة أو المتعارضة التشغيل الآلي دون التوصية بصفر ري، مع توجيه احتياطي مقيّد بالمنطقة المرجعية وترتيب المعايرة الثنائية كأولوية أولى.",
  },
  {
    route: "/assistant",
    titleEn: "6. Bilingual AI Agronomist",
    titleAr: "6. المستشار الزراعي ثنائي اللغة",
    bodyEn:
      "Explore structured 6-part agronomic reasoning listing observed evidence, scientific rationale, and missing measurements, with printable English and Arabic reports.",
    bodyAr:
      "اطّلع على التوصيات الزراعية المنظمة من 6 أجزاء مع توضيح الأدلة والقياسات المفقودة وإمكانية طباعة وتصدير التقارير بالعربية والإنجليزية.",
  },
  {
    route: "/research",
    titleEn: "7. Scientific Evidence & Limitations",
    titleAr: "7. الأدلة العلمية والشفافية المنهجية",
    bodyEn:
      "Review our reproducible benchmark methodology, honest experimental crop screening (Candidate C: 41.38% overall / 72.73% selective at 30.34% coverage), and verified UAE stakeholder feedback.",
    bodyAr:
      "راجع منهجية التقييم العلمي القابلة للتكرار، والنتائج الشفافة لنموذج الفحص التجريبي Candidate C، وآراء أصحاب المصلحة المحليين في الإمارات.",
  },
];

interface GuidedProductTourProps {
  open: boolean;
  stepIndex: number;
  setStepIndex: (i: number) => void;
  onClose: () => void;
  isAr: boolean;
}

export function GuidedProductTour({
  open,
  stepIndex,
  setStepIndex,
  onClose,
  isAr,
}: GuidedProductTourProps) {
  const router = useRouter();
  const step = TOUR_STEPS[stepIndex] || TOUR_STEPS[0];

  useEffect(() => {
    if (!open) return;
    const target = step.route;
    const current = window.location.pathname + window.location.search;
    if (current !== target) {
      router.push(target);
    }
    const q = target.split("scenario=")[1];
    if (q) {
      window.dispatchEvent(new CustomEvent("terranexus:select-scenario", { detail: q }));
    }
  }, [open, stepIndex, step.route, router]);

  useEffect(() => {
    if (!open) return;
    const onPopState = () => {
      const loc = window.location.pathname + window.location.search;
      const matched = TOUR_STEPS.findIndex((s) => s.route === loc || s.route.split("?")[0] === loc);
      if (matched >= 0 && matched !== stepIndex) {
        setStepIndex(matched);
      }
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, [open, stepIndex, setStepIndex]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      const isEditable =
        el &&
        (el.tagName === "INPUT" ||
          el.tagName === "TEXTAREA" ||
          el.tagName === "SELECT" ||
          el.isContentEditable);
      if (e.key === "Escape") {
        onClose();
        return;
      }
      if (isEditable) return;
      if (e.key === "ArrowRight" && !isAr && stepIndex < TOUR_STEPS.length - 1) setStepIndex(stepIndex + 1);
      if (e.key === "ArrowLeft" && !isAr && stepIndex > 0) setStepIndex(stepIndex - 1);
      if (e.key === "ArrowLeft" && isAr && stepIndex < TOUR_STEPS.length - 1) setStepIndex(stepIndex + 1);
      if (e.key === "ArrowRight" && isAr && stepIndex > 0) setStepIndex(stepIndex - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, stepIndex, setStepIndex, onClose, isAr]);

  if (!open) return null;

  const isFirst = stepIndex === 0;
  const isLast = stepIndex === TOUR_STEPS.length - 1;

  return (
    <aside
      role="region"
      aria-label={isAr ? "جولة تعريفية موجهة للمنصة" : "Guided Product Tour"}
      data-testid="guided-product-tour"
      className="fixed bottom-4 end-4 z-40 w-[calc(100vw-2rem)] max-w-md rounded-2xl border-2 border-emerald-600/60 bg-white/95 p-4 text-graphite-900 shadow-2xl backdrop-blur dark:border-emerald-500/50 dark:bg-graphite-900/95 dark:text-sand-100"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-900 dark:bg-emerald-900/50 dark:text-emerald-200">
          <Compass className="h-3.5 w-3.5" />
          <span>
            {isAr
              ? `جولة موجهة • ${stepIndex + 1} / ${TOUR_STEPS.length}`
              : `Guided Product Tour • ${stepIndex + 1} / ${TOUR_STEPS.length}`}
          </span>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label={isAr ? "إنهاء الجولة" : "Exit tour"}
          data-testid="tour-exit-btn"
          className="rounded-lg p-1 text-graphite-600 hover:bg-sand-200 dark:text-sand-300 dark:hover:bg-graphite-800"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Step progress bar */}
      <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-sand-200 dark:bg-graphite-800">
        <div
          className="h-full rounded-full bg-emerald-600 transition-all duration-300"
          style={{ width: `${((stepIndex + 1) / TOUR_STEPS.length) * 100}%` }}
        />
      </div>

      <h3 className="mt-3 text-sm font-extrabold text-forest-900 dark:text-sand-50">
        {isAr ? step.titleAr : step.titleEn}
      </h3>
      <p className="mt-1 text-xs leading-relaxed text-graphite-700 dark:text-sand-300">
        {isAr ? step.bodyAr : step.bodyEn}
      </p>

      <div className="mt-3.5 flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={onClose}
          data-testid="tour-skip-btn"
          className="text-xs font-semibold text-graphite-600 hover:underline dark:text-sand-400"
        >
          {isAr ? "تخطي الجولة" : "Skip"}
        </button>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={isFirst}
            onClick={() => setStepIndex(Math.max(0, stepIndex - 1))}
            data-testid="tour-back-btn"
            className="inline-flex items-center gap-1 rounded-lg border border-sand-300 px-2.5 py-1.5 text-xs font-semibold hover:bg-sand-100 disabled:opacity-40 dark:border-graphite-700 dark:hover:bg-graphite-800"
          >
            {isAr ? <ArrowRight className="h-3.5 w-3.5" /> : <ArrowLeft className="h-3.5 w-3.5" />}
            {isAr ? "السابق" : "Back"}
          </button>
          {isLast ? (
            <button
              type="button"
              onClick={onClose}
              data-testid="tour-finish-btn"
              className="rounded-lg bg-forest-800 px-3 py-1.5 text-xs font-bold text-white hover:bg-forest-700"
            >
              {isAr ? "إنهاء" : "Exit"}
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setStepIndex(Math.min(TOUR_STEPS.length - 1, stepIndex + 1))}
              data-testid="tour-next-btn"
              className="inline-flex items-center gap-1 rounded-lg bg-forest-800 px-3 py-1.5 text-xs font-bold text-white hover:bg-forest-700"
            >
              {isAr ? "التالي" : "Next"}
              {isAr ? <ArrowLeft className="h-3.5 w-3.5" /> : <ArrowRight className="h-3.5 w-3.5" />}
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
