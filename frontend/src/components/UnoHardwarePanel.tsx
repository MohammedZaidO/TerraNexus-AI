"use client";

import React, { useEffect, useState } from "react";
import { Plug, RefreshCw, Sliders, Terminal, Unplug, Usb } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/AppContext";

export function UnoHardwarePanel() {
  const { refreshGlobalStatus } = useApp();
  const [ports, setPorts] = useState<any[]>([]);
  const [selectedPort, setSelectedPort] = useState("auto");
  const [zoneId, setZoneId] = useState("zone-b");
  const [plantId, setPlantId] = useState("T-01");
  const [status, setStatus] = useState<any>(null);
  const [dryRaw, setDryRaw] = useState("780");
  const [wetRaw, setWetRaw] = useState("320");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const refresh = async () => {
    try {
      const [pRes, sRes] = await Promise.all([apiFetch("/api/serial/ports"), apiFetch("/api/serial/status")]);
      setPorts(pRes.ports || []);
      setStatus(sRes);
      if (sRes?.calibration?.dry_raw != null) setDryRaw(String(sRes.calibration.dry_raw));
      if (sRes?.calibration?.wet_raw != null) setWetRaw(String(sRes.calibration.wet_raw));
    } catch {
      // ignore initial polling error
    }
  };

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 3000);
    return () => clearInterval(id);
  }, []);

  const connect = async () => {
    setErr(null);
    setMsg(null);
    try {
      const res = await apiFetch("/api/serial/connect", {
        method: "POST",
        body: JSON.stringify({ port: selectedPort, baudrate: 115200, zone_id: zoneId, plant_id: plantId }),
      });
      setStatus(res);
      setMsg(`Connected to ${res.port} at 115200 baud.`);
      refreshGlobalStatus();
    } catch (e: any) {
      setErr(e?.message || "Failed to connect COM port");
    }
  };

  const disconnect = async () => {
    setErr(null);
    try {
      const res = await apiFetch("/api/serial/disconnect", { method: "POST" });
      setStatus(res);
      setMsg("Disconnected USB serial port.");
      refreshGlobalStatus();
    } catch (e: any) {
      setErr(e?.message || "Failed to disconnect");
    }
  };

  const saveCalibration = async () => {
    setErr(null);
    setMsg(null);
    try {
      const res = await apiFetch("/api/serial/calibrate", {
        method: "POST",
        body: JSON.stringify({ dry_raw: Number(dryRaw), wet_raw: Number(wetRaw), send_to_uno: true }),
      });
      setMsg(`Two-point relative moisture calibration saved (DRY=${res.dry_raw}, WET=${res.wet_raw}).`);
      await refresh();
      refreshGlobalStatus();
    } catch (e: any) {
      setErr(e?.message || "Calibration failed");
    }
  };

  const sendPing = async () => {
    setErr(null);
    try {
      await apiFetch("/api/serial/command", {
        method: "POST",
        body: JSON.stringify({ command: "PING" }),
      });
      setMsg("Sent PING to Arduino Uno — check Raw Serial Diagnostics for PONG ACK.");
      setTimeout(refresh, 400);
    } catch (e: any) {
      setErr(e?.message || "PING failed (connect USB first)");
    }
  };

  const latest = status?.latest_reading;
  const rawLines: { received_at: string; raw: string }[] = status?.recent_raw_lines || [];

  return (
    <div className="rounded-2xl border-2 border-forest-500/50 bg-white p-5 shadow-sm dark:border-emerald-800 dark:bg-graphite-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Usb className="h-5 w-5 text-forest-700 dark:text-emerald-400" />
          <div>
            <h2 className="text-lg font-extrabold text-forest-900 dark:text-sand-50">
              TerraNode UNO — USB Serial Gateway & Soil Calibration (Working Core)
            </h2>
            <p className="text-xs text-graphite-600 dark:text-sand-400">
              Plug Arduino Uno via USB (close Arduino IDE Serial Monitor so Python owns the COM port).
            </p>
          </div>
        </div>
        <span
          className={`rounded-full px-3 py-1 text-xs font-bold ${
            status?.connected
              ? status?.is_stale
                ? "bg-amber-100 text-amber-900 dark:bg-amber-900/50 dark:text-amber-200"
                : "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/50 dark:text-emerald-200"
              : status?.is_replay
              ? "bg-indigo-100 text-indigo-900 dark:bg-indigo-900/50 dark:text-indigo-200"
              : status?.reconnecting
              ? "bg-amber-100 text-amber-900 dark:bg-amber-900/50 dark:text-amber-200"
              : "bg-sand-200 text-graphite-800 dark:bg-graphite-800 dark:text-sand-300"
          }`}
        >
          {status?.connected
            ? `LIVE USB: ${status.port}${status?.is_stale ? " (STALE)" : " (FRESH)"}`
            : status?.is_replay
            ? "RECORDED COM6 REPLAY (Not Live USB)"
            : status?.reconnecting
            ? `Reconnecting ${status.port} (#${status.reconnect_attempts})...`
            : "USB Disconnected (No Real Hardware Data)"}
        </span>
      </div>

      {/* Port Selection */}
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-4">
        <div>
          <label className="text-[11px] font-bold uppercase text-graphite-600 dark:text-sand-400">COM Port</label>
          <select
            value={selectedPort}
            onChange={(e) => setSelectedPort(e.target.value)}
            className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-2 text-xs dark:border-graphite-700 dark:bg-graphite-800"
          >
            <option value="auto">Auto-Detect Arduino Uno</option>
            {ports.map((p) => (
              <option key={p.device} value={p.device}>
                {p.device} — {p.description} {p.likely_arduino ? "(Arduino)" : ""}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-[11px] font-bold uppercase text-graphite-600 dark:text-sand-400">Zone</label>
          <select
            value={zoneId}
            onChange={(e) => setZoneId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-2 text-xs dark:border-graphite-700 dark:bg-graphite-800"
          >
            <option value="zone-b">Zone B — Tomatoes</option>
            <option value="zone-c">Zone C — Cucumber</option>
            <option value="zone-d">Zone D — Pepper</option>
            <option value="zone-a">Zone A — Date Palm</option>
          </select>
        </div>
        <div>
          <label className="text-[11px] font-bold uppercase text-graphite-600 dark:text-sand-400">Plant ID</label>
          <input
            value={plantId}
            onChange={(e) => setPlantId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-2 text-xs dark:border-graphite-700 dark:bg-graphite-800"
          />
        </div>
        <div className="flex items-end gap-2">
          {!status?.connected ? (
            <button
              onClick={connect}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-forest-700 px-3 py-2 text-xs font-bold text-white hover:bg-forest-800"
            >
              <Plug className="h-4 w-4" /> Connect
            </button>
          ) : (
            <button
              onClick={disconnect}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700"
            >
              <Unplug className="h-4 w-4" /> Disconnect
            </button>
          )}
          <button
            onClick={refresh}
            title="Rescan COM ports"
            className="rounded-lg border border-sand-300 p-2 hover:bg-sand-50 dark:border-graphite-700"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Live Uno Readings Strip */}
      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-5">
        <div className="rounded-lg bg-sand-100 p-3 dark:bg-graphite-800">
          <div className="text-[10px] font-bold uppercase text-graphite-500">Soil Moisture</div>
          <div className="mt-1 text-lg font-extrabold">
            {latest?.soil_moisture_percent != null ? `${latest.soil_moisture_percent}%` : "Uncalibrated"}
          </div>
          <div className="text-[11px] font-mono text-graphite-500">RAW: {latest?.soil_moisture_raw ?? "null"}</div>
        </div>
        <div className="rounded-lg bg-sand-100 p-3 dark:bg-graphite-800">
          <div className="text-[10px] font-bold uppercase text-graphite-500">Temperature</div>
          <div className="mt-1 text-lg font-extrabold">
            {latest?.air_temperature_c != null ? `${latest.air_temperature_c}°C` : "null"}
          </div>
        </div>
        <div className="rounded-lg bg-sand-100 p-3 dark:bg-graphite-800">
          <div className="text-[10px] font-bold uppercase text-graphite-500">Humidity</div>
          <div className="mt-1 text-lg font-extrabold">
            {latest?.air_humidity_percent != null ? `${latest.air_humidity_percent}%` : "null"}
          </div>
        </div>
        <div className="rounded-lg bg-sand-100 p-3 dark:bg-graphite-800">
          <div className="text-[10px] font-bold uppercase text-graphite-500">Air VPD</div>
          <div className="mt-1 text-lg font-extrabold">
            {latest?.air_vpd_kpa != null ? `${latest.air_vpd_kpa} kPa` : "null"}
          </div>
        </div>
        <div className="rounded-lg bg-sand-100 p-3 dark:bg-graphite-800">
          <div className="text-[10px] font-bold uppercase text-graphite-500">Data Quality</div>
          <div className="mt-1 text-sm font-extrabold">{latest?.sensor_quality ?? "OFFLINE"}</div>
          <div className="text-[11px] text-graphite-500">
            Fresh: {status?.freshness_seconds != null ? `${status.freshness_seconds}s` : "—"}
          </div>
        </div>
      </div>

      {/* Two-Point Relative Soil Moisture Calibration */}
      <div className="mt-4 rounded-xl border border-sand-300 bg-sand-50 p-3.5 dark:border-graphite-700 dark:bg-graphite-800/60">
        <div className="flex items-center gap-1.5 text-xs font-bold">
          <Sliders className="h-4 w-4 text-forest-700" />
          Two-Point Soil Moisture Calibration (Relative 0–100%, not VWC)
        </div>
        <div className="mt-2 flex flex-wrap items-end gap-2">
          <div>
            <label className="block text-[10px] font-bold uppercase text-graphite-500">Dry Soil Raw ADC</label>
            <input
              type="number"
              min={0}
              max={1023}
              value={dryRaw}
              onChange={(e) => setDryRaw(e.target.value)}
              className="mt-0.5 w-28 rounded border border-sand-300 bg-white px-2 py-1 text-xs dark:border-graphite-700 dark:bg-graphite-900"
            />
          </div>
          {latest?.soil_moisture_raw != null && (
            <button
              onClick={() => setDryRaw(String(latest.soil_moisture_raw))}
              className="rounded border border-sand-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-sand-100 dark:border-graphite-700 dark:bg-graphite-900"
            >
              Use Current ({latest.soil_moisture_raw})
            </button>
          )}
          <div>
            <label className="block text-[10px] font-bold uppercase text-graphite-500">Moist Soil Raw ADC</label>
            <input
              type="number"
              min={0}
              max={1023}
              value={wetRaw}
              onChange={(e) => setWetRaw(e.target.value)}
              className="mt-0.5 w-28 rounded border border-sand-300 bg-white px-2 py-1 text-xs dark:border-graphite-700 dark:bg-graphite-900"
            />
          </div>
          {latest?.soil_moisture_raw != null && (
            <button
              onClick={() => setWetRaw(String(latest.soil_moisture_raw))}
              className="rounded border border-sand-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-sand-100 dark:border-graphite-700 dark:bg-graphite-900"
            >
              Use Current ({latest.soil_moisture_raw})
            </button>
          )}
          <button
            onClick={saveCalibration}
            className="rounded-lg bg-forest-700 px-3 py-1.5 text-xs font-bold text-white hover:bg-forest-800"
          >
            Save Calibration to Uno + Backend
          </button>
        </div>
      </div>

      {/* Raw Serial Diagnostics */}
      <div className="mt-4 rounded-xl border border-sand-300 bg-graphite-950 p-3.5 text-sand-100 dark:border-graphite-700">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-300">
            <Terminal className="h-4 w-4" />
            Raw Serial Diagnostics (115200 baud NDJSON — no API key required)
          </div>
          <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono text-sand-300">
            <span>Packets: {status?.total_readings ?? 0}</span>
            <span>Dups: {status?.duplicate_packets ?? 0}</span>
            <span>Parse Err: {status?.parse_errors ?? 0}</span>
            <span>Reconnects: {status?.reconnect_attempts ?? 0}</span>
            <button
              onClick={sendPing}
              disabled={!status?.connected}
              className="rounded bg-emerald-700 px-2 py-0.5 text-[11px] font-bold text-white hover:bg-emerald-600 disabled:opacity-40"
            >
              PING Uno
            </button>
          </div>
        </div>
        {status?.last_error && (
          <div className="mt-2 rounded bg-red-900/50 px-2 py-1 font-mono text-[11px] text-red-200">
            Last error: {status.last_error}
          </div>
        )}
        {status?.last_ack && (
          <div className="mt-2 rounded bg-emerald-900/40 px-2 py-1 font-mono text-[11px] text-emerald-200">
            Last ACK: {JSON.stringify(status.last_ack)}
          </div>
        )}
        <div className="mt-2 max-h-36 overflow-y-auto rounded bg-black/60 p-2 font-mono text-[11px] leading-relaxed text-sand-200">
          {rawLines.length === 0 ? (
            <span className="text-sand-400">
              No serial frames received yet. Plug Arduino Uno via USB, close Arduino IDE Serial Monitor, select COM port, and click Connect.
            </span>
          ) : (
            rawLines
              .slice()
              .reverse()
              .map((item, idx) => (
                <div key={idx} className="truncate">
                  <span className="text-emerald-400">[{item.received_at.slice(11, 19)}]</span> {item.raw}
                </div>
              ))
          )}
        </div>
      </div>

      {msg && <p className="mt-2 text-xs font-semibold text-emerald-700 dark:text-emerald-400">{msg}</p>}
      {err && <p className="mt-2 text-xs font-semibold text-red-600 dark:text-red-400">{err}</p>}
    </div>
  );
}
