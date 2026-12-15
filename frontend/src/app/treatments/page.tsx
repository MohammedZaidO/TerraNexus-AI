"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/AppContext";

export default function TreatmentsPage() {
  const { lang, t } = useApp();
  const [inspections, setInspections] = useState<any[]>([]);
  const [missions, setMissions] = useState<any[]>([]);
  const [selectedInsp, setSelectedInsp] = useState<string>("");
  const [volumeMl, setVolumeMl] = useState<number>(250);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [ins, ms] = await Promise.all([
      apiFetch("/api/plant-health/inspections?limit=15"),
      apiFetch("/api/treatments/missions"),
    ]);
    setInspections(ins);
    setMissions(ms);
  }, []);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const createMission = async () => {
    setMsg(null);
    const insp = inspections.find((i) => i.inspection_id === selectedInsp);
    const payload = {
      inspection_id: insp?.inspection_id || null,
      zone_id: insp?.zone_id || "zone-a",
      target_x_m: insp?.local_x_m ?? 12.0,
      target_y_m: insp?.local_y_m ?? 12.0,
      water_volume_ml: volumeMl,
    };
    const res = await apiFetch("/api/treatments/missions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setMsg(`Created plain-water mission ${res.mission_id}. Human approval required to execute.`);
    await load();
  };

  const approveExecute = async (missionId: string) => {
    setMsg(null);
    try {
      const res = await apiFetch(`/api/treatments/missions/${missionId}/approve-execute`, {
        method: "POST",
        body: JSON.stringify({ approved_by: "Al Dhafra Farmer" }),
      });
      setMsg(`Mission ${missionId}: ${res.status} (${res.ack.message})`);
      await load();
    } catch (e: any) {
      setMsg(`Blocked: ${e.message}`);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
          {t("navTreatments")}
        </h1>
        <div className="mt-2 inline-flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-bold text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{t("plainWaterOnly")}</span>
        </div>
      </div>

      {msg && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs font-semibold text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200">
          {msg}
        </div>
      )}

      <section className="card-industrial flex flex-wrap items-end gap-3">
        <label className="text-xs">
          <span className="font-semibold">
            {lang === "ar" ? "موقع فحص النبات المستهدف" : "Target Plant Inspection Location"}
          </span>
          <select
            value={selectedInsp}
            onChange={(e) => setSelectedInsp(e.target.value)}
            className="mt-1 block rounded-xl border border-sand-300 bg-white px-3 py-2 text-sm dark:border-graphite-700 dark:bg-graphite-800"
          >
            <option value="">Zone A Default Marker (12m, 12m)</option>
            {inspections.map((i) => (
              <option key={i.inspection_id} value={i.inspection_id}>
                {i.inspection_id} • {i.zone_id} ({i.status_classification})
              </option>
            ))}
          </select>
        </label>

        <label className="text-xs">
          <span className="font-semibold">Plain Water Volume (mL)</span>
          <input
            type="number"
            min={50}
            max={1000}
            step={50}
            value={volumeMl}
            onChange={(e) => setVolumeMl(Number(e.target.value))}
            className="mt-1 block w-36 rounded-xl border border-sand-300 bg-sand-50 px-3 py-2 font-mono text-sm dark:border-graphite-700 dark:bg-graphite-800"
          />
        </label>

        <button
          onClick={createMission}
          className="rounded-xl bg-forest-800 px-4 py-2.5 text-xs font-bold text-sand-50 hover:bg-forest-700"
        >
          {lang === "ar" ? "إنشاء مهمة رش ماء نقي" : "Create Plain-Water Mission"}
        </button>
      </section>

      <section className="card-industrial space-y-2.5">
        <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
          {lang === "ar" ? "قائمة مهام المعالجة" : "Precision Treatment Missions"}
        </h2>
        {missions.length === 0 ? (
          <p className="text-xs text-graphite-700 dark:text-sand-400">No treatment missions created yet.</p>
        ) : (
          missions.map((m) => (
            <div
              key={m.mission_id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sand-200 bg-sand-50 p-3 text-xs dark:border-graphite-700 dark:bg-graphite-800"
            >
              <div>
                <div className="font-mono font-bold">
                  {m.mission_id} • {m.zone_id} ({m.target_x_m}m, {m.target_y_m}m)
                </div>
                <div className="text-graphite-700 dark:text-sand-300">
                  Agent: <strong>{m.agent_type}</strong> • {m.water_volume_ml} mL • Status: <strong>{m.status}</strong>
                </div>
              </div>
              {m.status === "PENDING_APPROVAL" && (
                <button
                  onClick={() => approveExecute(m.mission_id)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-700 px-3.5 py-2 font-bold text-white hover:bg-emerald-800"
                >
                  <ShieldCheck className="h-4 w-4" />
                  {lang === "ar" ? "اعتماد وتنفيذ" : "Approve & Execute"}
                </button>
              )}
            </div>
          ))
        )}
      </section>
    </div>
  );
}
