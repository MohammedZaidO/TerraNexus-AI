"use client";

import React, { useState } from "react";
import { useApp } from "./AppContext";
import { ONBOARDING_STEPS } from "@/lib/i18n";
import { Sprout, X } from "lucide-react";

export function OnboardingModal() {
  const { showOnboarding, setShowOnboarding, lang, t } = useApp();
  const [step, setStep] = useState(0);

  if (!showOnboarding) return null;
  const steps = ONBOARDING_STEPS[lang];
  const current = steps[step] || steps[0];

  const close = () => {
    localStorage.setItem("tn_onboarding_done", "1");
    setShowOnboarding(false);
    setStep(0);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      data-testid="onboarding-modal"
    >
      <div className="w-full max-w-lg rounded-2xl border border-sand-300 bg-sand-50 p-6 shadow-2xl dark:border-graphite-700 dark:bg-graphite-900">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-forest-800 text-sand-100">
              <Sprout className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-forest-900 dark:text-sand-100">
                {t("onboardingTitle")}
              </h2>
              <p className="text-xs text-graphite-700 dark:text-sand-300">
                {step + 1} / {steps.length}
              </p>
            </div>
          </div>
          <button
            onClick={close}
            aria-label={t("onboardingSkip")}
            className="rounded-lg p-1.5 text-graphite-700 hover:bg-sand-200 dark:text-sand-300 dark:hover:bg-graphite-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50/70 px-3.5 py-2.5 text-xs leading-relaxed text-forest-900 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-100">
          {lang === "ar"
            ? "TerraNexus AI هو منتج ذكاء زراعي عملي يدمج قياسات الحساسات الفيزيائية المسجّلة مع حسابات الري العلمية وسيناريوهات بيئية قابلة للتكرار. النتائج المحاكاة توضيحية وتخضع للتحقق الميداني الفعلي."
            : "TerraNexus AI is a working agricultural intelligence MVP integrating recorded physical sensor measurements, scientific irrigation calculations and reproducible environmental scenarios. Simulated outcomes are illustrative and remain subject to physical field validation."}
        </div>

        <div className="mt-4 rounded-xl border border-sand-200 bg-white p-4 dark:border-graphite-700 dark:bg-graphite-800">
          <h3 className="text-base font-semibold text-forest-800 dark:text-emerald-300">
            {current.title}
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-graphite-800 dark:text-sand-200">
            {current.body}
          </p>
        </div>

        <div className="mt-5 flex items-center justify-between">
          <button
            onClick={close}
            data-testid="onboarding-skip"
            className="rounded-lg px-3 py-2 text-sm font-medium text-graphite-700 hover:bg-sand-200 dark:text-sand-300 dark:hover:bg-graphite-800"
          >
            {t("onboardingSkip")}
          </button>
          <div className="flex items-center gap-2">
            {steps.map((_, idx) => (
              <span
                key={idx}
                className={`h-2 w-2 rounded-full ${
                  idx === step ? "bg-forest-700 dark:bg-emerald-400" : "bg-sand-300 dark:bg-graphite-700"
                }`}
              />
            ))}
          </div>
          {step < steps.length - 1 ? (
            <button
              onClick={() => setStep((s) => s + 1)}
              data-testid="onboarding-next"
              className="rounded-xl bg-forest-800 px-4 py-2 text-sm font-semibold text-sand-50 hover:bg-forest-700"
            >
              {t("onboardingNext")}
            </button>
          ) : (
            <button
              onClick={close}
              data-testid="onboarding-finish"
              className="rounded-xl bg-forest-800 px-4 py-2 text-sm font-semibold text-sand-50 hover:bg-forest-700"
            >
              {t("onboardingFinish")}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
