"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Sprout } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/AppContext";

export default function CropSuitabilityPage() {
  const { lang, t } = useApp();
  const [zones, setZones] = useState<any[]>([]);
  const [zoneId, setZoneId] = useState("zone-a");
  const [data, setData] = useState<any>(null);

  const load = useCallback(async (zId: string) => {
    const [zs, suit] = await Promise.all([
      apiFetch("/api/zones"),
      apiFetch(`/api/crops/suitability?zone_id=${zId}`),
    ]);
    setZones(zs);
    setData(suit);
  }, []);

  useEffect(() => {
    load(zoneId).catch(() => {});
  }, [zoneId, load]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {t("navCrops")} — Al Dhafra, UAE
          </h1>
          <p className="text-xs text-graphite-700 dark:text-sand-300">
            {data?.methodology}
          </p>
        </div>
        <select
          value={zoneId}
          onChange={(e) => setZoneId(e.target.value)}
          className="rounded-xl border border-sand-300 bg-white px-3.5 py-2 text-sm font-semibold dark:border-graphite-700 dark:bg-graphite-800"
        >
          {zones.map((z) => (
            <option key={z.id} value={z.id}>
              {lang === "ar" ? z.name_ar : z.name_en}
            </option>
          ))}
        </select>
      </div>

      {data && (
        <>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {data.recommendations.map((c: any) => (
              <div key={c.crop_id} className="card-industrial flex flex-col justify-between space-y-3">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2 font-bold text-forest-900 dark:text-sand-50">
                      <Sprout className="h-4 w-4 text-forest-700 dark:text-emerald-400" />
                      <span>{lang === "ar" ? c.name_ar : c.name_en}</span>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-mono text-xs font-extrabold ${
                        c.suitability_band === "HIGH"
                          ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
                          : c.suitability_band === "MODERATE"
                          ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
                          : "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-300"
                      }`}
                    >
                      {c.suitability_score}/100
                    </span>
                  </div>
                  <ul className="mt-3 list-disc space-y-1 ps-5 text-xs text-graphite-700 dark:text-sand-300">
                    {(lang === "ar" ? c.reasons_ar : c.reasons_en).map((r: string, i: number) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
                <div className="border-t border-sand-200 pt-2 text-[10px] font-medium text-graphite-700 dark:border-graphite-800 dark:text-sand-400">
                  Source: {c.reference}
                </div>
              </div>
            ))}
          </div>

          <section className="card-industrial space-y-2 text-xs">
            <h2 className="font-bold text-forest-900 dark:text-sand-50">
              {lang === "ar" ? "المدخلات المفقودة والقيود العلمية" : "Missing Inputs & Scientific Limitations"}
            </h2>
            {data.missing_inputs.length > 0 && (
              <p className="text-amber-800 dark:text-amber-300">
                <strong>Missing:</strong> {data.missing_inputs.join(", ")}
              </p>
            )}
            <ul className="list-disc space-y-1 ps-5 text-graphite-700 dark:text-sand-300">
              {data.limitations.map((l: string, i: number) => (
                <li key={i}>{l}</li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
