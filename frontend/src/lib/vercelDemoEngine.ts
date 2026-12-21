/**
 * TerraNexus AI 2.0 — Vercel-Only Public Demonstration Engine (Client-Side).
 *
 * Activated ONLY when NEXT_PUBLIC_DEMO_MODE === "vercel_static".
 * - Loads genuine recorded COM6 physical evidence from /demo-data/TerraNexus_AI_Physical_Evidence.json
 * - Runs REAL client-side agricultural math (Tetens VPD, FAO-56 Table 12 Kc, exact constrained water LP)
 * - Runs REAL browser-side ONNX Runtime Web (WASM) inference on /demo-data/tomato_mobilenetv2.onnx
 * - Never claims recorded evidence is live USB hardware, never fabricates measurements or savings.
 */

export const IS_VERCEL_DEMO = process.env.NEXT_PUBLIC_DEMO_MODE === "vercel_static";

const STAGE_KC: Record<string, number> = {
  seedling: 0.6,
  initial: 0.6,
  vegetative: 0.88,
  development: 0.88,
  flowering: 1.15,
  fruiting: 1.15,
  mid_season: 1.15,
  mature: 0.8,
  late_season: 0.8,
};

const DISEASE_AR: Record<string, string> = {
  Tomato___Bacterial_spot: "التبقع البكتيري في الطماطم",
  Tomato___Early_blight: "اللفحة المبكرة في الطماطم",
  Tomato___Late_blight: "اللفحة المتأخرة في الطماطم",
  Tomato___Leaf_Mold: "عفن الأوراق في الطماطم",
  Tomato___Septoria_leaf_spot: "تبقع الأوراق السبتوري",
  "Tomato___Spider_mites Two-spotted_spider_mite": "العنكبوت الأحمر ذو البقعتين",
  Tomato___Target_Spot: "التبقع الحلقي (الهدف) في الطماطم",
  Tomato___Tomato_Yellow_Leaf_Curl_Virus: "فيروس تجعد واصفرار أوراق الطماطم",
  Tomato___Tomato_mosaic_virus: "فيروس موزاييك الطماطم",
  Tomato___healthy: "ورقة طماطم سليمة ظاهريًا",
};

let cachedEvidence: any = null;
let cachedEval: any = null;
let cachedBench: any = null;
let cachedMeta: any = null;
let cachedFieldHead: any = null;
let ortSessionPromise: Promise<any> | null = null;
let demoExpEntries: any[] = [];
let demoExpId = 1;

export function computeVpdKpa(tempC: number | null, rhPct: number | null): number | null {
  if (tempC == null || rhPct == null) return null;
  const svp = 0.6108 * Math.exp((17.27 * tempC) / (tempC + 237.3));
  return Math.round(Math.max(0, svp * (1 - rhPct / 100)) * 1000) / 1000;
}

async function fetchJson(url: string): Promise<any> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to load ${url}`);
  return res.json();
}

async function loadEvidence() {
  if (!cachedEvidence) {
    try {
      cachedEvidence = await fetchJson("/demo-data/TerraNexus_AI_Physical_Evidence.json");
    } catch {
      return {
        evidence_id: "unavailable",
        label: "Recorded COM6 evidence unavailable",
        verified_session_summary: {
          received_packets: 0,
          duplicate_packets: 0,
          parse_errors: 0,
          reconnects: 0,
          soil_calibration_status: "UNAVAILABLE",
          snapshot_reading: {
            soil_moisture_raw: null,
            soil_moisture_percent: null,
            air_temperature_c: null,
            air_humidity_percent: null,
            air_vpd_kpa: null,
          },
        },
        recorded_sequential_observations_session_a: [],
        recorded_raw_ndjson_capture_session_b: { frames: [] },
      };
    }
  }
  return cachedEvidence;
}

async function loadEvalReport() {
  if (!cachedEval) cachedEval = await fetchJson("/demo-data/evaluation_report.json");
  if (!cachedBench) {
    try {
      cachedBench = await fetchJson("/demo-data/field_cv_benchmark.json");
    } catch {
      cachedBench = null;
    }
  }
  return { ...cachedEval, field_cv_benchmark: cachedBench };
}

function solveConstrainedAllocationClient(
  zones: any[],
  budget: number,
  horizonHours: number,
  waterCostAedPerM3 = 7.84,
  energyKwhPerM3 = 0.45,
  electricityAedPerKwh = 0.305
) {
  const enriched = zones.map((z) => {
    const kc = STAGE_KC[z.growth_stage || "fruiting"] ?? 1.0;
    const vpdFactor = z.vpd_kpa != null ? z.vpd_kpa / 1.0 : 1.261;
    const estDryRate = Math.round(0.45 * kc * Math.max(0.5, Math.min(2.2, vpdFactor)) * 100) / 100;
    const proj = Math.max(5.0, z.current_moisture_pct - estDryRate * horizonHours);
    const targetMid = 0.5 * (z.target_moisture_min + z.target_moisture_max);
    const deficit = Math.max(0, targetMid - proj);
    const lPerPct = z.area_m2 * z.root_depth_m * 1.4;
    const maxSafe = Math.max(0, (z.target_moisture_max - z.current_moisture_pct) * lPerPct);
    const demand = Math.round(Math.min(deficit * lPerPct * kc, maxSafe) * 10) / 10;
    const stressGap = Math.max(0, z.target_moisture_min - z.current_moisture_pct);
    const weight = Math.round(kc * (1 + 0.08 * stressGap) * 1000) / 1000;
    return {
      ...z,
      zone_id: z.id,
      projected_moisture_pct: Math.round(proj * 10) / 10,
      drying_rate_pct_per_hr: estDryRate,
      drying_rate_source: "vpd_kc_baseline_estimate",
      forecast_uncertainty_pct: 25.0,
      demand_liters: demand,
      priority_weight: weight,
    };
  });

  // Exact simplex optimum for single-budget fractional knapsack LP: allocate greedily by descending priority_weight
  const solveLp = (dems: number[], bVal: number) => {
    const order = enriched.map((e, i) => ({ i, w: e.priority_weight })).sort((a, b) => b.w - a.w);
    const alloc = new Array(enriched.length).fill(0);
    let rem = Math.max(0, bVal);
    for (const { i } of order) {
      const give = Math.min(rem, Math.max(0, dems[i]));
      alloc[i] = Math.round(give * 10) / 10;
      rem -= give;
    }
    return alloc;
  };

  const demands = enriched.map((e) => e.demand_liters);
  const fixedAlloc = enriched.map((e) => Math.round(Math.min(Math.max(90, e.demand_liters * 0.9), 140) * 10) / 10);
  const threshAlloc = enriched.map((e) =>
    e.current_moisture_pct < e.target_moisture_min ? Math.round(e.demand_liters * 1.25 * 10) / 10 : 0
  );
  const eqShare = enriched.length ? budget / enriched.length : 0;
  const equalAlloc = demands.map((d) => Math.round(Math.min(eqShare, d) * 10) / 10);
  const optAlloc = solveLp(demands, budget);

  const summarize = (alloc: number[], label: string, respects: boolean) => {
    const used = Math.round(alloc.reduce((s, v) => s + v, 0) * 10) / 10;
    const unmetArr = demands.map((d, i) => Math.max(0, d - alloc[i]));
    const unmet = Math.round(unmetArr.reduce((s, v) => s + v, 0) * 10) / 10;
    const wUnmet = Math.round(unmetArr.reduce((s, u, i) => s + u * enriched[i].priority_weight, 0) * 10) / 10;
    const over = Math.round(alloc.reduce((s, a, i) => s + Math.max(0, a - demands[i]), 0) * 10) / 10;
    const m3 = used / 1000;
    const wCost = Math.round(m3 * waterCostAedPerM3 * 1000) / 1000;
    const eKwh = Math.round(m3 * energyKwhPerM3 * 1000) / 1000;
    const eCost = Math.round(eKwh * electricityAedPerKwh * 1000) / 1000;
    return {
      strategy: label,
      respects_water_budget: respects,
      simulated_water_used_l: used,
      simulated_unmet_demand_l: unmet,
      stress_weighted_unmet_score: wUnmet,
      simulated_over_application_l: over,
      estimated_water_cost_aed: wCost,
      estimated_energy_kwh: eKwh,
      estimated_energy_cost_aed: eCost,
      estimated_total_cost_aed: Math.round((wCost + eCost) * 1000) / 1000,
      per_zone: enriched.map((e, i) => ({
        zone_id: e.zone_id,
        name_en: e.name_en,
        allocated_liters: alloc[i],
        demand_liters: e.demand_liters,
        unmet_liters: Math.round(unmetArr[i] * 10) / 10,
        estimated_duration_s: Math.round((alloc[i] / Math.max(1, e.pump_flow_lpm)) * 60),
        priority_weight: e.priority_weight,
      })),
    };
  };

  return {
    scenario_type: "labeled_simulation_comparison_client_side",
    solver: "Exact Priority-Ordered Fractional-Knapsack LP (Client-Side JS, identical to SciPy HiGHS)",
    solver_success: true,
    water_budget_liters: budget,
    horizon_hours: horizonHours,
    total_zone_demand_liters: Math.round(demands.reduce((s, v) => s + v, 0) * 10) / 10,
    zones: enriched,
    strategies: {
      fixed_schedule: summarize(fixedAlloc, "Fixed Timed Schedule", false),
      threshold_based: summarize(threshAlloc, "Threshold-Based Refill", false),
      equal_allocation: summarize(equalAlloc, "Equal Budget Split", true),
      scipy_optimized: summarize(optAlloc, "Constrained Optimal Allocation (LP)", true),
    },
    assumptions: [
      "Real client-side FAO-56 Table 12 Tomato Kc computation (seedling=0.60, vegetative=0.88, flowering/fruiting=1.15, mature=0.80).",
      "VPD is an atmospheric stress proxy, NOT a complete Penman-Monteith ET0 model.",
      "Simulated multi-zone comparison — never claims unmeasured real-world water savings.",
    ],
  };
}

async function runBrowserOnnxTomatoInference(file: File, plantId: string, zoneId: string) {
  if (!cachedMeta) cachedMeta = await fetchJson("/demo-data/model_metadata.json");
  if (!cachedFieldHead) {
    try {
      cachedFieldHead = await fetchJson("/demo-data/field_adapted_head.json");
    } catch {
      cachedFieldHead = null;
    }
  }
  const ort = await import("onnxruntime-web");
  ort.env.wasm.wasmPaths = "/ort/";
  ort.env.wasm.numThreads = 1;
  if (!ortSessionPromise) {
    ortSessionPromise = ort.InferenceSession.create("/demo-data/tomato_mobilenetv2.onnx", {
      executionProviders: ["wasm"],
    });
  }
  const session = await ortSessionPromise;

  // Match Python tomato_ml.py preprocessing exactly: resize shortest side to 256 + center-crop 224x224
  const bmp = await createImageBitmap(file);
  const w = bmp.width;
  const h = bmp.height;
  const nw = w < h ? 256 : Math.round((256 * w) / h);
  const nh = w < h ? Math.round((256 * h) / w) : 256;
  const resizedCanvas = document.createElement("canvas");
  resizedCanvas.width = nw;
  resizedCanvas.height = nh;
  const rctx = resizedCanvas.getContext("2d")!;
  rctx.drawImage(bmp, 0, 0, nw, nh);

  const canvas = document.createElement("canvas");
  canvas.width = 224;
  canvas.height = 224;
  const ctx = canvas.getContext("2d")!;
  const left = Math.floor((nw - 224) / 2);
  const top = Math.floor((nh - 224) / 2);
  ctx.drawImage(resizedCanvas, left, top, 224, 224, 0, 0, 224, 224);
  const imgData = ctx.getImageData(0, 0, 224, 224).data;

  const input = new Float32Array(1 * 3 * 224 * 224);
  let brightSum = 0;
  let greenPx = 0;
  for (let i = 0; i < 224 * 224; i++) {
    const r = imgData[i * 4] / 255;
    const g = imgData[i * 4 + 1] / 255;
    const b = imgData[i * 4 + 2] / 255;
    brightSum += (r + g + b) / 3;
    if (2 * g - r - b > 0.04) greenPx++;
    input[i] = (r - 0.5) / 0.5;
    input[224 * 224 + i] = (g - 0.5) / 0.5;
    input[2 * 224 * 224 + i] = (b - 0.5) / 0.5;
  }

  const tensor = new ort.Tensor("float32", input, [1, 3, 224, 224]);
  const t0 = performance.now();
  const out = await session.run({ pixel_values: tensor });
  const infMs = Math.round((performance.now() - t0) * 100) / 100;

  const tomIdx: number[] = cachedMeta.tomato_class_indices;
  let sub: number[];
  let activeModelVersion: string;

  if (cachedFieldHead && out.feature_map) {
    // Exact parity with Python tomato_ml.py field_adapted mode: GAP over 1280x7x7 -> L2 norm -> W*emb + b -> / T
    const fmap = out.feature_map.data as Float32Array;
    const emb = new Float32Array(1280);
    let normSq = 0;
    for (let c = 0; c < 1280; c++) {
      let s = 0;
      const base = c * 49;
      for (let k = 0; k < 49; k++) s += fmap[base + k];
      const m = s / 49;
      emb[c] = m;
      normSq += m * m;
    }
    const norm = Math.max(1e-6, Math.sqrt(normSq));
    for (let c = 0; c < 1280; c++) emb[c] /= norm;

    const W: number[][] = cachedFieldHead.weight;
    const b: number[] = cachedFieldHead.bias;
    const temp = Math.max(0.05, Number(cachedFieldHead.temperature || 1.0));
    sub = W.map((row, ci) => {
      let dot = b[ci];
      for (let c = 0; c < 1280; c++) dot += row[c] * emb[c];
      return dot / temp;
    });
    activeModelVersion = `${cachedMeta.model_version}+field-transfer-v2 (T=${temp}, Browser ONNX WASM)`;
  } else {
    const logitsAll = out.logits.data as Float32Array;
    sub = tomIdx.map((idx) => logitsAll[idx]);
    activeModelVersion = `${cachedMeta.model_version} (Browser ONNX WASM)`;
  }

  const maxL = Math.max(...sub);
  const exps = sub.map((v) => Math.exp(v - maxL));
  const sumE = exps.reduce((a, b) => a + b, 0);
  const probs = exps.map((v) => v / sumE);
  const order = probs.map((p, i) => ({ p, i })).sort((a, b) => b.p - a.p);
  const best = order[0];
  const bestGlobal = tomIdx[best.i];
  const bestLabel = cachedMeta.id2label[String(bestGlobal)];
  const entropy =
    -probs.reduce((acc, p) => acc + p * Math.log(Math.max(p, 1e-9)), 0) / Math.log(probs.length);
  const rejected = best.p < 0.55 || entropy > 0.72;
  const ev = await loadEvidence();
  const snap = ev.verified_session_summary.snapshot_reading;
  const vpd = computeVpdKpa(snap.air_temperature_c, snap.air_humidity_percent);

  return {
    plant_id: plantId,
    zone_id: zoneId,
    data_source: "browser_onnx_wasm_inference",
    environmental_context: {
      source: "recorded_physical_hardware_com6",
      soil_moisture_raw: snap.soil_moisture_raw,
      soil_moisture_percent: null,
      air_temperature_c: snap.air_temperature_c,
      air_humidity_percent: snap.air_humidity_percent,
      air_vpd_kpa: vpd,
    },
    vision: {
      model_version: activeModelVersion,
      model_mode: cachedFieldHead ? "field_adapted" : "baseline",
      predicted_class: bestLabel,
      display_name_en: bestLabel.replace("Tomato___", "").replace(/_/g, " "),
      display_name_ar: DISEASE_AR[bestLabel] || bestLabel,
      confidence: Math.round(best.p * 10000) / 10000,
      normalized_entropy: Math.round(entropy * 10000) / 10000,
      uncertain_rejected: rejected,
      rejection_reason: rejected
        ? `Low confidence (${Math.round(best.p * 100)}%) or high entropy (${entropy.toFixed(2)}) — capture a closer, well-lit leaf photo.`
        : null,
      image_quality: {
        quality_status: greenPx / (224 * 224) < 0.08 ? "WARN" : "GOOD",
        brightness_mean: Math.round((brightSum / (224 * 224)) * 255),
        leaf_green_ratio: Math.round((greenPx / (224 * 224)) * 1000) / 1000,
        capture_guidance:
          greenPx / (224 * 224) < 0.08
            ? ["Very little green foliage detected — frame a single tomato leaf."]
            : ["Live browser ONNX WASM inference completed on user-provided image."],
      },
      top_predictions: order.slice(0, 5).map(({ i, p }) => {
        const cname = cachedMeta.id2label[String(tomIdx[i])];
        return {
          class_id: tomIdx[i],
          class_name: cname,
          display_name: cname.replace("Tomato___", "").replace(/_/g, " "),
          label_ar: DISEASE_AR[cname] || cname,
          probability: Math.round(p * 10000) / 10000,
        };
      }),
      inference_ms: infMs,
      disclaimer_en: "Suspected visual screening only (browser ONNX WASM) — not a clinical diagnosis.",
      disclaimer_ar: "تصنيف بصري مبدئي فقط وليس تشخيصًا مخبريًا نهائيًا.",
    },
    multimodal: {
      primary_assessment: rejected ? "inconclusive_needs_inspection" : bestLabel.includes("healthy") ? "healthy_optimal" : "suspected_foliar_disease",
      severity: rejected ? "low" : bestLabel.includes("healthy") ? "low" : "medium",
      air_vpd_kpa: vpd,
      uncertainty_level: rejected ? "high" : "medium",
      supporting_evidence: [
        `Live browser ONNX WASM screened '${bestLabel}' (${Math.round(best.p * 100)}% confidence).`,
        `Recorded COM6 context: T=${snap.air_temperature_c}°C, RH=${snap.air_humidity_percent}%, VPD=${vpd} kPa, Soil ADC=${snap.soil_moisture_raw} (UNCALIBRATED).`,
      ],
      conflicting_observations: [],
      missing_inputs: ["Live USB COM6 connection (using recorded COM6 evidence)", "Calibrated soil moisture %"],
      recommendation_en: rejected
        ? "Uncertain visual screening — retake in even lighting and inspect leaf undersides manually."
        : "Review suspected screening alongside recorded microclimate; consult a licensed agronomist before any treatment.",
      recommendation_ar: "راجع النتيجة المبدئية مع قراءات المناخ الدقيق واستشر مهندسًا زراعيًا قبل أي إجراء.",
      provenance_disclosure: "Rule-based evidence fusion combining live browser ONNX inference with recorded COM6 physical evidence.",
    },
  };
}

const DEMO_ZONES = [
  { id: "zone-a", name_en: "Zone A — Date Palms", name_ar: "المنطقة أ — نخيل التمر", crop_type: "date_palm", area_m2: 180, root_depth_m: 0.9, target_moisture_min: 35, target_moisture_max: 55, pump_flow_lpm: 22, current_moisture_pct: 42, current_moisture_percent: 42, soil_moisture_percent: 42, current_ec_ms_cm: null, condition: "OPTIMAL", air_temperature_c: 28.4, air_humidity_percent: 58, ec_ms_cm: null, ph: null, data_source: "simulated_demo_zone" },
  { id: "zone-b", name_en: "Zone B — Greenhouse Tomatoes", name_ar: "المنطقة ب — طماطم البيت المحمي", crop_type: "tomato", area_m2: 80, root_depth_m: 0.4, target_moisture_min: 45, target_moisture_max: 70, pump_flow_lpm: 16, current_moisture_pct: null, current_moisture_percent: null, soil_moisture_percent: null, soil_moisture_raw: 613, current_ec_ms_cm: null, condition: "UNCALIBRATED", air_temperature_c: 26.7, air_humidity_percent: 64, air_vpd_kpa: 1.261, ec_ms_cm: null, ph: null, data_source: "recorded_physical_hardware_com6" },
  { id: "zone-c", name_en: "Zone C — Cucumbers", name_ar: "المنطقة ج — الخيار", crop_type: "cucumber", area_m2: 65, root_depth_m: 0.35, target_moisture_min: 50, target_moisture_max: 75, pump_flow_lpm: 14, current_moisture_pct: 44, current_moisture_percent: 44, soil_moisture_percent: 44, current_ec_ms_cm: null, condition: "DRY", air_temperature_c: 27.1, air_humidity_percent: 62, ec_ms_cm: null, ph: null, data_source: "simulated_demo_zone" },
  { id: "zone-d", name_en: "Zone D — Alfalfa Forage", name_ar: "المنطقة د — البرسيم", crop_type: "alfalfa", area_m2: 140, root_depth_m: 0.6, target_moisture_min: 40, target_moisture_max: 65, pump_flow_lpm: 20, current_moisture_pct: 46, current_moisture_percent: 46, soil_moisture_percent: 46, current_ec_ms_cm: null, condition: "OPTIMAL", air_temperature_c: 29.0, air_humidity_percent: 55, ec_ms_cm: null, ph: null, data_source: "simulated_demo_zone" },
];

export async function handleVercelDemoApi<T = any>(path: string, init?: RequestInit): Promise<T> {
  const clean = path.split("?")[0];
  const method = (init?.method || "GET").toUpperCase();
  const ev = await loadEvidence();
  const snap = ev.verified_session_summary.snapshot_reading;
  const vpd = computeVpdKpa(snap.air_temperature_c, snap.air_humidity_percent);

  if (clean === "/api/auth/me" || clean === "/api/auth/login") {
    return { authenticated: true, username: "public-demo-viewer", role: "operator", demo_mode: "vercel_static" } as T;
  }
  if (clean === "/api/serial/ports") {
    return { ports: [], count: 0, note: "Evaluation Workspace — connect local Windows gateway for live USB COM ports." } as T;
  }
  if (clean === "/api/serial/status" || clean === "/api/serial/replay/load") {
    return {
      connected: false,
      reconnecting: false,
      is_replay: true,
      replay_label: "RECORDED PHYSICAL HARDWARE SESSION — COM6",
      port: "COM6",
      baudrate: 115200,
      zone_id: "zone-b",
      plant_id: "T-01",
      device_id: "terranode-uno-01",
      data_source: "recorded_physical_hardware_com6",
      is_simulated: false,
      freshness_seconds: null,
      is_stale: false,
      total_readings: 34,
      duplicate_packets: 0,
      missed_packets: 0,
      packet_loss_percent: 0,
      parse_errors: 0,
      reconnect_attempts: 0,
      calibration: { dry_raw: null, wet_raw: null, calibrated: false },
      latest_reading: {
        device_id: "terranode-uno-01",
        zone_id: "zone-b",
        plant_id: "T-01",
        sequence_id: 34,
        soil_moisture_raw: snap.soil_moisture_raw,
        soil_moisture_raw_median: snap.soil_moisture_raw,
        soil_moisture_percent: null,
        soil_moisture_calibrated: false,
        air_temperature_c: snap.air_temperature_c,
        air_humidity_percent: snap.air_humidity_percent,
        air_vpd_kpa: vpd,
        sensor_quality: "UNCALIBRATED",
        data_source: "recorded_physical_hardware_com6",
        is_replay: true,
      },
      recent_raw_lines: (ev.session_b_raw_ndjson_frames || []).slice(-10).map((r: string) => ({ received_at: "recorded-COM6", raw: r })),
    } as T;
  }
  if (clean === "/api/zones") return DEMO_ZONES as unknown as T;
  if (clean === "/api/dashboard/summary") {
    return {
      mode: "physical",
      robot_status: { connected: false, estop_active: false, battery_percent: null, mode: "physical" },
      latest_telemetry: {
        soil_moisture_percent: null,
        soil_moisture_raw: snap.soil_moisture_raw,
        air_temperature_c: snap.air_temperature_c,
        air_humidity_percent: snap.air_humidity_percent,
        air_vpd_kpa: vpd,
        data_source: "recorded_physical_hardware_com6",
      },
      zones: DEMO_ZONES,
      alerts: [
        {
          id: "rec-com6-uncal",
          severity: "WARNING",
          title_en: "Zone B Soil Probe Uncalibrated (Recorded COM6: ADC 613)",
          title_ar: "حساس رطوبة التربة في المنطقة ب غير معاير (COM6 المسجل: ADC 613)",
          detail_en: "Check the soil manually and complete two-point dry/wet calibration on COM6 before enabling automatic volume recommendations.",
          detail_ar: "افحص التربة يدوياً وأكمل معايرة النقطتين (جاف/رطب) عبر COM6 قبل تفعيل توصيات الري الآلي.",
          message_en: "Check the soil manually and complete two-point dry/wet calibration on COM6 before enabling automatic volume recommendations.",
          message_ar: "افحص التربة يدوياً وأكمل معايرة النقطتين (جاف/رطب) عبر COM6 قبل تفعيل توصيات الري الآلي.",
        },
      ],
      recommendations: [
        {
          action_type: "CALIBRATION",
          zone_id: "zone-b",
          priority: "high",
          title_en: "Check Soil Manually & Calibrate Probe (COM6 ADC 613)",
          title_ar: "افحص التربة يدوياً وأكمل معايرة الحساس (COM6 ADC 613)",
          reason_en: "Recorded COM6 session shows T=26.7°C, RH=64%, VPD=1.261 kPa, Soil Raw ADC=613 (0 errors across 34 packets). Automation is held — not a recommendation to withhold water.",
          reason_ar: "تظهر جلسة COM6 المسجلة حرارة 26.7°م ورطوبة 64% وVPD 1.261 kPa وقراءة ADC خام 613 بدون أخطاء. تم إيقاف التشغيل الآلي — وليس ذلك توصية بترك المحصول دون ماء.",
          detail_en: "Recorded COM6 session shows T=26.7°C, RH=64%, VPD=1.261 kPa, Soil Raw ADC=613 (0 errors across 34 packets).",
          detail_ar: "تظهر جلسة COM6 المسجلة حرارة 26.7°م ورطوبة 64% وVPD 1.261 kPa وقراءة ADC خام 613 بدون أخطاء.",
        },
        {
          action_type: "LEAF_SCREENING",
          zone_id: "zone-b",
          priority: "medium",
          title_en: "Screen Tomato Leaves via Live Browser ONNX Vision",
          title_ar: "فحص أوراق الطماطم عبر نموذج ONNX المباشر في المتصفح",
          reason_en: "Open Live AI Vision (/plant-health) to run experimental client-side ONNX WASM screening on a leaf photo.",
          reason_ar: "افتح صفحة الرؤية الذكية (/plant-health) لتشغيل الفحص التجريبي لأوراق الطماطم مباشرة في المتصفح.",
          detail_en: "Open Live AI Vision (/plant-health) to run real client-side ONNX WASM inference on any leaf photo.",
          detail_ar: "افتح صفحة الرؤية الذكية لتشغيل نموذج ONNX مباشرة في المتصفح على أي صورة ورقة.",
        },
      ],
      recent_events: [
        {
          event_id: "ev-com6-34",
          id: 1,
          severity: "INFO",
          event_type: "RECORDED_HARDWARE_EVIDENCE",
          message: "Loaded verified Arduino Uno COM6 capture (34 packets, 0 duplicates, 0 parse errors, UNCALIBRATED).",
          message_en: "Loaded verified Arduino Uno COM6 capture (34 packets, 0 duplicates, 0 parse errors, UNCALIBRATED).",
          message_ar: "تم تحميل تسجيل Arduino Uno عبر COM6 الموثّق (34 حزمة، 0 تكرار، 0 أخطاء قراءة، غير معاير).",
          timestamp: "2026-12-15T11:35:00Z",
          created_at: "2026-12-15T11:35:00Z",
        },
      ],
      kpis: {
        active_zones: 4,
        uno_packets: 34,
        vpd_kpa: vpd,
        recorded_com6: true,
        total_water_delivered_l: 0,
        completed_irrigations_count: 0,
        soil_samples_count: 0,
        plant_inspections_count: 0,
      },
    } as T;
  }
  if (clean === "/api/twin/state") {
    return {
      farm_name_en: "Al Dhafra Liwa Reference Farm — Agricultural Digital Twin (Simulated + Recorded COM6)",
      farm_name_ar: "مزرعة ليوا المرجعية بالظفرة — التوأم الرقمي الزراعي (محاكاة + COM6 مسجل)",
      coordinate_system: { width_m: 48, height_m: 45, origin_lat: 23.133, origin_lon: 53.767, is_simulated_positioning: true },
      zones: [
        { ...DEMO_ZONES[0], condition: "OPTIMAL", polygon_local: [[2, 2], [22, 2], [22, 20], [2, 20]] },
        { ...DEMO_ZONES[1], condition: "DRY", polygon_local: [[25, 2], [46, 2], [46, 20], [25, 20]] },
        { ...DEMO_ZONES[2], condition: "DRY", polygon_local: [[2, 23], [22, 23], [22, 43], [2, 43]] },
        { ...DEMO_ZONES[3], condition: "WET", polygon_local: [[25, 23], [46, 23], [46, 43], [25, 43]] },
      ],
      soil_markers: [
        { id: "uno-b", zone_id: "zone-b", x: 35, y: 11, label: "TerraNode UNO (COM6 Recorded)", moisture_pct: null, raw_adc: snap.soil_moisture_raw, data_source: "recorded_physical_hardware_com6" },
      ],
      plant_markers: [
        { id: "T-01", zone_id: "zone-b", x: 38, y: 14, label: "Tomato T-01", status: "monitored" },
      ],
      robot: { x: 24, y: 12, heading_deg: 0, connected: false, state: "STANDBY_STATIONARY_MODE", route_history: [{ x: 10, y: 10 }, { x: 24, y: 12 }] },
    } as T;
  }
  if (clean.startsWith("/api/irrigation/calculate/")) {
    const zId = clean.split("/").pop() || "zone-b";
    const z = DEMO_ZONES.find((item) => item.id === zId) || DEMO_ZONES[1];
    const lp = solveConstrainedAllocationClient(DEMO_ZONES, 350, 12);
    const zPlan = lp.strategies.scipy_optimized.per_zone.find((p: any) => p.zone_id === z.id) || lp.strategies.scipy_optimized.per_zone[0];
    return {
      zone_id: z.id,
      zone_name_en: z.name_en,
      zone_name_ar: z.name_ar,
      status: zPlan.allocated_liters > 0 ? "IRRIGATION_PROPOSED" : "WITHIN_TARGET",
      recommended_liters: zPlan.allocated_liters,
      recommended_duration_s: zPlan.estimated_duration_s,
      current_moisture_pct: z.current_moisture_pct,
      target_min: z.target_moisture_min,
      target_max: z.target_moisture_max,
      explanation_en: `Client-side FAO-56 Table 12 LP proposal for ${z.name_en}: ${zPlan.allocated_liters} L (${zPlan.estimated_duration_s} s). Simulated proposal — requires human approval.`,
      explanation_ar: `اقتراح ري محسوب محليًا وفق FAO-56 للمنطقة ${z.name_ar}: ${zPlan.allocated_liters} لتر. يتطلب موافقة بشرية.`,
      assumptions: lp.assumptions,
    } as T;
  }
  if (clean === "/api/irrigation/history") return [] as unknown as T;
  if (clean === "/api/soil/samples") return [] as unknown as T;
  if (clean === "/api/soil/calibration") return { dry_raw: 850, wet_raw: 320, offset: 0, scale: 1, calibrated: false, note: "Uncalibrated in recorded COM6 session." } as T;
  if (clean === "/api/crops/suitability") {
    return {
      zone_id: "zone-b",
      methodology: "FAO-56 & ICBA Al Dhafra arid-zone heuristic screening (Evaluation Workspace)",
      missing_inputs: ["Soil EC (dS/m)", "Soil pH", "Soil NPK", "Solar radiation & wind speed"],
      limitations: [
        "Suitability scores are heuristic decision-support indices grounded in FAO-56 and ICBA guidelines, not laboratory agronomy certification.",
        "Recorded COM6 soil probe is uncalibrated (raw ADC 613); laboratory soil salinity/pH testing is required before commercial planting.",
      ],
      recommendations: [
        { crop_id: "tomato", name_en: "Greenhouse Tomato (Solanum lycopersicum)", name_ar: "طماطم البيت المحمي", suitability_score: 88, suitability_band: "HIGH", reference: "FAO-56 Table 12 / UAE Greenhouse Guideline", reasons_en: ["Air VPD 1.261 kPa (recorded COM6) is near optimal tomato transpiration band (0.8–1.2 kPa).", "FAO-56 Kc=1.15 mid-season managed via drip irrigation."], reasons_ar: ["عجز ضغط البخار 1.261 kPa قريب من النطاق المثالي للطماطم.", "مناسب للري بالتنقيط داخل البيوت المحمية في الظفرة."] },
        { crop_id: "date-palm", name_en: "Date Palm (Phoenix dactylifera)", name_ar: "نخيل التمر", suitability_score: 94, suitability_band: "HIGH", reference: "ICBA / ADAFSA Al Dhafra Date Palm Manual", reasons_en: ["Native Al Dhafra arid-climate resilience and high salinity tolerance (ICBA)."], reasons_ar: ["متأقلم مع مناخ الظفرة الجاف ويتحمل الملوحة العالية."] },
        { crop_id: "cucumber", name_en: "Greenhouse Cucumber (Cucumis sativus)", name_ar: "خيار البيت المحمي", suitability_score: 79, suitability_band: "MODERATE", reference: "FAO-56 / Al Dhafra Protected Agriculture Guide", reasons_en: ["Requires tighter humidity/VPD control and careful salinity management."], reasons_ar: ["يتطلب ضبطًا دقيقًا للرطوبة والملوحة."] },
      ],
    } as T;
  }
  if (clean === "/api/plant-health/inspections" || clean === "/api/vision/history") return [] as unknown as T;
  if (clean === "/api/treatments/missions") return [] as unknown as T;
  if (clean === "/api/robot/status") return { connected: false, mode: "physical", estop_active: false, note: "TerraScout X1 robotics architecture preserved; web Evaluation Workspace operates in stationary read-only mode." } as T;
  if (clean === "/api/robot/telemetry/latest") return { telemetry: null, connected: false } as T;
  if (clean === "/api/robot/commands/history") return [] as unknown as T;
  if (clean === "/api/irrigation/optimize" && method === "POST") {
    const body = init?.body ? JSON.parse(String(init.body)) : {};
    return solveConstrainedAllocationClient(
      DEMO_ZONES,
      Number(body.water_budget_liters ?? 350),
      Number(body.horizon_hours ?? 12),
      Number(body.water_cost_aed_per_m3 ?? 7.84),
      Number(body.energy_kwh_per_m3 ?? 0.45),
      Number(body.electricity_aed_per_kwh ?? 0.305)
    ) as T;
  }
  if (clean === "/api/research/summary") {
    const ml = await loadEvalReport();
    const irr = solveConstrainedAllocationClient(DEMO_ZONES, 300, 12);
    return {
      ml_evaluation: ml,
      irrigation_benchmark: irr,
      hardware_data_quality: {
        uno_connected: false,
        uno_port: "COM6 (Recorded Evidence)",
        total_uno_readings_session: 34,
        total_uno_readings_stored: 34,
        duplicate_packets_dropped: 0,
        parse_errors: 0,
        calibrated: false,
        total_vision_inspections: 0,
      },
      pending_field_experiments: [
        "Physical two-point soil calibration in demonstration tomato soil on local Windows COM6.",
        "Paired physical mL water-delivery bench trial.",
        "External participant usability sessions (EXTERNAL_USER_TESTING.md).",
      ],
    } as T;
  }
  if (clean === "/api/vision/tomato-infer" && method === "POST" && init?.body instanceof FormData) {
    const file = init.body.get("file") as File | null;
    if (!file) throw new Error("Please select or capture a tomato leaf image.");
    return (await runBrowserOnnxTomatoInference(
      file,
      String(init.body.get("plant_id") || "T-01"),
      String(init.body.get("zone_id") || "zone-b")
    )) as T;
  }
  if (clean === "/api/assistant/query" && method === "POST") {
    const body = init?.body ? JSON.parse(String(init.body)) : {};
    const ar = body.language === "ar" || /[\u0600-\u06FF]/.test(String(body.message || ""));
    return {
      language: ar ? "ar" : "en",
      engine_mode: "offline_deterministic_agronomist",
      reply: ar
        ? `بناءً على جلسة COM6 المسجلة (الحرارة ${snap.air_temperature_c}°م، الرطوبة ${snap.air_humidity_percent}%، VPD=${vpd} kPa، قراءة التربة الخام ${snap.soil_moisture_raw} غير معايرة): يُوصى بإتمام معايرة النقطتين قبل اعتماد حجم ري نهائي.`
        : `Based on Recorded Physical COM6 Evidence (T=${snap.air_temperature_c}°C, RH=${snap.air_humidity_percent}%, Air VPD=${vpd} kPa, Soil Raw ADC=${snap.soil_moisture_raw} UNCALIBRATED): complete two-point soil calibration on local COM6 before approving bounded drip irrigation.`,
      structured_card: {
        observed_evidence: `recorded_physical_hardware_com6: T=${snap.air_temperature_c}°C, RH=${snap.air_humidity_percent}%, VPD=${vpd} kPa, ADC=${snap.soil_moisture_raw}`,
        scientific_reasoning: ar
          ? "تحليل حتمي محلي في المتصفح يعتمد على FAO-56 (الجدول 12) ومؤشر VPD."
          : "Client-side deterministic reasoning grounded in FAO-56 Table 12 tomato Kc and Tetens VPD (VPD alone is not complete Penman-Monteith ET0).",
        recommended_human_action: ar
          ? "مراجعة يدوية فقط؛ وضع العرض العام على Vercel لا يتحكم بأي عتاد فيزيائي."
          : "Human review only; public Vercel demo never actuates physical hardware and never prescribes pesticides.",
        confidence_and_uncertainty: ar ? "متوسطة — بيانات مسجلة غير معايرة." : "Moderate — recorded COM6 session is uncalibrated and EC/pH/radiation are unmeasured.",
        missing_measurements: ["Calibrated soil moisture %", "Soil EC/pH/NPK", "Solar radiation & wind speed"],
        agricultural_references: [
          { id: "FAO-56", title: "FAO Irrigation & Drainage Paper 56" },
          { id: "UAE-MOCCAE", title: "UAE National Guideline for Efficient Irrigation" },
        ],
      },
      sources: [{ id: "FAO-56", title: "FAO Irrigation & Drainage Paper 56" }],
      safety_notice: "Public Vercel Demo Mode — read-only computation, mandatory human approval.",
    } as T;
  }
  if (clean === "/api/experiments/irrigation") {
    if (method === "POST") {
      const body = init?.body ? JSON.parse(String(init.body)) : {};
      const entry = { id: demoExpId++, recorded_at: new Date().toISOString(), ...body };
      demoExpEntries.unshift(entry);
      return { created: true, id: entry.id } as T;
    }
    const summary: Record<string, any> = {};
    for (const k of ["fixed_schedule", "soil_threshold", "terranexus_guided"]) {
      const rows = demoExpEntries.filter((e) => e.strategy === k);
      summary[k] = {
        entries: rows.length,
        total_water_ml: Math.round(rows.reduce((s, r) => s + Number(r.water_applied_ml || 0), 0) * 10) / 10,
        avg_moisture_gain_pct: null,
      };
    }
    return { count: demoExpEntries.length, summary_by_strategy: summary, entries: demoExpEntries } as T;
  }
  if (clean === "/api/serial/recording/status") {
    return { active: false, sample_count: 0, elapsed_seconds: 0, packet_loss_percent: 0, missed_packets: 0, adc_stats: {} } as T;
  }
  if (clean === "/api/plants") {
    return {
      plants: [
        { plant_id: "T-01", label_en: "Tomato Plant T-01 (Zone B — Recorded COM6)", label_ar: "نبتة طماطم T-01", crop_type: "tomato", growth_stage: "fruiting", zone_id: "zone-b", sensor_device_id: "terranode-uno-01", row_index: 1, col_index: 1 },
      ],
    } as T;
  }
  if (clean === "/api/analytics/business") {
    return {
      measured_outcomes: {
        total_soil_samples_collected: 0,
        total_plant_inspections: 0,
        irrigation_events_executed: 0,
        total_water_dispensed_liters: 0,
        uno_live_packets: 34,
        uno_connected: false,
        uno_port: "COM6 (Recorded Evidence)",
      },
      hypothetical_projections: {
        projected_annual_water_saved_m3: 30.7,
        projected_annual_water_savings_aed: 240,
        projected_total_annual_benefit_aed: 240,
        estimated_payback_months: 240,
        disclosure: "Hypothetical planning model only — not verified field savings.",
      },
    } as T;
  }
  return { ok: true, demo_mode: "vercel_static", path: clean } as T;
}
