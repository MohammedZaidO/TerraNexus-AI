"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Download,
  Play,
  ShieldCheck,
  Sliders,
  Square,
  Wrench,
} from "lucide-react";
import { apiFetch, getApiBase } from "@/lib/api";
import { useApp } from "@/components/AppContext";

export function CalibrationExperimentWizard() {
  const { unoStatus, refreshGlobalStatus } = useApp();
  const [dryAdc, setDryAdc] = useState<string>("");
  const [wetAdc, setWetAdc] = useState<string>("");
  const [calResult, setCalResult] = useState<string | null>(null);
  const [eepromCheck, setEepromCheck] = useState<any>(null);
  const [recStatus, setRecStatus] = useState<any>(null);
  const [recLabel, setRecLabel] = useState("COM6 Physical Reliability Test");
  const [recDuration, setRecDuration] = useState(30);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const latest = unoStatus?.latest_reading;
  const liveRaw = latest?.soil_moisture_raw;
  const liveMedian = latest?.soil_moisture_raw_median ?? liveRaw;

  const refreshRec = async () => {
    try {
      const r = await apiFetch("/api/serial/recording/status");
      setRecStatus(r);
    } catch {
      // ignore initial poll
    }
  };

  useEffect(() => {
    refreshRec();
    const id = setInterval(refreshRec, 3000);
    return () => clearInterval(id);
  }, []);

  const captureDry = () => {
    if (liveMedian == null) {
      setErr("Connect COM6 first so a live soil ADC value is available.");
      return;
    }
    setErr(null);
    setDryAdc(String(liveMedian));
  };

  const captureWet = () => {
    if (liveMedian == null) {
      setErr("Connect COM6 first so a live soil ADC value is available.");
      return;
    }
    setErr(null);
    setWetAdc(String(liveMedian));
  };

  const saveTwoPoint = async () => {
    setErr(null);
    setCalResult(null);
    const d = Number(dryAdc);
    const w = Number(wetAdc);
    if (!Number.isFinite(d) || !Number.isFinite(w) || d === w) {
      setErr("Enter distinct Dry and Moist ADC integers (0–1023) before saving.");
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch("/api/serial/calibrate", {
        method: "POST",
        body: JSON.stringify({ dry_raw: Math.round(d), wet_raw: Math.round(w), send_to_uno: true }),
      });
      setCalResult(
        `Saved 2-point relative moisture calibration (DRY=${res.dry_raw}, WET=${res.wet_raw}, sent_to_uno_eeprom=${res.sent_to_uno_eeprom}). Relative % is NOT volumetric water content (VWC).`
      );
      await refreshGlobalStatus();
    } catch (e: any) {
      setErr(e?.message || "Calibration save failed");
    } finally {
      setBusy(false);
    }
  };

  const verifyEeprom = async () => {
    setErr(null);
    setBusy(true);
    try {
      const res = await apiFetch("/api/serial/calibration/verify-eeprom", { method: "POST" });
      setEepromCheck(res);
    } catch (e: any) {
      setErr(e?.message || "EEPROM verification failed");
    } finally {
      setBusy(false);
    }
  };

  const startRecording = async (mins: number) => {
    setErr(null);
    setBusy(true);
    try {
      const res = await apiFetch("/api/serial/recording/start", {
        method: "POST",
        body: JSON.stringify({ label: recLabel, duration_minutes: mins }),
      });
      setRecStatus(res);
      await refreshGlobalStatus();
    } catch (e: any) {
      setErr(e?.message || "Could not start reliability recording");
    } finally {
      setBusy(false);
    }
  };

  const stopRecording = async () => {
    setBusy(true);
    try {
      const res = await apiFetch("/api/serial/recording/stop", { method: "POST" });
      setRecStatus(res);
      await refreshGlobalStatus();
    } catch (e: any) {
      setErr(e?.message || "Could not stop reliability recording");
    } finally {
      setBusy(false);
    }
  };

  const downloadExport = async (fmt: "csv" | "json") => {
    setErr(null);
    try {
      if (fmt === "json") {
        const data = await apiFetch("/api/serial/recording/export?format=json");
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "terranode_reliability_evidence.json";
        a.click();
        URL.revokeObjectURL(url);
      } else {
        const res = await fetch(`${getApiBase()}/api/serial/recording/export?format=csv`, {
          credentials: "include",
        });
        const text = await res.text();
        const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "terranode_reliability_evidence.csv";
        a.click();
        URL.revokeObjectURL(url);
      }
    } catch (e: any) {
      setErr(e?.message || `Export ${fmt.toUpperCase()} failed`);
    }
  };

  return (
    <section
      id="wizard"
      className="rounded-2xl border-2 border-forest-600/40 bg-white p-5 shadow-sm dark:border-emerald-800 dark:bg-graphite-900"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Wrench className="h-5 w-5 text-forest-700 dark:text-emerald-400" />
          <div>
            <h2 className="text-lg font-extrabold text-forest-900 dark:text-sand-50">
              Windows Physical Calibration & 30–60 Min Reliability Wizard
            </h2>
            <p className="text-xs text-graphite-600 dark:text-sand-400">
              Step-by-step physical bench workflow — zero terminal commands required. Never fabricates readings.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 text-[11px] font-mono">
          <span className="rounded-md bg-sand-100 px-2 py-1 dark:bg-graphite-800">
            Loss: <b>{unoStatus?.packet_loss_percent ?? 0}%</b> ({unoStatus?.missed_packets ?? 0} missed)
          </span>
          <span className="rounded-md bg-sand-100 px-2 py-1 dark:bg-graphite-800">
            Jitter: <b>{unoStatus?.jitter_ms != null ? `${unoStatus.jitter_ms} ms` : "—"}</b>
          </span>
          <span className="rounded-md bg-sand-100 px-2 py-1 dark:bg-graphite-800">
            Median ADC: <b>{liveMedian ?? "—"}</b> (Raw: {liveRaw ?? "—"})
          </span>
        </div>
      </div>

      {unoStatus?.potential_sensor_fault && (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-400 bg-amber-50 p-3 text-xs text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{unoStatus.potential_fault_reason}</span>
        </div>
      )}

      {err && (
        <div className="mt-3 rounded-xl border border-red-300 bg-red-50 px-3 py-2 text-xs font-medium text-red-900 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200">
          {err}
        </div>
      )}

      {/* Steps 1-3: Guided 2-Point Calibration */}
      <div className="mt-4 grid grid-cols-1 gap-3 lg:grid-cols-3">
        <div className="rounded-xl border border-sand-200 bg-sand-50/70 p-3.5 dark:border-graphite-700 dark:bg-graphite-800/50">
          <div className="flex items-center gap-1.5 text-xs font-extrabold text-forest-900 dark:text-sand-50">
            <Sliders className="h-3.5 w-3.5" /> Step 1 — Dry Soil Reference
          </div>
          <p className="mt-1 text-[11px] text-graphite-600 dark:text-sand-400">
            Insert probe into air-dry demonstration soil, wait 10 s for median ADC to stabilize, then click Capture.
          </p>
          <div className="mt-2 flex gap-2">
            <input
              type="number"
              min={0}
              max={1023}
              value={dryAdc}
              onChange={(e) => setDryAdc(e.target.value)}
              placeholder="Dry ADC (e.g. 780)"
              className="w-full rounded-lg border border-sand-300 bg-white px-2.5 py-1.5 font-mono text-xs dark:border-graphite-600 dark:bg-graphite-900"
            />
            <button
              type="button"
              onClick={captureDry}
              className="shrink-0 rounded-lg bg-forest-700 px-2.5 py-1.5 text-xs font-bold text-white hover:bg-forest-800"
            >
              Capture Live
            </button>
          </div>
        </div>

        <div className="rounded-xl border border-sand-200 bg-sand-50/70 p-3.5 dark:border-graphite-700 dark:bg-graphite-800/50">
          <div className="flex items-center gap-1.5 text-xs font-extrabold text-forest-900 dark:text-sand-50">
            <Sliders className="h-3.5 w-3.5" /> Step 2 — Moist Soil Reference
          </div>
          <p className="mt-1 text-[11px] text-graphite-600 dark:text-sand-400">
            Insert probe into well-watered (drained) field-capacity soil, wait 10 s, capture ADC, and save to Uno EEPROM.
          </p>
          <div className="mt-2 flex gap-2">
            <input
              type="number"
              min={0}
              max={1023}
              value={wetAdc}
              onChange={(e) => setWetAdc(e.target.value)}
              placeholder="Moist ADC (e.g. 320)"
              className="w-full rounded-lg border border-sand-300 bg-white px-2.5 py-1.5 font-mono text-xs dark:border-graphite-600 dark:bg-graphite-900"
            />
            <button
              type="button"
              onClick={captureWet}
              className="shrink-0 rounded-lg bg-forest-700 px-2.5 py-1.5 text-xs font-bold text-white hover:bg-forest-800"
            >
              Capture Live
            </button>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={saveTwoPoint}
            className="mt-2 w-full rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-800 disabled:opacity-50"
          >
            Save 2-Point Calibration to Uno EEPROM & SQLite
          </button>
        </div>

        <div className="rounded-xl border border-sand-200 bg-sand-50/70 p-3.5 dark:border-graphite-700 dark:bg-graphite-800/50">
          <div className="flex items-center gap-1.5 text-xs font-extrabold text-forest-900 dark:text-sand-50">
            <ShieldCheck className="h-3.5 w-3.5" /> Step 3 — Verify EEPROM Persistence
          </div>
          <p className="mt-1 text-[11px] text-graphite-600 dark:text-sand-400">
            After saving, optionally unplug & replug USB (or reconnect COM6), then click Verify to send PING and inspect Uno EEPROM ACK.
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={verifyEeprom}
            className="mt-2 w-full rounded-lg border border-forest-700 bg-white px-3 py-1.5 text-xs font-bold text-forest-800 hover:bg-forest-50 dark:border-emerald-600 dark:bg-graphite-900 dark:text-emerald-300"
          >
            Verify Uno EEPROM via PING
          </button>
          {eepromCheck && (
            <div
              className={`mt-2 rounded-lg p-2 text-[11px] ${
                eepromCheck.verified
                  ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200"
                  : "bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200"
              }`}
            >
              <b>{eepromCheck.verified ? "VERIFIED" : "CHECK NEEDED"}:</b> {eepromCheck.note}
              {eepromCheck.uno_dry_raw != null && (
                <div className="mt-0.5 font-mono">
                  Uno EEPROM: DRY={eepromCheck.uno_dry_raw}, WET={eepromCheck.uno_wet_raw}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {calResult && (
        <div className="mt-3 flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{calResult}</span>
        </div>
      )}

      {/* Step 4: Automated 30-60 Minute Reliability Recording */}
      <div className="mt-4 rounded-xl border border-sand-300 bg-sand-50/70 p-4 dark:border-graphite-700 dark:bg-graphite-800/40">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-forest-700 dark:text-emerald-400" />
            <h3 className="text-sm font-extrabold text-forest-900 dark:text-sand-50">
              Step 4 — Automated 30–60 Minute Sensor Reliability Recorder
            </h3>
          </div>
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
              recStatus?.active
                ? "bg-emerald-600 text-white"
                : "bg-sand-200 text-graphite-800 dark:bg-graphite-700 dark:text-sand-200"
            }`}
          >
            {recStatus?.active ? "RECORDING LIVE" : "IDLE"}
          </span>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={recLabel}
            onChange={(e) => setRecLabel(e.target.value)}
            className="min-w-[200px] flex-1 rounded-lg border border-sand-300 bg-white px-2.5 py-1.5 text-xs dark:border-graphite-600 dark:bg-graphite-900"
            placeholder="Experiment label"
          />
          <select
            value={recDuration}
            onChange={(e) => setRecDuration(Number(e.target.value))}
            className="rounded-lg border border-sand-300 bg-white px-2.5 py-1.5 text-xs dark:border-graphite-600 dark:bg-graphite-900"
          >
            <option value={5}>5 min (Quick Check)</option>
            <option value={30}>30 min (Standard Soak)</option>
            <option value={60}>60 min (Extended Soak)</option>
          </select>
          {!recStatus?.active ? (
            <button
              type="button"
              disabled={busy}
              onClick={() => startRecording(recDuration)}
              className="flex items-center gap-1 rounded-lg bg-forest-700 px-3 py-1.5 text-xs font-bold text-white hover:bg-forest-800"
            >
              <Play className="h-3.5 w-3.5" /> Start Recording
            </button>
          ) : (
            <button
              type="button"
              disabled={busy}
              onClick={stopRecording}
              className="flex items-center gap-1 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-red-700"
            >
              <Square className="h-3.5 w-3.5" /> Stop Recording
            </button>
          )}
          <button
            type="button"
            onClick={() => downloadExport("csv")}
            className="flex items-center gap-1 rounded-lg border border-sand-400 bg-white px-3 py-1.5 text-xs font-bold text-graphite-800 hover:bg-sand-100 dark:border-graphite-600 dark:bg-graphite-900 dark:text-sand-100"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
          <button
            type="button"
            onClick={() => downloadExport("json")}
            className="flex items-center gap-1 rounded-lg border border-sand-400 bg-white px-3 py-1.5 text-xs font-bold text-graphite-800 hover:bg-sand-100 dark:border-graphite-600 dark:bg-graphite-900 dark:text-sand-100"
          >
            <Download className="h-3.5 w-3.5" /> Export JSON
          </button>
        </div>

        {recStatus && (
          <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-5">
            <div className="rounded-lg bg-white p-2 dark:bg-graphite-900">
              <div className="text-[10px] uppercase text-graphite-500">Samples / Elapsed</div>
              <div className="font-mono font-bold">
                {recStatus.sample_count} / {Math.round(recStatus.elapsed_seconds || 0)}s
              </div>
            </div>
            <div className="rounded-lg bg-white p-2 dark:bg-graphite-900">
              <div className="text-[10px] uppercase text-graphite-500">Packet Loss</div>
              <div className="font-mono font-bold">
                {recStatus.packet_loss_percent}% ({recStatus.missed_packets})
              </div>
            </div>
            <div className="rounded-lg bg-white p-2 dark:bg-graphite-900">
              <div className="text-[10px] uppercase text-graphite-500">Interval / Jitter</div>
              <div className="font-mono font-bold">
                {recStatus.mean_interval_ms ?? "—"} / {recStatus.jitter_ms ?? "—"} ms
              </div>
            </div>
            <div className="rounded-lg bg-white p-2 dark:bg-graphite-900">
              <div className="text-[10px] uppercase text-graphite-500">ADC Med (Std)</div>
              <div className="font-mono font-bold">
                {recStatus.adc_stats?.median ?? "—"} ({recStatus.adc_stats?.std ?? "—"})
              </div>
            </div>
            <div className="rounded-lg bg-white p-2 dark:bg-graphite-900">
              <div className="text-[10px] uppercase text-graphite-500">Potential Faults</div>
              <div className="font-mono font-bold">{recStatus.potential_fault_samples ?? 0}</div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
