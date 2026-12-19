"use client";

import React, { useEffect, useState } from "react";
import { Plus, Sprout } from "lucide-react";
import { apiFetch } from "@/lib/api";

export function PlantTwinPanel() {
  const [plants, setPlants] = useState<any[]>([]);
  const [newId, setNewId] = useState("");
  const [newLabel, setNewLabel] = useState("");
  const [newZone, setNewZone] = useState("zone-b");
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    try {
      const res = await apiFetch("/api/plants");
      setPlants(res.plants || []);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    load();
  }, []);

  const addPlant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newId.trim() || !newLabel.trim()) return;
    try {
      await apiFetch("/api/plants", {
        method: "POST",
        body: JSON.stringify({
          plant_id: newId.trim(),
          label_en: newLabel.trim(),
          label_ar: newLabel.trim(),
          crop_type: "tomato",
          zone_id: newZone,
        }),
      });
      setNewId("");
      setNewLabel("");
      setMsg("Plant manually assigned to digital twin.");
      load();
    } catch (err: any) {
      setMsg(err?.message || "Could not add plant");
    }
  };

  return (
    <div className="rounded-2xl border border-forest-300 bg-white p-5 shadow-sm dark:border-emerald-900 dark:bg-graphite-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sprout className="h-5 w-5 text-forest-700 dark:text-emerald-400" />
          <div>
            <h2 className="text-base font-extrabold text-forest-900 dark:text-sand-50">
              Plant-Level Greenhouse Digital Twin (Manual Prototype Assignment)
            </h2>
            <p className="text-xs text-graphite-600 dark:text-sand-400">
              Plant IDs and zone grid positions are manually assigned during field prototyping (explicitly distinguished from GPS/RTK coordinates).
            </p>
          </div>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {plants.map((p) => (
          <div key={p.plant_id} className="rounded-xl border border-sand-300 bg-sand-50 p-3.5 dark:border-graphite-700 dark:bg-graphite-800/70">
            <div className="flex items-center justify-between">
              <span className="text-sm font-extrabold text-forest-900 dark:text-emerald-300">{p.plant_id}</span>
              <span className="rounded-full bg-sand-200 px-2 py-0.5 text-[10px] font-bold uppercase dark:bg-graphite-700">
                {p.zone_id} • {p.crop_type}
              </span>
            </div>
            <div className="mt-1 text-xs font-medium">{p.label_en}</div>
            <div className="mt-2 space-y-0.5 text-[11px] text-graphite-600 dark:text-sand-400">
              <div>Sensor: {p.sensor_device_id || "Manual inspection"}</div>
              <div>Location: Manual grid R{p.row_index}C{p.col_index}</div>
              <div>
                Latest Vision:{" "}
                <strong className="text-graphite-900 dark:text-sand-100">
                  {p.last_disease_class
                    ? `${p.last_disease_class} (${Math.round((p.last_disease_confidence || 0) * 100)}%)`
                    : "Not inspected yet"}
                </strong>
              </div>
            </div>
          </div>
        ))}
      </div>

      <form onSubmit={addPlant} className="mt-4 flex flex-wrap items-center gap-2 text-xs">
        <input
          placeholder="Plant ID (e.g. T-05)"
          value={newId}
          onChange={(e) => setNewId(e.target.value)}
          className="w-36 rounded-lg border border-sand-300 px-2.5 py-1.5 dark:border-graphite-700 dark:bg-graphite-800"
        />
        <input
          placeholder="Label (e.g. Tomato Row 2)"
          value={newLabel}
          onChange={(e) => setNewLabel(e.target.value)}
          className="w-48 rounded-lg border border-sand-300 px-2.5 py-1.5 dark:border-graphite-700 dark:bg-graphite-800"
        />
        <select
          value={newZone}
          onChange={(e) => setNewZone(e.target.value)}
          className="rounded-lg border border-sand-300 px-2.5 py-1.5 dark:border-graphite-700 dark:bg-graphite-800"
        >
          <option value="zone-b">Zone B (Tomato)</option>
          <option value="zone-c">Zone C (Cucumber)</option>
          <option value="zone-d">Zone D (Pepper)</option>
          <option value="zone-a">Zone A (Date Palm)</option>
        </select>
        <button
          type="submit"
          className="inline-flex items-center gap-1 rounded-lg bg-forest-700 px-3 py-1.5 font-bold text-white hover:bg-forest-800"
        >
          <Plus className="h-3.5 w-3.5" /> Assign Plant
        </button>
        {msg && <span className="font-semibold text-forest-700 dark:text-emerald-400">{msg}</span>}
      </form>
    </div>
  );
}
