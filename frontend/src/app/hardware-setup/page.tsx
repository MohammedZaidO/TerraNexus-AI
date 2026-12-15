"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Activity, Bot, CheckCircle2, Cpu, History, RefreshCw, ShieldCheck, Usb, WifiOff } from "lucide-react";
import { useApp } from "@/components/AppContext";
import { UnoHardwarePanel } from "@/components/UnoHardwarePanel";
import { CalibrationExperimentWizard } from "@/components/CalibrationExperimentWizard";
import { apiFetch } from "@/lib/api";

export default function HardwareSetupPage() {
  const { lang, unoStatus, refreshGlobalStatus } = useApp();
  const [replayBusy, setReplayBusy] = useState(false);
  const connected = Boolean(unoStatus?.connected);
  const isReplay = Boolean(unoStatus?.is_replay);
  const fresh = connected && !unoStatus?.is_stale;
  const cal = unoStatus?.calibration;

  async function toggleReplay() {
    setReplayBusy(true);
    try {
      await apiFetch(isReplay ? "/api/serial/replay/clear" : "/api/serial/replay/load", {
        method: "POST",
      });
      await refreshGlobalStatus();
    } catch {
      // ignore
    } finally {
      setReplayBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      {/* Page Title */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {lang === "ar"
              ? "إعداد والتحقق من عتاد TerraNode UNO (النواة الثابتة)"
              : "TerraNode UNO Hardware Setup & Verification"}
          </h1>
          <p className="text-xs text-graphite-700 dark:text-sand-300">
            {lang === "ar"
              ? "اتصال USB مباشر مع Arduino Uno عبر PySerial (115200 baud) ومعايرة رطوبة التربة النسبية — بدون ESP32 أو Bluetooth أو MQTT."
              : "Direct USB serial telemetry from Arduino Uno via PySerial (115200 baud) and two-point relative soil calibration — no ESP32, Bluetooth, or MQTT required."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            data-testid="toggle-com6-replay-btn"
            disabled={replayBusy}
            onClick={toggleReplay}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold shadow-sm transition ${
              isReplay
                ? "bg-indigo-700 text-white hover:bg-indigo-800"
                : "border border-indigo-400 bg-indigo-50 text-indigo-900 hover:bg-indigo-100 dark:border-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-200"
            }`}
          >
            <History className="h-3.5 w-3.5" />
            {isReplay ? "Exit Recorded COM6 Replay" : "Load Recorded COM6 Evidence"}
          </button>
          <button
            type="button"
            onClick={refreshGlobalStatus}
            className="inline-flex items-center gap-1.5 rounded-xl border border-sand-300 bg-white px-3 py-2 text-xs font-semibold hover:bg-sand-100 dark:border-graphite-700 dark:bg-graphite-900"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            {lang === "ar" ? "تحديث الحالة" : "Refresh Status"}
          </button>
        </div>
      </div>

      {/* Prominent Hardware Verification Panel */}
      <section
        data-testid="hardware-verification-panel"
        className={`rounded-2xl border-2 p-5 shadow-sm ${
          fresh
            ? "border-emerald-500/70 bg-emerald-50/70 dark:border-emerald-700 dark:bg-emerald-950/30"
            : isReplay
            ? "border-indigo-500/80 bg-indigo-50/70 dark:border-indigo-700 dark:bg-indigo-950/30"
            : connected
            ? "border-amber-500/70 bg-amber-50/70 dark:border-amber-700 dark:bg-amber-950/30"
            : "border-sand-300 bg-white dark:border-graphite-700 dark:bg-graphite-900"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            {fresh ? (
              <CheckCircle2 className="h-5 w-5 text-emerald-700 dark:text-emerald-400" />
            ) : isReplay ? (
              <History className="h-5 w-5 text-indigo-700 dark:text-indigo-400" />
            ) : connected ? (
              <Activity className="h-5 w-5 text-amber-700 dark:text-amber-400" />
            ) : (
              <WifiOff className="h-5 w-5 text-graphite-500" />
            )}
            <h2 className="text-base font-extrabold text-forest-900 dark:text-sand-50">
              {isReplay
                ? "RECORDED PHYSICAL HARDWARE SESSION — COM6"
                : lang === "ar"
                ? "لوحة التحقق المباشر من العتاد"
                : "Live Physical Hardware Verification"}
            </h2>
          </div>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-extrabold ${
              fresh
                ? "bg-emerald-700 text-white"
                : isReplay
                ? "bg-indigo-700 text-white"
                : connected
                ? "bg-amber-600 text-white"
                : "bg-sand-200 text-graphite-800 dark:bg-graphite-800 dark:text-sand-300"
            }`}
          >
            <Usb className="h-3.5 w-3.5" />
            {fresh
              ? `VERIFIED LIVE • ${unoStatus?.port}`
              : isReplay
              ? "RECORDED PHYSICAL SESSION • COM6 (REPLAY)"
              : connected
              ? `CONNECTED (STALE) • ${unoStatus?.port}`
              : "AWAITING USB CONNECTION"}
          </span>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <div className="rounded-xl bg-white/90 p-3 dark:bg-graphite-900/80">
            <div className="flex items-center gap-1 text-[10px] font-bold uppercase text-graphite-500">
              <Cpu className="h-3 w-3" /> Device ID
            </div>
            <div className="mt-1 truncate font-mono text-xs font-extrabold text-forest-900 dark:text-sand-50">
              {unoStatus?.device_id || "terranode-uno-01"}
            </div>
          </div>
          <div className="rounded-xl bg-white/90 p-3 dark:bg-graphite-900/80">
            <div className="text-[10px] font-bold uppercase text-graphite-500">COM Port / Baud</div>
            <div className="mt-1 font-mono text-xs font-extrabold text-forest-900 dark:text-sand-50">
              {unoStatus?.port ? `${unoStatus.port} @ ${unoStatus.baudrate || 115200}` : "Not Connected"}
            </div>
          </div>
          <div className="rounded-xl bg-white/90 p-3 dark:bg-graphite-900/80">
            <div className="text-[10px] font-bold uppercase text-graphite-500">Freshness</div>
            <div className="mt-1 font-mono text-sm font-extrabold text-forest-900 dark:text-sand-50">
              {unoStatus?.freshness_seconds != null ? `${unoStatus.freshness_seconds} s` : "—"}
            </div>
          </div>
          <div className="rounded-xl bg-white/90 p-3 dark:bg-graphite-900/80">
            <div className="text-[10px] font-bold uppercase text-graphite-500">Packets / Dups</div>
            <div className="mt-1 font-mono text-sm font-extrabold text-forest-900 dark:text-sand-50">
              {unoStatus?.total_readings ?? 0} / {unoStatus?.duplicate_packets ?? 0}
            </div>
          </div>
          <div className="rounded-xl bg-white/90 p-3 dark:bg-graphite-900/80">
            <div className="text-[10px] font-bold uppercase text-graphite-500">Parse Err / Reconn</div>
            <div className="mt-1 font-mono text-sm font-extrabold text-forest-900 dark:text-sand-50">
              {unoStatus?.parse_errors ?? 0} / {unoStatus?.reconnect_attempts ?? 0}
            </div>
          </div>
          <div className="rounded-xl bg-white/90 p-3 dark:bg-graphite-900/80">
            <div className="flex items-center gap-1 text-[10px] font-bold uppercase text-graphite-500">
              <ShieldCheck className="h-3 w-3" /> Calibration
            </div>
            <div className="mt-1 font-mono text-xs font-extrabold text-forest-900 dark:text-sand-50">
              {cal?.calibrated ? `OK (${cal.dry_raw} → ${cal.wet_raw})` : "UNCALIBRATED"}
            </div>
          </div>
        </div>
      </section>

      {/* Working Core: Arduino Uno USB Serial Gateway, Soil Calibration & Raw Serial Diagnostics */}
      <UnoHardwarePanel />

      {/* Guided Windows Physical Calibration & 30-60 Minute Reliability Experiment Wizard */}
      <CalibrationExperimentWizard />

      {/* Clean Pointer to Preserved Future Robotics Module */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sand-300 bg-sand-50 px-4 py-3 text-xs dark:border-graphite-800 dark:bg-graphite-900">
        <div className="flex items-center gap-2 text-graphite-700 dark:text-sand-300">
          <Bot className="h-4 w-4 text-forest-700 dark:text-emerald-400" />
          <span>
            {lang === "ar"
              ? "معالج عتاد الروبوت TerraScout X1 (ESP32، المحركات، السيرفو، المضخة، ESP32-CAM) محفوظ كوحدة مستقبلية اختيارية."
              : "Legacy TerraScout X1 rover controls (ESP32 pairing, motors, servos, pump, ESP32-CAM) are preserved in the optional Future Robotics module."}
          </span>
        </div>
        <Link
          href="/robot"
          className="rounded-lg border border-forest-600 px-3 py-1.5 font-bold text-forest-800 hover:bg-forest-50 dark:border-emerald-700 dark:text-emerald-300 dark:hover:bg-graphite-800"
        >
          {lang === "ar" ? "فتح وحدة TerraScout المستقبلية" : "Open TerraScout Robotics (Future)"}
        </Link>
      </div>
    </div>
  );
}
