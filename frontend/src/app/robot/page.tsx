"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Camera,
  FlaskConical,
  OctagonAlert,
  RotateCcw,
  Square,
  Wrench,
} from "lucide-react";
import { apiFetch, fmtVal } from "@/lib/api";
import { useApp } from "@/components/AppContext";
import { TerraScoutLegacyWizard } from "@/components/TerraScoutLegacyWizard";

export default function RobotControlPage() {
  const {
    lang,
    t,
    uiMode,
    operatingMode,
    switchOperatingMode,
    emergencyStop,
    triggerEstop,
    resetEstop,
    refreshGlobalStatus,
  } = useApp();
  const [statusData, setStatusData] = useState<any>(null);
  const [telemetry, setTelemetry] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [zones, setZones] = useState<any[]>([]);
  const [speed, setSpeed] = useState<number>(0.5);
  const [camTick, setCamTick] = useState<number>(Date.now());
  const [lastAck, setLastAck] = useState<any>(null);
  const [showLegacyWizard, setShowLegacyWizard] = useState<boolean>(false);
  const driveTimer = useRef<NodeJS.Timeout | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [st, tel, hist, zs] = await Promise.all([
        apiFetch("/api/robot/status"),
        apiFetch("/api/robot/telemetry/latest?poll=true"),
        apiFetch("/api/robot/commands/history?limit=15"),
        apiFetch("/api/zones"),
      ]);
      setStatusData(st);
      setTelemetry(tel.telemetry);
      setHistory(hist);
      setZones(zs);
      if (st.diagnostics?.speed) setSpeed(st.diagnostics.speed);
    } catch {
      // handled globally
    }
  }, []);

  useEffect(() => {
    loadAll();
    const id = setInterval(loadAll, 5000);
    return () => clearInterval(id);
  }, [loadAll, operatingMode]);

  const sendCommand = async (action: string, parameters: Record<string, any> = {}) => {
    try {
      const ack = await apiFetch("/api/robot/commands", {
        method: "POST",
        body: JSON.stringify({ action, parameters }),
      });
      setLastAck(ack);
      setCamTick(Date.now());
      await loadAll();
      await refreshGlobalStatus();
    } catch (e: any) {
      setLastAck({ status: "FAILED", message: e.message });
    }
  };

  // Hold-to-drive with automatic STOP on release
  const startDrive = (direction: string) => {
    sendCommand("MOVE", { direction, speed });
    if (driveTimer.current) clearInterval(driveTimer.current);
    driveTimer.current = setInterval(() => {
      sendCommand("MOVE", { direction, speed });
    }, 800);
  };

  const stopDrive = () => {
    if (driveTimer.current) {
      clearInterval(driveTimer.current);
      driveTimer.current = null;
      sendCommand("STOP", {});
    }
  };

  const toggleFault = async (key: string, value: boolean) => {
    await apiFetch("/api/robot/simulator/faults", {
      method: "POST",
      body: JSON.stringify({ [key]: value }),
    });
    await loadAll();
    await refreshGlobalStatus();
  };

  const navigateZone = async (zoneId: string) => {
    try {
      await apiFetch("/api/robot/navigate", {
        method: "POST",
        body: JSON.stringify({ zone_id: zoneId }),
      });
      setCamTick(Date.now());
      await loadAll();
    } catch (e: any) {
      setLastAck({ status: "REJECTED", message: e.message });
    }
  };

  const faults = statusData?.diagnostics?.faults || {};

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {t("navRobot")} — TerraScout X1
          </h1>
          <p className="text-xs text-graphite-700 dark:text-sand-300">
            {operatingMode === "simulation" ? t("simulatedBadge") : t("physicalBadge")} •{" "}
            {statusData?.status?.connected ? t("connected") : t("offline")}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => switchOperatingMode("simulation")}
            className={`rounded-xl px-3.5 py-2 text-xs font-bold ${
              operatingMode === "simulation"
                ? "bg-amber-600 text-white"
                : "border border-sand-300 bg-white dark:border-graphite-700 dark:bg-graphite-800"
            }`}
          >
            {t("simulationMode")}
          </button>
          <button
            onClick={() => switchOperatingMode("physical")}
            className={`rounded-xl px-3.5 py-2 text-xs font-bold ${
              operatingMode === "physical"
                ? "bg-emerald-700 text-white"
                : "border border-sand-300 bg-white dark:border-graphite-700 dark:bg-graphite-800"
            }`}
          >
            {t("physicalMode")}
          </button>
        </div>
      </div>

      {lastAck && (
        <div
          data-testid="robot-last-ack"
          className={`rounded-xl border px-4 py-2.5 text-xs font-semibold ${
            lastAck.status === "COMPLETED" || lastAck.status === "ACCEPTED"
              ? "border-emerald-300 bg-emerald-50 text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200"
              : "border-red-300 bg-red-50 text-red-950 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200"
          }`}
        >
          [{lastAck.status}] {lastAck.message} {lastAck.error_code ? `(${lastAck.error_code})` : ""}
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Drive & Safety Panel */}
        <section className="card-industrial space-y-4 lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
              {t("holdToDrive")}
            </h2>
            <span className="font-mono text-xs text-graphite-700 dark:text-sand-300">
              x={fmtVal(telemetry?.local_x_m, "m")} y={fmtVal(telemetry?.local_y_m, "m")}
            </span>
          </div>

          {/* Touch-Friendly D-Pad */}
          <div className="mx-auto grid w-56 grid-cols-3 gap-2 select-none">
            <div />
            <button
              onPointerDown={() => startDrive("forward")}
              onPointerUp={stopDrive}
              onPointerLeave={stopDrive}
              onPointerCancel={stopDrive}
              data-testid="drive-forward-btn"
              className="flex h-16 flex-col items-center justify-center rounded-2xl bg-forest-800 text-sand-50 shadow active:scale-95 hover:bg-forest-700"
            >
              <ArrowUp className="h-6 w-6" />
              <span className="text-[10px] font-bold">{t("forward")}</span>
            </button>
            <div />

            <button
              onPointerDown={() => startDrive("left")}
              onPointerUp={stopDrive}
              onPointerLeave={stopDrive}
              onPointerCancel={stopDrive}
              data-testid="drive-left-btn"
              className="flex h-16 flex-col items-center justify-center rounded-2xl bg-forest-800 text-sand-50 shadow active:scale-95 hover:bg-forest-700"
            >
              <ArrowLeft className="h-6 w-6" />
              <span className="text-[10px] font-bold">{t("left")}</span>
            </button>

            <button
              onClick={() => sendCommand("STOP", {})}
              data-testid="drive-stop-btn"
              className="flex h-16 flex-col items-center justify-center rounded-2xl border-2 border-graphite-700 bg-sand-200 text-graphite-900 font-extrabold active:scale-95 dark:bg-graphite-800 dark:text-sand-100"
            >
              <Square className="h-5 w-5" />
              <span className="text-[10px]">{t("stop")}</span>
            </button>

            <button
              onPointerDown={() => startDrive("right")}
              onPointerUp={stopDrive}
              onPointerLeave={stopDrive}
              onPointerCancel={stopDrive}
              data-testid="drive-right-btn"
              className="flex h-16 flex-col items-center justify-center rounded-2xl bg-forest-800 text-sand-50 shadow active:scale-95 hover:bg-forest-700"
            >
              <ArrowRight className="h-6 w-6" />
              <span className="text-[10px] font-bold">{t("right")}</span>
            </button>

            <div />
            <button
              onPointerDown={() => startDrive("reverse")}
              onPointerUp={stopDrive}
              onPointerLeave={stopDrive}
              onPointerCancel={stopDrive}
              data-testid="drive-reverse-btn"
              className="flex h-16 flex-col items-center justify-center rounded-2xl bg-forest-800 text-sand-50 shadow active:scale-95 hover:bg-forest-700"
            >
              <ArrowDown className="h-6 w-6" />
              <span className="text-[10px] font-bold">{t("reverse")}</span>
            </button>
            <div />
          </div>

          {/* Speed Slider */}
          <div>
            <div className="flex justify-between text-xs font-semibold">
              <span>{t("speedLimit")}</span>
              <span className="font-mono">{Math.round(speed * 100)}% (max 85%)</span>
            </div>
            <input
              type="range"
              min={0.1}
              max={0.85}
              step={0.05}
              value={speed}
              onChange={(e) => setSpeed(parseFloat(e.target.value))}
              onMouseUp={() => sendCommand("SET_SPEED", { speed })}
              onTouchEnd={() => sendCommand("SET_SPEED", { speed })}
              className="mt-1.5 w-full accent-forest-800"
            />
          </div>

          {/* Sampling & E-STOP */}
          <div className="grid grid-cols-2 gap-2.5">
            <button
              onClick={() => sendCommand("SAMPLE_SOIL", {})}
              data-testid="robot-sample-btn"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-amber-600 px-3 py-3 text-xs font-bold text-white hover:bg-amber-700"
            >
              <FlaskConical className="h-4 w-4" />
              {t("collectSample")}
            </button>

            {emergencyStop ? (
              <button
                onClick={resetEstop}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-amber-700 px-3 py-3 text-xs font-extrabold text-white hover:bg-amber-800"
              >
                <RotateCcw className="h-4 w-4" />
                {t("resetEstop")}
              </button>
            ) : (
              <button
                onClick={triggerEstop}
                data-testid="robot-estop-btn"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-red-600 px-3 py-3 text-xs font-extrabold text-white hover:bg-red-700"
              >
                <OctagonAlert className="h-4 w-4" />
                {t("estopButton")}
              </button>
            )}
          </div>

          {/* Quick Zone Navigation (Simulation) */}
          {operatingMode === "simulation" && (
            <div className="border-t border-sand-200 pt-3 dark:border-graphite-800">
              <div className="mb-2 text-xs font-bold text-graphite-700 dark:text-sand-300">
                {lang === "ar" ? "الانتقال السريع إلى منطقة (محاكاة)" : "Quick Navigate to Zone (Simulation)"}
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                {zones.map((z) => (
                  <button
                    key={z.id}
                    onClick={() => navigateZone(z.id)}
                    className="rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 text-left text-xs font-semibold hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800"
                  >
                    {z.id.toUpperCase()} • {lang === "ar" ? z.crop_name_ar : z.crop_type.replace("_", " ")}
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* Live Camera & Diagnostics */}
        <section className="space-y-4 lg:col-span-7">
          <div className="card-industrial">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-forest-900 dark:text-sand-50">
                <Camera className="h-4 w-4" />
                <span>{t("liveCamera")}</span>
              </div>
              <button
                onClick={() => setCamTick(Date.now())}
                className="rounded-lg border border-sand-300 px-2.5 py-1 text-xs font-semibold hover:bg-sand-200 dark:border-graphite-700 dark:hover:bg-graphite-800"
              >
                {lang === "ar" ? "تحديث الصورة" : "Refresh Frame"}
              </button>
            </div>
            {statusData?.status?.connected ? (
              <img
                src={`/api/robot/camera/snapshot?t=${camTick}`}
                alt="TerraScout X1 live optic"
                className="h-60 w-full rounded-xl border border-sand-300 object-cover dark:border-graphite-700"
              />
            ) : (
              <div className="flex h-60 items-center justify-center rounded-xl border border-dashed border-sand-300 bg-sand-50 text-sm text-graphite-700 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-300">
                {t("offline")} — {t("noFallbackNotice")}
              </div>
            )}

            <div className="mt-3 grid grid-cols-3 gap-2 font-mono text-xs">
              <div className="rounded-xl bg-sand-50 p-2.5 dark:bg-graphite-800">
                <div className="text-[10px] text-graphite-700 dark:text-sand-400">BATTERY</div>
                <div className="font-bold">
                  {fmtVal(telemetry?.battery_percent, "%")} ({fmtVal(telemetry?.battery_voltage, "V")})
                </div>
              </div>
              <div className="rounded-xl bg-sand-50 p-2.5 dark:bg-graphite-800">
                <div className="text-[10px] text-graphite-700 dark:text-sand-400">OBSTACLE</div>
                <div
                  className={`font-bold ${
                    telemetry?.obstacle_distance_cm !== null && telemetry?.obstacle_distance_cm < 35
                      ? "text-red-600"
                      : ""
                  }`}
                >
                  {fmtVal(telemetry?.obstacle_distance_cm, " cm")}
                </div>
              </div>
              <div className="rounded-xl bg-sand-50 p-2.5 dark:bg-graphite-800">
                <div className="text-[10px] text-graphite-700 dark:text-sand-400">QUALITY</div>
                <div className="font-bold">{telemetry?.sensor_quality ?? "UNAVAILABLE"}</div>
              </div>
            </div>
          </div>

          {/* Simulator Fault Injection (Expert Mode or Simulation Testing) */}
          {operatingMode === "simulation" && (
            <div className="card-industrial">
              <div className="flex items-center gap-2 text-sm font-bold text-forest-900 dark:text-sand-50">
                <Wrench className="h-4 w-4" />
                <span>
                  {lang === "ar"
                    ? "اختبار أعطال المحاكي (السلامة)"
                    : "Simulator Fault Injection (Safety & Resilience Testing)"}
                </span>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
                {[
                  ["obstacle", "Obstacle (18 cm)"],
                  ["sensor_failure", "Sensor Fault (null)"],
                  ["network_disconnected", "Network Drop"],
                  ["optional_ph_installed", "Optional pH Probe"],
                ].map(([key, label]) => {
                  const active = Boolean(faults[key]);
                  return (
                    <button
                      key={key}
                      onClick={() => toggleFault(key, !active)}
                      className={`rounded-xl border px-2.5 py-2 text-xs font-bold transition ${
                        active
                          ? "border-red-500 bg-red-600 text-white"
                          : "border-sand-300 bg-sand-50 text-graphite-800 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-200"
                      }`}
                    >
                      {label}: {active ? "ON" : "OFF"}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </section>
      </div>

      {/* Command Audit & Ack History */}
      <section className="card-industrial">
        <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
          {lang === "ar" ? "سجل الأوامر والتأكيدات" : "Command Audit & Acknowledgement Log"}
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-sand-200 text-graphite-700 dark:border-graphite-800 dark:text-sand-400">
                <th className="py-2 pe-3">Action</th>
                <th className="py-2 pe-3">Mode</th>
                <th className="py-2 pe-3">Status</th>
                <th className="py-2 pe-3">Message</th>
                <th className="py-2">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-sand-200 dark:divide-graphite-800">
              {history.map((c) => (
                <tr key={c.command_id}>
                  <td className="py-2 pe-3 font-mono font-bold">{c.action}</td>
                  <td className="py-2 pe-3">{c.operating_mode}</td>
                  <td className="py-2 pe-3 font-mono font-bold">{c.ack_status}</td>
                  <td className="py-2 pe-3">{c.ack_message}</td>
                  <td className="py-2 font-mono">{new Date(c.issued_at).toLocaleTimeString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Preserved Legacy TerraScout X1 Hardware Integration Wizard */}
      <section className="card-industrial space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
              {lang === "ar"
                ? "معالج عتاد TerraScout X1 (ESP32 / المحركات / السيرفو / المضخة / الكاميرا)"
                : "TerraScout X1 Hardware Bring-Up Wizard (ESP32 / Motors / Servos / Pump / Camera)"}
            </h2>
            <p className="text-xs text-graphite-600 dark:text-sand-400">
              {lang === "ar"
                ? "محفوظ للاستخدام المستقبلي عند تجميع الروبوت المتحرك — غير مطلوب لنواة TerraNode UNO الثابتة."
                : "Preserved for future mobile rover assembly — not required for the stationary TerraNode UNO working core."}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowLegacyWizard((v) => !v)}
            className="rounded-xl border border-sand-300 bg-sand-50 px-3 py-1.5 text-xs font-bold hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800"
          >
            {showLegacyWizard
              ? lang === "ar"
                ? "إخفاء المعالج"
                : "Hide Rover Wizard"
              : lang === "ar"
              ? "فتح معالج عتاد TerraScout X1"
              : "Open TerraScout X1 Wizard"}
          </button>
        </div>
        {showLegacyWizard && <TerraScoutLegacyWizard />}
      </section>
    </div>
  );
}
