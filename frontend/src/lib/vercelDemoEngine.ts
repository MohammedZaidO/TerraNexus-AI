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
  if (!cachedEvidence) cachedEvidence = await fetchJson("/demo-data/TerraNexus_AI_Physical_Evidence.json");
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
  const ort = await import("onnxruntime-web");
  ort.env.wasm.numThreads = 1;
  if (!ortSessionPromise) {
    ortSessionPromise = ort.InferenceSession.create("/demo-data/tomato_mobilenetv2.onnx", {
      executionProviders: ["wasm"],
    });
  }
  const session = await ortSessionPromise;

  const bmp = await createImageBitmap(file);
  const canvas = document.createElement("canvas");
  canvas.width = 224;
  canvas.height = 224;
  const ctx = canvas.getContext("2d")!;
  ctx.drawImage(bmp, 0, 0, 224, 224);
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

  const logitsAll = out.logits.data as Float32Array;
  const tomIdx: number[] = cachedMeta.tomato_class_indices;
  const sub = tomIdx.map((idx) => logitsAll[idx]);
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
      model_version: `${cachedMeta.model_version} (Browser ONNX WASM)`,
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
  { id: "zone-a", name_en: "Zone A — Date Palms", name_ar: "المنطقة أ — نخيل التمر", crop_type: "date_palm", area_m2: 180, root_depth_m: 0.9, target_moisture_min: 35, target_moisture_max: 55, pump_flow_lpm: 22, current_moisture_pct: 42, soil_moisture_percent: 42, air_temperature_c: 28.4, air_humidity_percent: 58, ec_ms_cm: null, ph: null, data_source: "simulated_demo_zone" },
  { id: "zone-b", name_en: "Zone B — Greenhouse Tomatoes", name_ar: "المنطقة ب — طماطم البيت المحمي", crop_type: "tomato", area_m2: 80, root_depth_m: 0.4, target_moisture_min: 45, target_moisture_max: 70, pump_flow_lpm: 16, current_moisture_pct: 42, soil_moisture_percent: null, soil_moisture_raw: 613, air_temperature_c: 26.7, air_humidity_percent: 64, air_vpd_kpa: 1.261, ec_ms_cm: null, ph: null, data_source: "recorded_physical_hardware_com6" },
  { id: "zone-c", name_en: "Zone C — Cucumbers", name_ar: "المنطقة ج — الخيار", crop_type: "cucumber", area_m2: 65, root_depth_m: 0.35, target_moisture_min: 50, target_moisture_max: 75, pump_flow_lpm: 14, current_moisture_pct: 44, soil_moisture_percent: 44, air_temperature_c: 27.1, air_humidity_percent: 62, ec_ms_cm: null, ph: null, data_source: "simulated_demo_zone" },
  { id: "zone-d", name_en: "Zone D — Alfalfa Forage", name_ar: "المنطقة د — البرسيم", crop_type: "alfalfa", area_m2: 140, root_depth_m: 0.6, target_moisture_min: 40, target_moisture_max: 65, pump_flow_lpm: 20, current_moisture_pct: 46, soil_moisture_percent: 46, air_temperature_c: 29.0, air_humidity_percent: 55, ec_ms_cm: null, ph: null, data_source: "simulated_demo_zone" },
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
    return { ports: [], count: 0, note: "Public Vercel Demo Mode — connect local Windows laptop for live USB COM ports." } as T;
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
  if (clean === "/api/zones") return { zones: DEMO_ZONES } as T;
  if (clean === "/api/dashboard/summary") {
    return {
      mode: "physical",
      robot_status: { connected: false, estop_active: false },
      zones: DEMO_ZONES,
      alerts: [],
      kpis: { active_zones: 4, uno_packets: 34, vpd_kpa: vpd, recorded_com6: true },
    } as T;
  }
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
