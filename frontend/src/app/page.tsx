"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  Compass,
  Download,
  Droplets,
  FlaskConical,
  Leaf,
  PlayCircle,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { apiFetch, fmtVal } from "@/lib/api";
import { useApp } from "@/components/AppContext";
import { BotanicalHeroIllustration } from "@/components/BotanicalHeroIllustration";

export default function CommandCenterPage() {
  const { lang, t, uiMode, operatingMode, unoStatus, refreshGlobalStatus } = useApp();
  const [data, setData] = useState<any>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch("/api/dashboard/summary");
      setData(res);
    } catch {
      // handled by global banner
    }
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, [load, operatingMode]);

  const quickSample = async (zoneId: string) => {
    setBusy(`sample-${zoneId}`);
    setToast(null);
    try {
      const res = await apiFetch("/api/soil/sample", {
        method: "POST",
        body: JSON.stringify({ zone_id: zoneId }),
      });
      setToast(
        lang === "ar"
          ? `تم أخذ العينة ${res.sample.sample_id} (${res.sample.moisture_calibrated}%)`
          : `Collected sample ${res.sample.sample_id} (${res.sample.moisture_calibrated}% calibrated moisture)`
      );
      await load();
      await refreshGlobalStatus();
    } catch (e: any) {
      setToast(e.message);
    } finally {
      setBusy(null);
    }
  };

  const quickApproveIrrigate = async (zoneId: string) => {
    setBusy(`irr-${zoneId}`);
    setToast(null);
    try {
      const apr = await apiFetch("/api/irrigation/approve", {
        method: "POST",
        body: JSON.stringify({ zone_id: zoneId, approved_by: "Command Center Operator" }),
      });
      const exe = await apiFetch(`/api/irrigation/execute/${apr.approval_id}`, { method: "POST" });
      setToast(
        lang === "ar"
          ? `تم تنفيذ الري (${exe.approval.measured_volume_l} لتر) — الحالة: ${exe.ack.status}`
          : `Irrigation executed (${exe.approval.measured_volume_l} L delivered) — Ack: ${exe.ack.status}`
      );
      await load();
      await refreshGlobalStatus();
    } catch (e: any) {
      setToast(e.message);
    } finally {
      setBusy(null);
    }
  };

  if (!data) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-graphite-700 dark:text-sand-300">
        Loading TerraNexus AI Command Center...
      </div>
    );
  }

  const tel = data.latest_telemetry;
  const kpis = data.kpis;

  return (
    <div className="space-y-6">
      {/* Editorial Agricultural Hero with Botanical Visualization */}
      <section className="relative overflow-hidden rounded-3xl border border-forest-800/30 bg-gradient-to-br from-forest-950 via-forest-900 to-graphite-950 p-5 text-sand-50 shadow-lg sm:p-7 lg:p-8">
        <div className="grid items-center gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <div className="inline-flex flex-wrap items-center gap-2 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-3 py-1 text-[11px] font-semibold text-emerald-200">
              <span>
                {unoStatus?.connected
                  ? `LIVE HARDWARE: TerraNode UNO (${unoStatus.port})`
                  : lang === "ar"
                  ? "منصة الظفرة للذكاء الزراعي • الإصدار الموثّق"
                  : "Al Dhafra Agricultural Intelligence • Verified MVP"}
              </span>
              <span className="opacity-50">•</span>
              <span>{uiMode === "farmer" ? t("farmerMode") : t("expertMode")}</span>
            </div>

            <h1 className="text-2xl font-extrabold leading-tight tracking-tight text-sand-50 sm:text-3xl lg:text-4xl">
              {lang === "ar"
                ? "مستقبل الزراعة يبدأ بقرارات أفضل."
                : "The future of farming starts with better decisions."}
            </h1>

            <p className="max-w-2xl text-sm leading-relaxed text-sand-200/95 sm:text-base">
              {lang === "ar"
                ? "ذكاء زراعي قائم على الأدلة لإدارة مياه مستدامة وزراعة مرنة في الظفرة — يجمع بين قياسات المستشعرات الفيزيائية، ونماذج الري المقيّدة، وبوابات الأمان الزراعي."
                : "Evidence-aware agricultural intelligence for sustainable water management and resilient farming — uniting recorded physical telemetry, constrained irrigation science, and agricultural safety gates."}
            </p>

            {/* Primary, Secondary & Tertiary Actions (Zero Login Required) */}
            <div className="flex flex-wrap items-center gap-2.5 pt-1">
              <Link
                href="/irrigation"
                data-testid="hero-explore-platform-btn"
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-bold text-forest-950 shadow-sm transition hover:bg-emerald-400 focus:outline-none focus:ring-2 focus:ring-emerald-300"
              >
                <Droplets className="h-4 w-4" />
                <span>{lang === "ar" ? "استكشف المنصة" : "Explore Platform"}</span>
                <ArrowRight className="h-4 w-4 rtl:rotate-180" />
              </Link>

              <button
                type="button"
                data-testid="hero-watch-showcase-btn"
                onClick={() => window.dispatchEvent(new Event("terranexus:open-video"))}
                className="inline-flex items-center gap-2 rounded-xl border border-sand-200/25 bg-white/10 px-4 py-2.5 text-sm font-semibold text-sand-50 transition hover:bg-white/20 focus:outline-none focus:ring-2 focus:ring-emerald-300"
              >
                <PlayCircle className="h-4 w-4 text-emerald-300" />
                <span>{lang === "ar" ? "شاهد العرض المرئي" : "Watch Product Showcase"}</span>
              </button>

              <Link
                href="/research"
                data-testid="hero-scientific-evidence-btn"
                className="inline-flex items-center gap-1.5 rounded-xl border border-sand-200/20 px-3.5 py-2.5 text-xs font-semibold text-sand-200 transition hover:bg-white/10 hover:text-white"
              >
                <ShieldCheck className="h-4 w-4 text-emerald-300" />
                <span>{lang === "ar" ? "استكشف الأدلة العلمية" : "Explore Scientific Evidence"}</span>
              </Link>

              <button
                type="button"
                data-testid="hero-guided-tour-btn"
                onClick={() => window.dispatchEvent(new Event("terranexus:start-tour"))}
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-400/30 bg-emerald-950/50 px-3.5 py-2.5 text-xs font-semibold text-emerald-200 transition hover:bg-emerald-900/60"
              >
                <Compass className="h-4 w-4" />
                <span>{lang === "ar" ? "جولة تعريفية موجهة" : "Guided Product Tour"}</span>
              </button>
            </div>

            {/* Single Concise Scientific Provenance Disclosure */}
            <p className="border-t border-white/10 pt-3 text-[11px] leading-relaxed text-sand-300/90">
              {lang === "ar"
                ? "شفافية علمية: تتضمن مساحة التقييم قياسات COM6 الفيزيائية المسجّلة (34 حزمة، غير معايرة) وسيناريوهات ري مرجعية محاكاة؛ ويبقى التحقق الميداني الفيزيائي مجدولاً بشفافية."
                : "Scientific transparency: this workspace integrates recorded Arduino Uno COM6 telemetry (34 verified packets, UNCALIBRATED) and reproducible irrigation scenarios; simulated outcomes remain subject to physical field validation."}
            </p>
          </div>

          <div className="lg:col-span-5">
            <BotanicalHeroIllustration isAr={lang === "ar"} />
          </div>
        </div>

        {/* Utility Row (Refresh & Expert Exports) */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-white/10 pt-3">
          <span className="text-xs font-semibold text-sand-200">
            {t("dailyStatus")} — {lang === "ar" ? "مزرعة الظفرة المرجعية" : "Al Dhafra Reference Farm"}
          </span>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={load}
              className="inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-xs font-semibold text-white hover:bg-white/20"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {lang === "ar" ? "تحديث" : "Refresh"}
            </button>
            {uiMode === "expert" && (
              <>
                <a
                  href="/api/reports/export?format=json"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-sand-100 px-3 py-1.5 text-xs font-bold text-forest-900 hover:bg-sand-200"
                >
                  <Download className="h-3.5 w-3.5" />
                  {t("exportJson")}
                </a>
                <a
                  href="/api/reports/export?format=csv"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-sand-200/90 px-3 py-1.5 text-xs font-bold text-forest-900 hover:bg-sand-300"
                >
                  <Download className="h-3.5 w-3.5" />
                  {t("exportCsv")}
                </a>
              </>
            )}
          </div>
        </div>
      </section>

      {/* Visual Scientific Evidence Strip */}
      <section className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6" aria-label="Verified Scientific Evidence">
        {[
          {
            val: "5.27%",
            en: "Normal Simulated Water Reduction",
            ar: "توفير مائي محاكى (طبيعي)",
            subEn: "2,131.5 L vs 2,250 L (0h stress)",
            subAr: "2,131.5 مقابل 2,250 لتر",
          },
          {
            val: "34 pkts",
            en: "Verified COM6 Telemetry",
            ar: "حزم COM6 فيزيائية موثّقة",
            subEn: "0 errors • ADC 613 UNCAL",
            subAr: "0 أخطاء • ADC 613 غير معاير",
          },
          {
            val: "34 / 34",
            en: "Automated Backend Tests",
            ar: "اختبارات خلفية ناجحة",
            subEn: "0.000 L mass-balance residual",
            subAr: "خطأ توازن الكتلة 0.000 لتر",
          },
          {
            val: "84 / 84",
            en: "EN & AR Responsive Checks",
            ar: "فحوصات استجابة عربية/إنجليزية",
            subEn: "320–1440px • 0px overflow",
            subAr: "0px تجاوز أفقي",
          },
          {
            val: "12 / 12",
            en: "Public Zero-Login Routes",
            ar: "مسارات عامة دون تسجيل دخول",
            subEn: "Browser ONNX + FAO-56",
            subAr: "تشغيل فوري في المتصفح",
          },
          {
            val: "72.73%",
            en: "Candidate C Selective CV",
            ar: "دقة انتقائية للفحص التجريبي",
            subEn: "41.38% overall • 30.34% cov.",
            subAr: "فحص مساعد تجريبي فقط",
          },
        ].map((item) => (
          <div
            key={item.en}
            className="rounded-2xl border border-sand-300/90 bg-white/95 p-3 shadow-sm dark:border-graphite-800 dark:bg-graphite-900/95"
          >
            <div className="font-mono text-lg font-extrabold text-forest-800 dark:text-emerald-300">
              {item.val}
            </div>
            <div className="mt-0.5 text-[11px] font-bold text-forest-950 dark:text-sand-100">
              {lang === "ar" ? item.ar : item.en}
            </div>
            <div className="mt-0.5 text-[10px] text-graphite-600 dark:text-sand-400">
              {lang === "ar" ? item.subAr : item.subEn}
            </div>
          </div>
        ))}
      </section>

      {toast && (
        <div
          data-testid="command-toast"
          className="flex items-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      {/* KPI Strip */}
      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="card-industrial">
          <div className="flex items-center justify-between text-xs font-semibold text-graphite-700 dark:text-sand-300">
            <span>{t("waterDelivered")}</span>
            <Droplets className="h-4 w-4 text-forest-500" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-forest-900 dark:text-sand-50">
            {kpis.total_water_delivered_l} L
          </div>
          <div className="mt-1 text-[11px] text-graphite-700 dark:text-sand-400">
            {kpis.completed_irrigations_count} {lang === "ar" ? "دورات ري مكتملة" : "completed pulses"}
          </div>
        </div>

        <div className="card-industrial">
          <div className="flex items-center justify-between text-xs font-semibold text-graphite-700 dark:text-sand-300">
            <span>{t("soilSamples")}</span>
            <FlaskConical className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-forest-900 dark:text-sand-50">
            {kpis.soil_samples_count}
          </div>
          <div className="mt-1 text-[11px] text-graphite-700 dark:text-sand-400">
            {lang === "ar" ? "عينات تربة موثقة" : "calibrated lab records"}
          </div>
        </div>

        <div className="card-industrial">
          <div className="flex items-center justify-between text-xs font-semibold text-graphite-700 dark:text-sand-300">
            <span>{t("plantInspections")}</span>
            <Leaf className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-forest-900 dark:text-sand-50">
            {kpis.plant_inspections_count}
          </div>
          <div className="mt-1 text-[11px] text-graphite-700 dark:text-sand-400">
            {lang === "ar" ? "فحوصات بصرية OpenCV" : "OpenCV visual screenings"}
          </div>
        </div>

        <div className="card-industrial">
          <div className="flex items-center justify-between text-xs font-semibold text-graphite-700 dark:text-sand-300">
            <span>{t("robotStatus")}</span>
            <Bot className="h-4 w-4 text-forest-700 dark:text-emerald-400" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-forest-900 dark:text-sand-50">
            {data.robot_status.connected
              ? fmtVal(tel?.battery_percent, "%", "Online")
              : t("offline")}
          </div>
          <div className="mt-1 text-[11px] text-graphite-700 dark:text-sand-400">
            {tel?.zone_id ? `${lang === "ar" ? "المنطقة:" : "Zone:"} ${tel.zone_id}` : operatingMode}
          </div>
        </div>
      </section>

      {/* Farmer Quick Touch Controls vs Expert Live Telemetry */}
      {uiMode === "farmer" ? (
        <section className="grid gap-4 md:grid-cols-2">
          <div className="card-industrial space-y-3">
            <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
              {t("recommendedActions")}
            </h2>
            {data.recommendations.map((rec: any, i: number) => (
              <div
                key={i}
                className="rounded-xl border border-sand-300 bg-sand-50 p-4 dark:border-graphite-700 dark:bg-graphite-800"
              >
                <div className="text-sm font-bold text-forest-900 dark:text-sand-50">
                  {lang === "ar" ? rec.title_ar : rec.title_en}
                </div>
                <p className="mt-1 text-xs text-graphite-700 dark:text-sand-300">
                  {lang === "ar" ? rec.reason_ar : rec.reason_en}
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {rec.action_type === "IRRIGATION" ? (
                    <button
                      onClick={() => quickApproveIrrigate(rec.zone_id)}
                      disabled={busy !== null}
                      data-testid="farmer-quick-irrigate-btn"
                      className="rounded-xl bg-forest-800 px-4 py-2.5 text-sm font-bold text-sand-50 hover:bg-forest-700 disabled:opacity-50"
                    >
                      {busy === `irr-${rec.zone_id}` ? "..." : t("approveIrrigation")}
                    </button>
                  ) : (
                    <button
                      onClick={() => quickSample(rec.zone_id)}
                      disabled={busy !== null}
                      data-testid="farmer-quick-sample-btn"
                      className="rounded-xl bg-amber-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-amber-700 disabled:opacity-50"
                    >
                      {busy === `sample-${rec.zone_id}` ? "..." : t("collectSample")}
                    </button>
                  )}
                  <Link
                    href="/assistant"
                    className="inline-flex items-center gap-1.5 rounded-xl border border-sand-300 bg-white px-4 py-2.5 text-sm font-semibold text-forest-800 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-900 dark:text-sand-100"
                  >
                    <Sparkles className="h-4 w-4" />
                    {t("navAssistant")}
                  </Link>
                </div>
              </div>
            ))}
          </div>

          <div className="card-industrial space-y-3">
            <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
              {t("activeAlerts")} ({data.alerts.length})
            </h2>
            {data.alerts.length === 0 ? (
              <p className="text-sm text-emerald-700 dark:text-emerald-300">
                {lang === "ar" ? "جميع المناطق ضمن النطاق الآمن." : "All monitored zones are within safe operating thresholds."}
              </p>
            ) : (
              data.alerts.slice(0, 4).map((a: any, idx: number) => (
                <div
                  key={idx}
                  className={`rounded-xl border p-3.5 text-sm ${
                    a.severity === "CRITICAL"
                      ? "border-red-300 bg-red-50 text-red-950 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200"
                      : "border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
                  }`}
                >
                  <div className="flex items-center gap-2 font-bold">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    <span>{lang === "ar" ? a.title_ar : a.title_en}</span>
                  </div>
                  <p className="mt-1 text-xs opacity-90">
                    {lang === "ar" ? a.detail_ar : a.detail_en}
                  </p>
                </div>
              ))
            )}
          </div>
        </section>
      ) : (
        <section className="card-industrial">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
              {lang === "ar" ? "القياس الحي عن بُعد (بروتوكول v1.0)" : "Live Telemetry Frame (Protocol v1.0)"}
            </h2>
            <span className="font-mono text-xs text-graphite-700 dark:text-sand-300">
              quality={tel?.sensor_quality ?? "UNAVAILABLE"} • source={tel?.data_source ?? "unavailable"}
            </span>
          </div>
          {tel ? (
            <div className="mt-3 grid grid-cols-2 gap-2.5 font-mono text-xs sm:grid-cols-4 lg:grid-cols-6">
              {[
                ["Moisture (Cal)", fmtVal(tel.soil_moisture_percent, "%")],
                ["Moisture (Raw)", fmtVal(tel.soil_moisture_raw, " ADC")],
                ["Soil Temp", fmtVal(tel.soil_temperature_c, " °C")],
                ["Air Temp", fmtVal(tel.air_temperature_c, " °C")],
                ["Water EC", fmtVal(tel.ec_ms_cm, " mS/cm")],
                ["Soil pH", fmtVal(tel.ph, "", t("unavailable"))],
              ].map(([label, val]) => (
                <div
                  key={label}
                  className="rounded-xl border border-sand-200 bg-sand-50 p-2.5 dark:border-graphite-700 dark:bg-graphite-800"
                >
                  <div className="text-[10px] uppercase text-graphite-700 dark:text-sand-400">{label}</div>
                  <div className="mt-1 text-sm font-bold text-forest-900 dark:text-sand-50">{val}</div>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-3 text-sm text-red-700 dark:text-red-300">
              {t("noFallbackNotice")}
            </p>
          )}
        </section>
      )}

      {/* Farm Zones Overview */}
      <section className="card-industrial">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
            {t("soilCondition")}
          </h2>
          <Link href="/twin" className="text-xs font-bold text-forest-700 hover:underline dark:text-emerald-300">
            {t("navTwin")} →
          </Link>
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {data.zones.map((z: any) => (
            <div
              key={z.id}
              className="rounded-xl border border-sand-300 bg-sand-50/70 p-3.5 dark:border-graphite-700 dark:bg-graphite-800/70"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="text-sm font-bold text-forest-900 dark:text-sand-50">
                  {lang === "ar" ? z.name_ar : z.name_en}
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                    z.condition === "DRY"
                      ? "bg-terracotta-500/15 text-terracotta-600 dark:text-orange-300"
                      : z.condition === "OPTIMAL"
                      ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                      : z.condition === "WET"
                      ? "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300"
                      : "bg-sand-200 text-graphite-700 dark:bg-graphite-700 dark:text-sand-300"
                  }`}
                >
                  {z.condition}
                </span>
              </div>
              <div className="mt-2 font-mono text-xl font-extrabold text-forest-800 dark:text-emerald-300">
                {fmtVal(z.current_moisture_percent, "%", t("unavailable"))}
              </div>
              <div className="mt-1 text-[11px] text-graphite-700 dark:text-sand-400">
                {lang === "ar" ? "المستهدف:" : "Target:"} {z.target_moisture_min}–{z.target_moisture_max}% • EC{" "}
                {fmtVal(z.current_ec_ms_cm, " mS/cm")}
              </div>
              <div className="mt-3 flex gap-1.5">
                <button
                  onClick={() => quickSample(z.id)}
                  disabled={busy !== null}
                  className="flex-1 rounded-lg border border-sand-300 bg-white px-2 py-1.5 text-xs font-semibold text-forest-900 hover:bg-sand-200 dark:border-graphite-600 dark:bg-graphite-900 dark:text-sand-100"
                >
                  {t("collectSample")}
                </button>
                <Link
                  href={`/irrigation?zone=${z.id}`}
                  className="rounded-lg bg-forest-800 px-2.5 py-1.5 text-xs font-semibold text-sand-50 hover:bg-forest-700"
                >
                  {t("navIrrigation")}
                </Link>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Genuine UAE Stakeholder Consultations & 30/60/90-Day Adoption Timeline */}
      <section className="grid gap-4 lg:grid-cols-12">
        <div className="card-industrial space-y-3 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
              {lang === "ar" ? "استشارات أصحاب المصلحة المحليين في الإمارات" : "Genuine UAE Stakeholder Consultations"}
            </h2>
            <span className="rounded-full bg-sand-200 px-2.5 py-0.5 text-[10px] font-semibold text-graphite-700 dark:bg-graphite-800 dark:text-sand-300">
              {lang === "ar" ? "موافقة خطية على النشر" : "Written Publication Consent"}
            </span>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <article className="rounded-xl border border-sand-300 bg-sand-50/80 p-3.5 dark:border-graphite-700 dark:bg-graphite-800/70">
              <div className="text-xs font-bold text-forest-900 dark:text-sand-50">
                TN-001 — Abdullah bin Khalid
              </div>
              <div className="text-[11px] font-medium text-emerald-800 dark:text-emerald-300">
                {lang === "ar" ? "مزارع في أبوظبي (~8 سنوات، إفادة ذاتية)" : "Abu Dhabi Farmer (~8 yrs, self-reported)"}
              </div>
              <p className="mt-2 text-xs leading-relaxed text-graphite-700 dark:text-sand-300">
                {lang === "ar"
                  ? "أكّد على أهمية وضوح إدارة الري، ورؤية بيانات التربة والمياه، وبساطة الاستخدام اليومي للعمليات الزراعية المحلية."
                  : "Highlighted practical irrigation management, soil and water visibility, and everyday simplicity for local farm operations."}
              </p>
            </article>
            <article className="rounded-xl border border-sand-300 bg-sand-50/80 p-3.5 dark:border-graphite-700 dark:bg-graphite-800/70">
              <div className="text-xs font-bold text-forest-900 dark:text-sand-50">
                TN-002 — Ubaid ur Rahman
              </div>
              <div className="text-[11px] font-medium text-emerald-800 dark:text-emerald-300">
                {lang === "ar" ? "منتج ومشغّل سوق في الظفرة / ليوا (~7 سنوات، إفادة ذاتية)" : "Al Dhafra / Liwa Producer & Market Operator (~7 yrs, self-reported)"}
              </div>
              <p className="mt-2 text-xs leading-relaxed text-graphite-700 dark:text-sand-300">
                {lang === "ar"
                  ? "أشار إلى قيمة توحيد بيانات المزرعة، ووضوح الدعم التشغيلي للقرارات في البيوت المحمية والحقول المفتوحة."
                  : "Highlighted consolidated farm data, operational clarity, and structured decision support across greenhouse and open-field workflows."}
              </p>
            </article>
          </div>
          <p className="text-[11px] text-graphite-600 dark:text-sand-400">
            {lang === "ar"
              ? "ملاحظة: آراء نوعية مسجّلة بموافقة خطية للنشر — لا تُمثّل اتفاقيات تجارية أو شراكات رسمية."
              : "Qualitative written consultations with explicit publication consent — no formal commercial partnerships or MOUs claimed."}
          </p>
        </div>

        <div className="card-industrial space-y-3 lg:col-span-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
              {lang === "ar" ? "خارطة التجربة الميدانية (30 / 60 / 90 يوماً)" : "30 / 60 / 90-Day Pilot Roadmap"}
            </h2>
            <span className="font-mono text-[11px] font-bold text-emerald-800 dark:text-emerald-300">
              {lang === "ar" ? "طقم تقديري ~155 درهم" : "Est. Starter Kit ~155 AED"}
            </span>
          </div>
          <ol className="space-y-2 text-xs">
            <li className="rounded-xl border border-sand-200 bg-sand-50/70 p-2.5 dark:border-graphite-700 dark:bg-graphite-800/60">
              <div className="font-bold text-forest-900 dark:text-sand-50">
                {lang === "ar" ? "الأيام 1–30: المعايرة والوضع الظلي" : "Days 1–30: Calibration & Shadow Mode"}
              </div>
              <div className="mt-0.5 text-[11px] text-graphite-700 dark:text-sand-300">
                {lang === "ar"
                  ? "معايرة ثنائية لتربة الظفرة، اختبار استمرارية 30–60 دقيقة، وتسجيل استهلاك المياه دون تشغيل آلي."
                  : "Two-point local soil calibration, 30–60 min COM6 soak test, and shadow-mode logging with human-only decisions."}
              </div>
            </li>
            <li className="rounded-xl border border-sand-200 bg-sand-50/70 p-2.5 dark:border-graphite-700 dark:bg-graphite-800/60">
              <div className="font-bold text-forest-900 dark:text-sand-50">
                {lang === "ar" ? "الأيام 31–60: تجربة مقارنة مقاسة بالمليلتر" : "Days 31–60: Paired Measured mL Trial"}
              </div>
              <div className="mt-0.5 text-[11px] text-graphite-700 dark:text-sand-300">
                {lang === "ar"
                  ? "مقارنة جدول الري التقليدي مع خطط TerraNexus المعتمدة بشرياً وقياس الاستهلاك الفعلي."
                  : "Compare fixed baseline vs. human-approved TerraNexus schedules with measured physical mL/L tracking."}
              </div>
            </li>
            <li className="rounded-xl border border-sand-200 bg-sand-50/70 p-2.5 dark:border-graphite-700 dark:bg-graphite-800/60">
              <div className="font-bold text-forest-900 dark:text-sand-50">
                {lang === "ar" ? "الأيام 61–90: توسيع المناطق وتقارير المزارع" : "Days 61–90: Multi-Zone Pilot & Expansion"}
              </div>
              <div className="mt-0.5 text-[11px] text-graphite-700 dark:text-sand-300">
                {lang === "ar"
                  ? "تقييم العائد المائي والاقتصادي الموثّق وتوسيع الاستخدام عبر مناطق إضافية."
                  : "Review measured water/cost impact and evaluate multi-zone deployment using estimated ~155 AED sensor kits."}
              </div>
            </li>
          </ol>
        </div>
      </section>

      {/* Mission History */}
      <section className="card-industrial">
        <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
          {t("recentMissions")}
        </h2>
        <div className="mt-3 divide-y divide-sand-200 dark:divide-graphite-800" data-testid="mission-history-list">
          {data.recent_events.length === 0 ? (
            <p className="py-3 text-xs text-graphite-700 dark:text-sand-400">
              {lang === "ar" ? "لا توجد أحداث مسجلة بعد." : "No mission events logged yet."}
            </p>
          ) : (
            data.recent_events.map((ev: any) => (
              <div key={ev.event_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                      ev.severity === "CRITICAL"
                        ? "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300"
                        : ev.severity === "WARNING"
                        ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                        : "bg-forest-100 text-forest-800 dark:bg-forest-900 dark:text-emerald-300"
                    }`}
                  >
                    {ev.event_type}
                  </span>
                  <span className="font-medium text-graphite-900 dark:text-sand-100">
                    {lang === "ar" ? ev.message_ar : ev.message_en}
                  </span>
                </div>
                <span className="font-mono text-[11px] text-graphite-700 dark:text-sand-400">
                  {new Date(ev.timestamp).toLocaleTimeString()}
                </span>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
