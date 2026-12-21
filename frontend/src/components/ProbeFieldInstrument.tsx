"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowDown,
  Cpu,
  Pause,
  Play,
  RotateCcw,
  SlidersHorizontal,
} from "lucide-react";
import { useApp } from "./AppContext";

interface TracePacket {
  index: number;
  session: "A" | "B";
  sequence_id: number;
  soil_moisture_raw: number;
  air_temperature_c: number | null;
  air_humidity_percent: number | null;
  air_vpd_kpa: number | null;
  received_at: string | null;
  uptime_ms: number | null;
  sensor_quality: string;
}

interface PhysicalEvidenceDoc {
  evidence_id: string;
  verified_session_summary: {
    captured_on: string;
    received_packets: number;
    duplicate_packets: number;
    parse_errors: number;
    reconnects: number;
    soil_calibration_status: string;
    snapshot_reading: {
      soil_moisture_raw: number;
      soil_moisture_percent: number | null;
      air_temperature_c: number;
      air_humidity_percent: number;
      air_vpd_kpa: number;
    };
  };
  recorded_sequential_observations_session_a?: Array<{
    sequence_id: number;
    soil_moisture_raw: number;
    air_temperature_c?: number;
    air_humidity_percent?: number;
    air_vpd_kpa?: number;
    sensor_quality?: string;
  }>;
  recorded_raw_ndjson_capture_session_b?: {
    frames?: Array<{
      received_at?: string;
      sequence_id: number;
      uptime_ms?: number;
      soil_moisture_raw: number;
      air_temperature_c?: number;
      air_humidity_percent?: number;
      sensor_quality?: string;
    }>;
  };
}

function formatPacketTimestamp(ts: string | null, uptimeMs: number | null, isAr: boolean): string {
  if (!ts) {
    return isAr
      ? "غير مسجّل في الجلسة أ (تسلسل فقط)"
      : "Not recorded in Session A (sequence only)";
  }
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) {
    return isAr ? "الوقت غير متوفر" : "Timestamp unavailable";
  }
  const hhmmss = d.toISOString().slice(11, 19) + " UTC";
  const dateStr = d.toISOString().slice(0, 10);
  if (typeof uptimeMs === "number" && Number.isFinite(uptimeMs)) {
    return `${dateStr} ${hhmmss} (+${(uptimeMs / 1000).toFixed(1)}s)`;
  }
  return `${dateStr} ${hhmmss}`;
}

export function ProbeFieldInstrument({
  onCompareClick,
}: {
  onCompareClick: () => void;
}) {
  const { lang } = useApp();
  const isAr = lang === "ar";
  const [evidence, setEvidence] = useState<PhysicalEvidenceDoc | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedIdx, setSelectedIdx] = useState<number>(7); // Session B seq 6 = raw 613
  const [isReplaying, setIsReplaying] = useState<boolean>(false);
  const timerRef = useRef<number | null>(null);
  const traceRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/demo-data/TerraNexus_AI_Physical_Evidence.json")
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((doc: PhysicalEvidenceDoc) => {
        if (!active) return;
        setEvidence(doc);
      })
      .catch(() => {
        if (!active) return;
        setLoadError(
          isAr
            ? "تعذر تحميل ملف قراءات Arduino المسجل."
            : "Could not load the recorded Arduino capture fixture."
        );
      });
    return () => {
      active = false;
    };
  }, [isAr]);

  const packets: TracePacket[] = useMemo(() => {
    if (!evidence) return [];
    const list: TracePacket[] = [];
    const sessA = evidence.recorded_sequential_observations_session_a || [];
    for (const f of sessA) {
      list.push({
        index: list.length,
        session: "A",
        sequence_id: f.sequence_id,
        soil_moisture_raw: f.soil_moisture_raw,
        air_temperature_c: f.air_temperature_c ?? null,
        air_humidity_percent: f.air_humidity_percent ?? null,
        air_vpd_kpa: f.air_vpd_kpa ?? null,
        received_at: null,
        uptime_ms: null,
        sensor_quality: f.sensor_quality || "UNCALIBRATED",
      });
    }
    const sessB = evidence.recorded_raw_ndjson_capture_session_b?.frames || [];
    for (const f of sessB) {
      list.push({
        index: list.length,
        session: "B",
        sequence_id: f.sequence_id,
        soil_moisture_raw: f.soil_moisture_raw,
        air_temperature_c: f.air_temperature_c ?? null,
        air_humidity_percent: f.air_humidity_percent ?? null,
        air_vpd_kpa: null,
        received_at: f.received_at ?? null,
        uptime_ms: f.uptime_ms ?? null,
        sensor_quality: f.sensor_quality || "UNCALIBRATED",
      });
    }
    return list;
  }, [evidence]);

  useEffect(() => {
    if (packets.length === 0) return;
    const idx613 = packets.findIndex((p) => p.soil_moisture_raw === 613);
    if (idx613 >= 0) setSelectedIdx(idx613);
  }, [packets]);

  useEffect(() => {
    if (!isReplaying || packets.length === 0) {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
      return;
    }
    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const stepMs = reducedMotion ? 900 : 480;
    timerRef.current = window.setInterval(() => {
      setSelectedIdx((prev) => {
        if (prev >= packets.length - 1) {
          setIsReplaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, stepMs);
    return () => {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
    };
  }, [isReplaying, packets.length]);

  const handleStartReplay = () => {
    if (packets.length === 0) return;
    if (isReplaying) {
      setIsReplaying(false);
      return;
    }
    setSelectedIdx(0);
    setIsReplaying(true);
    traceRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (packets.length === 0) return;
    if (e.key === "ArrowRight") {
      e.preventDefault();
      setIsReplaying(false);
      setSelectedIdx((i) => Math.min(packets.length - 1, i + 1));
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      setIsReplaying(false);
      setSelectedIdx((i) => Math.max(0, i - 1));
    } else if (e.key === "Home") {
      e.preventDefault();
      setIsReplaying(false);
      setSelectedIdx(0);
    } else if (e.key === "End") {
      e.preventDefault();
      setIsReplaying(false);
      setSelectedIdx(packets.length - 1);
    }
  };

  const activePacket = packets[selectedIdx] || null;
  const summary = evidence?.verified_session_summary;

  // SVG trace geometry (fixed finite coordinates, includes flat section 612-613)
  const W = 560;
  const H = 190;
  const PAD_L = 46;
  const PAD_R = 16;
  const PAD_T = 22;
  const PAD_B = 34;
  const MIN_ADC = 510;
  const MAX_ADC = 630;
  const plotW = W - PAD_L - PAD_R;
  const plotH = H - PAD_T - PAD_B;
  const xFor = (i: number) =>
    packets.length <= 1 ? PAD_L : PAD_L + (i / (packets.length - 1)) * plotW;
  const yFor = (adc: number) => {
    const clamped = Math.max(MIN_ADC, Math.min(MAX_ADC, adc));
    return PAD_T + ((MAX_ADC - clamped) / (MAX_ADC - MIN_ADC)) * plotH;
  };
  const polylinePts = packets
    .map((p, i) => `${xFor(i).toFixed(1)},${yFor(p.soil_moisture_raw).toFixed(1)}`)
    .join(" ");

  const packetInterpretation = (p: TracePacket | null) => {
    if (!p) return "";
    if (p.session === "A") {
      return isAr
        ? `قراءة خام (${p.soil_moisture_raw}) أثناء تغيّر استجابة الحساس في الجلسة أ. الحساس يستجيب، لكنه غير معاير بنقطتين (جاف/رطب) لذا لا يُحوَّل إلى نسبة رطوبة ولا يُسمح بالري الآلي.`
        : `Raw ADC ${p.soil_moisture_raw} during Session A response check. The probe responds to contact/environment, but without two-point dry/wet calibration this number cannot be converted to soil % moisture or trigger automatic watering.`;
    }
    return isAr
      ? `قراءة خام (${p.soil_moisture_raw}) ضمن المقطع المستقر (612–613) في الجلسة ب. القيمة مستقرة، لكن غياب المعايرة يوقف التشغيل الآلي ويوجه المزارع لفحص التربة يدوياً.`
      : `Raw ADC ${p.soil_moisture_raw} inside Session B's steady flat section (612–613). The signal is stable with 0 parse errors, but uncalibrated ADC cannot prove how wet the soil is — automatic watering stays held while you check the soil.`;
  };

  return (
    <section
      aria-labelledby="probe-decision-heading"
      data-testid="probe-field-instrument"
      className="rounded-2xl border border-sand-300 bg-[#faf7f0] p-5 shadow-sm dark:border-graphite-700 dark:bg-graphite-900 sm:p-6"
    >
      {/* Top status strip: clearly marks Recorded hardware vs simulated */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-sand-300/80 pb-3 dark:border-graphite-800">
        <div className="flex flex-wrap items-center gap-2">
          <span
            data-testid="recorded-hardware-badge"
            className="inline-flex items-center gap-1.5 rounded-full border border-forest-700/30 bg-forest-50 px-3 py-1 text-xs font-bold text-forest-900 dark:border-emerald-700/50 dark:bg-emerald-950/50 dark:text-emerald-200"
          >
            <Cpu className="h-3.5 w-3.5" />
            {isAr ? "أجهزة مسجّلة" : "Recorded hardware"}
          </span>
          <span className="font-mono text-xs text-graphite-700 dark:text-sand-300">
            Arduino Uno • COM6 • 115200 baud • {summary?.received_packets ?? 34}{" "}
            {isAr ? "حزمة (0 أخطاء)" : "packets (0 errors)"}
          </span>
        </div>
        <span className="rounded-full border border-amber-400/70 bg-amber-50 px-2.5 py-0.5 font-mono text-[11px] font-bold text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200">
          {isAr ? "الحساس غير معاير" : "UNCALIBRATED PROBE"}
        </span>
      </div>

      {/* Phone-first layout: Decision + Next Actions ALWAYS come before the chart */}
      <div className="mt-4 grid gap-6 lg:grid-cols-12 lg:items-start">
        <div className="space-y-4 lg:col-span-5">
          <div>
            <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-forest-700 dark:text-emerald-300">
              {isAr ? "قرار الحقل الفوري • المنطقة ب (الطماطم)" : "Field Decision • Zone B (Tomatoes)"}
            </p>
            <h1
              id="probe-decision-heading"
              className="mt-1.5 text-2xl font-extrabold leading-tight tracking-tight text-forest-900 dark:text-sand-50 sm:text-3xl"
            >
              {isAr
                ? "قرأ الحساس 613. هل نسقي الآن؟"
                : "The probe read 613. Should we water?"}
            </h1>
            <p className="mt-2.5 text-base font-semibold leading-relaxed text-graphite-900 dark:text-sand-100">
              {isAr
                ? "افحص التربة أولاً. استجاب الحساس، لكنه لم يُعاير بعد ليخبرنا بمدى رطوبة التربة."
                : "Check the soil first. This probe responded, but it hasn’t been calibrated to tell us how wet the soil is."}
            </p>
          </div>

          {/* Explicit safety note: held automation != leave crop dry */}
          <div className="rounded-xl border border-amber-300 bg-amber-50/90 p-3.5 text-xs leading-relaxed text-amber-950 dark:border-amber-800/70 dark:bg-amber-950/30 dark:text-amber-100">
            <div className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300" />
              <div>
                <span className="font-bold">
                  {isAr
                    ? "تم إيقاف الري الآلي مؤقتاً — لا يعني هذا ترك المحصول دون ماء."
                    : "Automatic watering is held — never read this as advice to leave the crop without water."}
                </span>{" "}
                {isAr
                  ? "تحقق من رطوبة التربة يدوياً عند جذور الطماطم، ثم أكمل معايرة النقطتين (جاف/رطب) عبر COM6."
                  : "Inspect the root zone by hand, apply conservative manual irrigation if dry, then run two-point dry/wet calibration on COM6."}
              </div>
            </div>
          </div>

          {/* Key raw snapshot units */}
          <dl className="grid grid-cols-3 gap-2 font-mono text-xs">
            <div className="rounded-xl border border-sand-300 bg-white p-2.5 dark:border-graphite-700 dark:bg-graphite-800">
              <dt className="text-[10px] uppercase text-graphite-700 dark:text-sand-400">
                {isAr ? "قراءة ADC خام" : "Raw Soil ADC"}
              </dt>
              <dd className="mt-0.5 text-base font-extrabold text-forest-900 dark:text-sand-50">
                613
              </dd>
              <dd className="text-[10px] text-amber-800 dark:text-amber-300">
                {isAr ? "غير معاير" : "Not % VWC"}
              </dd>
            </div>
            <div className="rounded-xl border border-sand-300 bg-white p-2.5 dark:border-graphite-700 dark:bg-graphite-800">
              <dt className="text-[10px] uppercase text-graphite-700 dark:text-sand-400">
                {isAr ? "حرارة الهواء" : "Air Temp"}
              </dt>
              <dd className="mt-0.5 text-base font-extrabold text-forest-900 dark:text-sand-50">
                26.7°C
              </dd>
              <dd className="text-[10px] text-graphite-700 dark:text-sand-400">
                RH 64%
              </dd>
            </div>
            <div className="rounded-xl border border-sand-300 bg-white p-2.5 dark:border-graphite-700 dark:bg-graphite-800">
              <dt className="text-[10px] uppercase text-graphite-700 dark:text-sand-400">
                {isAr ? "عجز البخار VPD" : "Air VPD"}
              </dt>
              <dd className="mt-0.5 text-base font-extrabold text-forest-900 dark:text-sand-50">
                1.26 kPa
              </dd>
              <dd className="text-[10px] text-graphite-700 dark:text-sand-400">
                {isAr ? "مسجّل" : "Recorded"}
              </dd>
            </div>
          </dl>

          {/* Primary & Secondary Actions */}
          <div className="flex flex-wrap gap-2.5 pt-1">
            <button
              type="button"
              onClick={handleStartReplay}
              data-testid="replay-sensor-run-btn"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-forest-800 px-4 py-2.5 text-sm font-bold text-sand-50 shadow-sm transition hover:bg-forest-700 focus:outline-none focus:ring-2 focus:ring-forest-700 focus:ring-offset-2"
            >
              {isReplaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
              {isReplaying
                ? isAr
                  ? "إيقاف إعادة التشغيل"
                  : "Pause sensor replay"
                : isAr
                ? "إعادة تشغيل قراءات الحساس"
                : "Replay the sensor run"}
            </button>

            <button
              type="button"
              onClick={onCompareClick}
              data-testid="compare-irrigation-plans-btn"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-forest-800/30 bg-white px-4 py-2.5 text-sm font-bold text-forest-900 transition hover:bg-sand-100 focus:outline-none focus:ring-2 focus:ring-forest-700 focus:ring-offset-2 dark:border-graphite-600 dark:bg-graphite-800 dark:text-sand-50 dark:hover:bg-graphite-700"
            >
              <ArrowDown className="h-4 w-4" />
              {isAr ? "قارن خطط الري" : "Compare irrigation plans"}
            </button>

            <Link
              href="/hardware-setup"
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-sand-300 bg-sand-50 px-3.5 py-2 text-xs font-semibold text-graphite-800 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-200"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              {isAr ? "معايرة COM6" : "COM6 Calibration"}
            </Link>
          </div>
        </div>

        {/* Right / Below on mobile: Interactive real recorded trace */}
        <div
          ref={traceRef}
          className="min-w-0 rounded-2xl border border-sand-300 bg-white p-4 shadow-sm dark:border-graphite-700 dark:bg-graphite-950 lg:col-span-7"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-forest-900 dark:text-sand-50">
                {isAr
                  ? "المسار الحقيقي لقراءات Arduino COM6 (يشمل المقطع الثابت)"
                  : "Actual Arduino COM6 Trace (Including Flat Section)"}
              </h2>
              <p className="text-[11px] text-graphite-700 dark:text-sand-400">
                {isAr
                  ? "اضغط أو انقر على أي حزمة أو استخدم الأسهم (← →) لفحص القراءة الخام والوقت والتفسير."
                  : "Tap, click, or use Left/Right arrow keys to inspect any recorded packet."}
              </p>
            </div>
            <span className="rounded-md bg-forest-50 px-2 py-0.5 font-mono text-[11px] font-bold text-forest-900 dark:bg-emerald-950/50 dark:text-emerald-200">
              {isAr ? "أجهزة مسجّلة" : "Recorded hardware"}
            </span>
          </div>

          {loadError ? (
            <div className="mt-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
              {loadError}
            </div>
          ) : packets.length === 0 ? (
            <div className="mt-3 h-44 animate-pulse rounded-xl bg-sand-100 dark:bg-graphite-800" />
          ) : (
            <>
              {/* Interactive SVG Trace */}
              <div
                tabIndex={0}
                role="region"
                aria-label={
                  isAr
                    ? "مخطط قراءات الحساس المسجلة — استخدم الأسهم لاختيار حزمة"
                    : "Recorded soil probe ADC trace — use Left and Right arrow keys to select a packet"
                }
                onKeyDown={handleKeyDown}
                data-testid="probe-trace-interactive"
                className="mt-3 rounded-xl border border-sand-200 bg-[#fbfaf6] p-2 focus:outline-none focus:ring-2 focus:ring-forest-700 dark:border-graphite-800 dark:bg-graphite-900"
              >
                <svg
                  viewBox={`0 0 ${W} ${H}`}
                  className="h-auto w-full select-none"
                  role="img"
                  aria-label={
                    isAr
                      ? "مسار ADC خام للحساس من 528 إلى 613 متضمناً المقطع المستقر عند 612-613"
                      : "Raw soil ADC trace from 528 to 613 including flat steady section at 612 to 613"
                  }
                >
                  {/* Horizontal reference gridlines */}
                  {[520, 560, 600, 620].map((val) => (
                    <g key={val}>
                      <line
                        x1={PAD_L}
                        y1={yFor(val)}
                        x2={W - PAD_R}
                        y2={yFor(val)}
                        stroke="#d6cfc2"
                        strokeDasharray="3 3"
                        strokeWidth="1"
                      />
                      <text
                        x={PAD_L - 6}
                        y={yFor(val) + 3.5}
                        textAnchor="end"
                        fontSize="10"
                        fill="#525a55"
                        fontFamily="monospace"
                      >
                        {val}
                      </text>
                    </g>
                  ))}

                  {/* Shaded annotation for Session B flat section (indices 5..19) */}
                  {packets.length > 6 && (
                    <g>
                      <rect
                        x={xFor(5) - 4}
                        y={PAD_T}
                        width={xFor(packets.length - 1) - xFor(5) + 8}
                        height={plotH}
                        fill="#2d6a4f"
                        fillOpacity="0.06"
                        rx="4"
                      />
                      <text
                        x={(xFor(5) + xFor(packets.length - 1)) / 2}
                        y={PAD_T + 12}
                        textAnchor="middle"
                        fontSize="9.5"
                        fill="#1b4332"
                        fontWeight="bold"
                      >
                        {isAr ? "المقطع المستقر: 612–613 (الجلسة ب)" : "Flat section: 612–613 (Session B, timestamped)"}
                      </text>
                    </g>
                  )}

                  {/* Session A label */}
                  <text
                    x={(xFor(0) + xFor(4)) / 2}
                    y={H - 8}
                    textAnchor="middle"
                    fontSize="9"
                    fill="#525a55"
                  >
                    {isAr ? "الجلسة أ (استجابة)" : "Session A (response)"}
                  </text>
                  <text
                    x={(xFor(5) + xFor(packets.length - 1)) / 2}
                    y={H - 8}
                    textAnchor="middle"
                    fontSize="9"
                    fill="#525a55"
                  >
                    {isAr ? "الجلسة ب (15 حزمة متتابعة)" : "Session B (15 timestamped NDJSON frames)"}
                  </text>

                  {/* Actual recorded trace polyline */}
                  <polyline
                    points={polylinePts}
                    fill="none"
                    stroke="#1b4332"
                    strokeWidth="2.5"
                    strokeLinejoin="round"
                  />

                  {/* Clickable / tappable packet points */}
                  {packets.map((p, i) => {
                    const cx = xFor(i);
                    const cy = yFor(p.soil_moisture_raw);
                    const isSelected = i === selectedIdx;
                    return (
                      <g
                        key={`${p.session}-${p.sequence_id}-${i}`}
                        onClick={() => {
                          setIsReplaying(false);
                          setSelectedIdx(i);
                        }}
                        className="cursor-pointer"
                      >
                        {/* Large invisible touch target */}
                        <circle cx={cx} cy={cy} r={13} fill="transparent" />
                        <circle
                          cx={cx}
                          cy={cy}
                          r={isSelected ? 6.5 : 3.8}
                          fill={isSelected ? "#c85a32" : p.session === "A" ? "#2d6a4f" : "#1b4332"}
                          stroke="#ffffff"
                          strokeWidth={isSelected ? 2 : 1.2}
                        />
                      </g>
                    );
                  })}
                </svg>
              </div>

              {/* Accessible range & quick packet controls for touch/keyboard */}
              <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setIsReplaying(false);
                      setSelectedIdx((i) => Math.max(0, i - 1));
                    }}
                    disabled={selectedIdx === 0}
                    className="rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1 text-xs font-semibold text-forest-900 hover:bg-sand-200 disabled:opacity-40 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
                  >
                    {isAr ? "السابق" : "Prev"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setIsReplaying(false);
                      setSelectedIdx((i) => Math.min(packets.length - 1, i + 1));
                    }}
                    disabled={selectedIdx === packets.length - 1}
                    className="rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1 text-xs font-semibold text-forest-900 hover:bg-sand-200 disabled:opacity-40 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
                  >
                    {isAr ? "التالي" : "Next"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setIsReplaying(false);
                      const idx613 = packets.findIndex((p) => p.soil_moisture_raw === 613);
                      setSelectedIdx(idx613 >= 0 ? idx613 : 0);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-sand-300 bg-white px-2.5 py-1 text-xs font-semibold text-graphite-700 hover:bg-sand-100 dark:border-graphite-700 dark:bg-graphite-900 dark:text-sand-300"
                  >
                    <RotateCcw className="h-3 w-3" />
                    ADC 613
                  </button>
                </div>

                <label className="flex flex-1 items-center gap-2 text-[11px] font-mono text-graphite-700 dark:text-sand-300 sm:max-w-[220px]">
                  <span className="sr-only">
                    {isAr ? "اختر رقم الحزمة المسجلة" : "Select recorded packet"}
                  </span>
                  <input
                    type="range"
                    min={0}
                    max={packets.length - 1}
                    value={selectedIdx}
                    onChange={(e) => {
                      setIsReplaying(false);
                      setSelectedIdx(Number(e.target.value));
                    }}
                    aria-label={isAr ? "شريط اختيار الحزمة" : "Recorded packet selector"}
                    className="w-full accent-forest-700"
                  />
                  <span className="shrink-0">
                    {selectedIdx + 1}/{packets.length}
                  </span>
                </label>
              </div>

              {/* Selected packet readout: raw value + available timestamp + interpretation */}
              {activePacket && (
                <div
                  data-testid="selected-packet-readout"
                  className="mt-3 rounded-xl border border-sand-300 bg-sand-50/80 p-3 text-xs dark:border-graphite-700 dark:bg-graphite-900/80"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
                    <span className="font-bold text-forest-900 dark:text-sand-50">
                      {isAr
                        ? `الجلسة ${activePacket.session} • حزمة #${activePacket.sequence_id}`
                        : `Session ${activePacket.session} • Packet #${activePacket.sequence_id}`}
                    </span>
                    <span className="rounded bg-white px-2 py-0.5 font-bold text-terracotta-600 border border-sand-300 dark:bg-graphite-800 dark:border-graphite-700 dark:text-orange-300">
                      ADC {activePacket.soil_moisture_raw} ({activePacket.sensor_quality})
                    </span>
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-graphite-700 dark:text-sand-300">
                    <span>
                      <strong>{isAr ? "الوقت:" : "Timestamp:"}</strong>{" "}
                      {formatPacketTimestamp(activePacket.received_at, activePacket.uptime_ms, isAr)}
                    </span>
                    {activePacket.air_temperature_c !== null && (
                      <span>
                        <strong>{isAr ? "الهواء:" : "Air:"}</strong> {activePacket.air_temperature_c}°C /{" "}
                        {activePacket.air_humidity_percent}% RH
                      </span>
                    )}
                  </div>
                  <p className="mt-2 leading-relaxed text-graphite-800 dark:text-sand-200">
                    {packetInterpretation(activePacket)}
                  </p>
                </div>
              )}

              <p className="mt-2 text-[11px] text-graphite-700 dark:text-sand-400">
                {isAr
                  ? `ملخص الجلسة الموثّق على COM6: 34 حزمة مستقبَلة دون تكرار أو أخطاء قراءة (20 حزمة فردية محفوظة في ملف العرض أعلاه).`
                  : `Verified COM6 summary: 34 packets received with 0 duplicates and 0 parse errors (20 individual packets exported in the replay trace above).`}
              </p>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
