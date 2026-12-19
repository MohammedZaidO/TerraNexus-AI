"use client";

import React, { useCallback, useEffect, useState } from "react";
import { MapPin, Navigation } from "lucide-react";
import { apiFetch, fmtVal } from "@/lib/api";
import { useApp } from "@/components/AppContext";
import { PlantTwinPanel } from "@/components/PlantTwinPanel";

export default function DigitalTwinPage() {
  const { lang, t, operatingMode } = useApp();
  const [twin, setTwin] = useState<any>(null);
  const [selectedZoneId, setSelectedZoneId] = useState<string>("zone-a");

  const load = useCallback(async () => {
    const res = await apiFetch("/api/twin/state");
    setTwin(res);
  }, []);

  useEffect(() => {
    load().catch(() => {});
    const id = setInterval(() => load().catch(() => {}), 4500);
    return () => clearInterval(id);
  }, [load, operatingMode]);

  if (!twin) return <div className="p-6 text-sm">Loading Farm Digital Twin...</div>;

  const selectedZone = twin.zones.find((z: any) => z.id === selectedZoneId) || twin.zones[0];
  const W = 480;
  const H = 450;
  const widthM = Number(twin.coordinate_system?.width_m) || 48;
  const heightM = Number(twin.coordinate_system?.height_m) || 45;
  const sx = (x: unknown) => {
    const n = Number(x);
    return Number.isFinite(n) ? (n / widthM) * W : 0;
  };
  const sy = (y: unknown) => {
    const n = Number(y);
    return Number.isFinite(n) ? (n / heightM) * H : 0;
  };
  const isCoord = (v: unknown) => v !== null && v !== undefined && Number.isFinite(Number(v));

  const zoneFill = (cond: string) => {
    if (cond === "DRY") return "rgba(200, 90, 50, 0.28)";
    if (cond === "WET") return "rgba(14, 165, 233, 0.28)";
    if (cond === "OPTIMAL") return "rgba(45, 106, 79, 0.30)";
    return "rgba(148, 163, 184, 0.2)";
  };

  const routePoints = (twin.robot?.route_history || [])
    .filter((p: any) => isCoord(p?.x) && isCoord(p?.y))
    .map((p: any) => `${sx(p.x)},${sy(p.y)}`)
    .join(" ");

  return (
    <div className="space-y-5">
      <PlantTwinPanel />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {t("navTwin")} — {lang === "ar" ? twin.farm_name_ar : twin.farm_name_en}
          </h1>
          <p className="text-xs text-graphite-700 dark:text-sand-300">
            Al Dhafra Liwa Coordinates ({twin.coordinate_system.origin_lat}°N, {twin.coordinate_system.origin_lon}°E)
          </p>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${
            twin.coordinate_system.is_simulated_positioning
              ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
              : "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
          }`}
        >
          <Navigation className="h-3.5 w-3.5" />
          {twin.coordinate_system.is_simulated_positioning
            ? "Simulated Positioning (Odometry)"
            : "Measured GPS / Physical Localization"}
        </span>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Interactive SVG Farm Map */}
        <section className="card-industrial lg:col-span-8">
          <svg
            viewBox={`0 0 ${W} ${H}`}
            className="w-full rounded-xl border border-sand-300 bg-[#ede5d6] dark:border-graphite-700 dark:bg-[#161e1a]"
            data-testid="digital-twin-map"
          >
            {/* Grid lines */}
            {[0, 12, 24, 36, 48].map((m) => (
              <line
                key={`gx-${m}`}
                x1={sx(m)}
                y1={0}
                x2={sx(m)}
                y2={H}
                stroke="currentColor"
                strokeOpacity={0.08}
              />
            ))}
            {[0, 15, 30, 45].map((m) => (
              <line
                key={`gy-${m}`}
                x1={0}
                y1={sy(m)}
                x2={W}
                y2={sy(m)}
                stroke="currentColor"
                strokeOpacity={0.08}
              />
            ))}

            {/* Agricultural Zones */}
            {twin.zones.map((z: any) => {
              const pts = z.polygon_local.map(([x, y]: [number, number]) => `${sx(x)},${sy(y)}`).join(" ");
              const active = z.id === selectedZoneId;
              return (
                <g key={z.id} onClick={() => setSelectedZoneId(z.id)} className="cursor-pointer">
                  <polygon
                    points={pts}
                    fill={zoneFill(z.condition)}
                    stroke={active ? "#143326" : "#2d6a4f"}
                    strokeWidth={active ? 3 : 1.5}
                  />
                  <text
                    x={sx(z.center_x_m)}
                    y={sy(z.center_y_m) - 8}
                    textAnchor="middle"
                    className="fill-forest-900 text-[12px] font-bold dark:fill-sand-100"
                  >
                    {z.id.toUpperCase()} ({fmtVal(z.current_moisture_percent, "%", "null")})
                  </text>
                  <text
                    x={sx(z.center_x_m)}
                    y={sy(z.center_y_m) + 10}
                    textAnchor="middle"
                    className="fill-graphite-700 text-[10px] dark:fill-sand-300"
                  >
                    {lang === "ar" ? z.crop_name_ar : z.crop_type.replace("_", " ")} • {z.condition}
                  </text>
                </g>
              );
            })}

            {/* Mission Route Trail */}
            {routePoints && (
              <polyline
                points={routePoints}
                fill="none"
                stroke="#1b4332"
                strokeWidth="2.5"
                strokeDasharray="5 4"
              />
            )}

            {/* Soil Sample Markers */}
            {(twin.soil_markers || []).map((m: any) =>
              isCoord(m.local_x_m) && isCoord(m.local_y_m) ? (
                <circle
                  key={m.sample_id}
                  cx={sx(m.local_x_m)}
                  cy={sy(m.local_y_m)}
                  r={5}
                  fill="#d97706"
                  stroke="#ffffff"
                  strokeWidth={1.5}
                >
                  <title>{`Soil ${m.sample_id}: ${m.moisture_calibrated}%`}</title>
                </circle>
              ) : null
            )}

            {/* Plant Inspection Markers */}
            {(twin.plant_markers || []).map((p: any) =>
              isCoord(p.local_x_m) && isCoord(p.local_y_m) ? (
                <rect
                  key={p.inspection_id}
                  x={sx(p.local_x_m) - 5}
                  y={sy(p.local_y_m) - 5}
                  width={10}
                  height={10}
                  rx={2}
                  fill={p.stress_score >= 20 ? "#dc2626" : "#16a34a"}
                  stroke="#ffffff"
                  strokeWidth={1.5}
                >
                  <title>{`Plant ${p.inspection_id}: ${p.status_classification}`}</title>
                </rect>
              ) : null
            )}

            {/* Live Robot Marker */}
            {twin.robot?.connected && isCoord(twin.robot?.local_x_m) && isCoord(twin.robot?.local_y_m) && (
              <g transform={`translate(${sx(twin.robot.local_x_m)}, ${sy(twin.robot.local_y_m)})`}>
                <circle r={11} fill="#143326" stroke="#f7f3eb" strokeWidth={2.5} />
                <text y={4} textAnchor="middle" fill="#f7f3eb" fontSize="9" fontWeight="bold">
                  X1
                </text>
              </g>
            )}
          </svg>

          <div className="mt-3 flex flex-wrap gap-4 text-xs text-graphite-700 dark:text-sand-300">
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-forest-800" /> TerraScout X1
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-amber-600" /> Soil Sample
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded bg-red-600" /> Plant Stress Marker
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded bg-emerald-600" /> Low-Stress Leaf
            </span>
          </div>
        </section>

        {/* Inspector Sidebar */}
        <section className="card-industrial space-y-4 lg:col-span-4">
          {selectedZone && (
            <div>
              <div className="flex items-center gap-2 text-sm font-bold text-forest-900 dark:text-sand-50">
                <MapPin className="h-4 w-4 text-forest-700" />
                <span>{lang === "ar" ? selectedZone.name_ar : selectedZone.name_en}</span>
              </div>
              <dl className="mt-3 grid grid-cols-2 gap-2 font-mono text-xs">
                <div className="rounded-lg bg-sand-50 p-2 dark:bg-graphite-800">
                  <dt className="text-[10px] text-graphite-700 dark:text-sand-400">Moisture</dt>
                  <dd className="font-bold">{fmtVal(selectedZone.current_moisture_percent, "%", "null")}</dd>
                </div>
                <div className="rounded-lg bg-sand-50 p-2 dark:bg-graphite-800">
                  <dt className="text-[10px] text-graphite-700 dark:text-sand-400">Area</dt>
                  <dd className="font-bold">{selectedZone.area_m2} m²</dd>
                </div>
                <div className="rounded-lg bg-sand-50 p-2 dark:bg-graphite-800">
                  <dt className="text-[10px] text-graphite-700 dark:text-sand-400">GPS Center</dt>
                  <dd className="font-bold">{selectedZone.center_lat}°N</dd>
                </div>
                <div className="rounded-lg bg-sand-50 p-2 dark:bg-graphite-800">
                  <dt className="text-[10px] text-graphite-700 dark:text-sand-400">Flow Rate</dt>
                  <dd className="font-bold">{selectedZone.pump_flow_lpm} L/m</dd>
                </div>
              </dl>
            </div>
          )}

          <div className="border-t border-sand-200 pt-3 dark:border-graphite-800">
            <h3 className="text-xs font-bold uppercase text-graphite-700 dark:text-sand-400">
              {lang === "ar" ? "الملاحظات التاريخية" : "Recent Map Observations"}
            </h3>
            <div className="mt-2 space-y-2 text-xs">
              {twin.plant_markers.slice(0, 4).map((p: any) => (
                <div key={p.inspection_id} className="rounded-lg bg-sand-50 p-2 dark:bg-graphite-800">
                  <div className="font-mono font-bold">{p.inspection_id} ({p.zone_id})</div>
                  <div className="text-[11px]">{p.status_classification} • {Math.round(p.confidence * 100)}%</div>
                </div>
              ))}
              {twin.soil_markers.slice(0, 4).map((s: any) => (
                <div key={s.sample_id} className="rounded-lg bg-sand-50 p-2 dark:bg-graphite-800">
                  <div className="font-mono font-bold">{s.sample_id} ({s.zone_id})</div>
                  <div className="text-[11px]">Moisture: {fmtVal(s.moisture_calibrated, "%")} • EC: {fmtVal(s.ec_ms_cm, " mS/cm")}</div>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
