import { Lang } from "./i18n";

export function formatWaterLiters(v: number | null | undefined, lang: Lang): string {
  if (typeof v === "number" && Number.isFinite(v)) {
    return lang === "ar" ? `${v} لتر` : `${v} L`;
  }
  return lang === "ar" ? "غير مقاس بعد" : "Not metered";
}

export function formatCount(v: number | null | undefined, lang: Lang): string {
  if (typeof v === "number" && Number.isFinite(v)) {
    return String(v);
  }
  return lang === "ar" ? "غير مسجل" : "Not recorded";
}

export function formatMoistureReading(
  moisturePct: number | null | undefined,
  rawAdc: number | null | undefined,
  lang: Lang
): string {
  if (typeof moisturePct === "number" && Number.isFinite(moisturePct)) {
    return `${moisturePct}%`;
  }
  if (typeof rawAdc === "number" && Number.isFinite(rawAdc)) {
    return lang === "ar"
      ? `غير معاير (ADC ${rawAdc})`
      : `Uncalibrated (ADC ${rawAdc})`;
  }
  return lang === "ar" ? "غير مقاس" : "Not measured";
}

export function formatEventTimestamp(
  raw: string | number | null | undefined,
  lang: Lang
): string {
  if (raw === null || raw === undefined || raw === "") {
    return lang === "ar" ? "الوقت غير مسجل" : "Time not recorded";
  }
  const d = new Date(raw);
  if (Number.isNaN(d.getTime())) {
    return lang === "ar" ? "الوقت غير مسجل" : "Time not recorded";
  }
  try {
    return d.toLocaleString(lang === "ar" ? "ar-AE" : "en-GB", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: "UTC",
      timeZoneName: "short",
    });
  } catch {
    return d.toISOString().slice(0, 16).replace("T", " ") + " UTC";
  }
}

export type RecommendationWorkflow =
  | "IRRIGATION"
  | "LEAF_SCREENING"
  | "CALIBRATION"
  | "SOIL_SAMPLE";

export function resolveRecommendationWorkflow(rec: {
  action_type?: string;
  title_en?: string;
  detail_en?: string;
}): RecommendationWorkflow {
  const rawType = (rec.action_type || "").toUpperCase();
  if (rawType === "IRRIGATION" || rawType === "IRRIGATE") return "IRRIGATION";
  if (rawType === "LEAF_SCREENING" || rawType === "PLANT_INSPECTION" || rawType === "VISION") {
    return "LEAF_SCREENING";
  }
  if (rawType === "CALIBRATION" || rawType === "HARDWARE_SETUP") return "CALIBRATION";
  if (rawType === "SOIL_SAMPLE") return "SOIL_SAMPLE";

  const text = `${rec.title_en || ""} ${rec.detail_en || ""}`.toLowerCase();
  if (text.includes("leaf") || text.includes("tomato") && text.includes("screen") || text.includes("onnx") || text.includes("/plant-health")) {
    return "LEAF_SCREENING";
  }
  if (text.includes("calibrat") || text.includes("com6")) {
    return "CALIBRATION";
  }
  if (text.includes("irrigat") || text.includes("water")) {
    return "IRRIGATION";
  }
  return "SOIL_SAMPLE";
}
