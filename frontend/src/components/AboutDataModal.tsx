"use client";

import React, { useEffect, useRef } from "react";
import { Info, ShieldCheck, X } from "lucide-react";

interface AboutDataModalProps {
  open: boolean;
  onClose: () => void;
  isAr: boolean;
}

export function AboutDataModal({ open, onClose, isAr }: AboutDataModalProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    const prevFocus = document.activeElement as HTMLElement | null;
    dialogRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onCloseRef.current();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusables = dialogRef.current.querySelectorAll<HTMLElement>(
          'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
        );
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && (document.activeElement === first || document.activeElement === dialogRef.current)) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      prevFocus?.focus();
    };
  }, [open]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={isAr ? "حول بيانات ومنهجية TerraNexus AI" : "About TerraNexus AI Data & Provenance"}
      data-testid="about-data-modal"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        ref={dialogRef}
        tabIndex={-1}
        className="w-full max-w-xl rounded-2xl border border-sand-300 bg-white p-5 text-graphite-900 shadow-2xl focus:outline-none dark:border-graphite-700 dark:bg-graphite-900 dark:text-sand-100"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between gap-2 border-b border-sand-200 pb-3 dark:border-graphite-800">
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4 text-emerald-600" />
            <h2 className="text-sm font-extrabold text-forest-900 dark:text-sand-50">
              {isAr ? "حول بياناتنا وشفافية القياس" : "About Our Data & Measurement Provenance"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={isAr ? "إغلاق" : "Close"}
            className="rounded-lg p-1 text-graphite-600 hover:bg-sand-200 dark:text-sand-300 dark:hover:bg-graphite-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-3 space-y-2.5 text-xs leading-relaxed text-graphite-700 dark:text-sand-300">
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 dark:border-emerald-800 dark:bg-emerald-950/30">
            <div className="flex items-center gap-1.5 font-bold text-emerald-900 dark:text-emerald-200">
              <ShieldCheck className="h-3.5 w-3.5" />
              {isAr ? "القياسات الفيزيائية المسجّلة (Arduino Uno COM6)" : "Recorded Physical Telemetry (Arduino Uno COM6)"}
            </div>
            <p className="mt-1">
              {isAr
                ? "34 حزمة حقيقية تم التحقق منها (0 أخطاء قراءة، 26.7°م، 64% رطوبة، قراءة تربة خام ADC 613 غير معايرة). في مساحة التقييم العامة تُعرض كإعادة تشغيل مسجّلة وليست اتصالاً مباشراً بمضخة أو مستشعر حالياً."
                : "34 genuine verified packets (0 parse errors, 26.7°C, 64% RH, raw soil ADC 613 explicitly UNCALIBRATED). In this public Evaluation Workspace, it is replayed as recorded evidence — not live connected hardware."}
            </p>
          </div>

          <p>
            <strong>{isAr ? "المعايير المحاكاة للري:" : "Simulated Irrigation Benchmarks:"}</strong>{" "}
            {isAr
              ? "جميع أرقام توفير المياه (مثل 5.27% في الظروف الطبيعية) ناتجة عن معيار محاكاة خاضع لقيود عادلة وتوازن كتلة دقيق (خطأ 0.000 لتر)، وليست توفيراً ميدانياً مقاساً بعد."
              : "All water-reduction figures (including 5.27% under normal conditions) come from reproducible fair-constrained simulations with exact mass balance (0.000 L residual) — not yet measured physical field savings."}
          </p>

          <p>
            <strong>{isAr ? "فحص المحاصيل التجريبي (Candidate C):" : "Experimental Crop Screening (Candidate C):"}</strong>{" "}
            {isAr
              ? "يعمل نموذج MobileNetV2 ONNX محلياً داخل المتصفح (دقة إجمالية 41.38% ودقة انتقائية 72.73% عند تغطية 30.34% على 145 صورة PlantDoc). يُستخدم كفحص مساعد تجريبي فقط وليس تشخيصاً زراعياً مستقلاً."
              : "Browser ONNX MobileNetV2 (41.38% overall accuracy, 72.73% selective accuracy at 30.34% coverage on 145 untouched PlantDoc images) is positioned strictly as experimental supplementary screening, never standalone diagnosis."}
          </p>

          <p className="rounded-lg border border-amber-300 bg-amber-50/70 px-3 py-2 text-amber-950 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
            <strong>{isAr ? "التحقق الميداني المتبقي بشفافية:" : "Pending Physical Field Validation:"}</strong>{" "}
            {isAr
              ? "المعايرة الثنائية للتربة، واختبار الاستمرارية (30–60 دقيقة)، وتجربة الري المقاسة بالمليلتر تبقى مجدولة بوضوح للمرحلة الميدانية القادمة."
              : "Physical two-point soil calibration, 30–60 min sensor soak testing, and measured mL irrigation trials remain transparently pending."}
          </p>
        </div>

        <div className="mt-4 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl bg-forest-800 px-4 py-2 text-xs font-bold text-white hover:bg-forest-700"
          >
            {isAr ? "فهمت" : "Got it"}
          </button>
        </div>
      </div>
    </div>
  );
}
