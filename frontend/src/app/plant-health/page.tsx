"use client";

import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, Camera, CheckCircle2, Cpu, Eye, ShieldAlert, Upload, Video, VideoOff } from "lucide-react";
import { useApp } from "@/components/AppContext";
import { apiFetch } from "@/lib/api";

export default function LiveAiVisionPage() {
  const { lang, uiMode } = useApp();
  const [plants, setPlants] = useState<any[]>([]);
  const [plantId, setPlantId] = useState("T-01");
  const [zoneId, setZoneId] = useState("zone-b");
  const [growthStage, setGrowthStage] = useState("fruiting");
  const [cameraActive, setCameraActive] = useState(false);
  const [camError, setCamError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const loadMeta = async () => {
    try {
      const [pRes, hRes] = await Promise.all([apiFetch("/api/plants"), apiFetch("/api/vision/history?limit=15")]);
      setPlants(pRes.plants || []);
      setHistory(hRes.inspections || []);
    } catch {
      // ignore initial load errors
    }
  };

  useEffect(() => {
    loadMeta();
    return () => {
      streamRef.current?.getTracks().forEach((tr) => tr.stop());
    };
  }, []);

  const startWebcam = async () => {
    setCamError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraActive(true);
    } catch (e: any) {
      setCamError(e?.message || "Webcam permission denied or no camera device detected. Use image upload below.");
    }
  };

  const stopWebcam = () => {
    streamRef.current?.getTracks().forEach((tr) => tr.stop());
    streamRef.current = null;
    setCameraActive(false);
  };

  const runInferenceBlob = async (blob: Blob, filename: string, source: string) => {
    setRunning(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", blob, filename);
      fd.append("plant_id", plantId);
      fd.append("zone_id", zoneId);
      fd.append("growth_stage", growthStage);
      fd.append("capture_source", source);
      const res = await apiFetch("/api/vision/tomato-infer", { method: "POST", body: fd });
      setResult(res);
      await loadMeta();
    } catch (e: any) {
      setError(e?.message || "Inference failed");
    } finally {
      setRunning(false);
    }
  };

  const captureFromWebcam = async () => {
    if (!videoRef.current) return;
    const canvas = document.createElement("canvas");
    canvas.width = videoRef.current.videoWidth || 640;
    canvas.height = videoRef.current.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (blob) runInferenceBlob(blob, `webcam_${plantId}.jpg`, "webcam");
      },
      "image/jpeg",
      0.9
    );
  };

  const onFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) runInferenceBlob(file, file.name, "upload");
  };

  const vis = result?.vision;
  const mm = result?.multimodal;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
          {lang === "ar" ? "الرؤية الحية بالذكاء الاصطناعي ودمج الأدلة" : "Live AI Vision & Multimodal Crop Health"}
        </h1>
        <p className="text-sm text-graphite-700 dark:text-sand-300">
          {lang === "ar"
            ? "تصنيف أمراض أوراق الطماطم عبر نموذج ONNX MobileNetV2 مع خريطة تفسير CAM ودمج قراءات حساسات أردوينو أونو."
            : "Real CPU ONNX MobileNetV2 tomato leaf disease classifier with Class Activation Map (CAM) explainability fused with live Arduino Uno soil & climate telemetry."}
        </p>
      </div>

      {/* Controls Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Left: Webcam & Upload */}
        <div className="rounded-xl border border-sand-300 bg-white p-5 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
          <div className="mb-3 grid grid-cols-1 gap-2 sm:grid-cols-3">
            <div>
              <label className="text-[11px] font-bold uppercase text-graphite-600 dark:text-sand-400">Plant ID</label>
              <select
                value={plantId}
                onChange={(e) => {
                  setPlantId(e.target.value);
                  const found = plants.find((p) => p.plant_id === e.target.value);
                  if (found) setZoneId(found.zone_id);
                }}
                className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 text-xs dark:border-graphite-700 dark:bg-graphite-800"
              >
                {plants.length > 0 ? (
                  plants.map((p) => (
                    <option key={p.plant_id} value={p.plant_id}>
                      {p.plant_id} ({p.crop_type})
                    </option>
                  ))
                ) : (
                  <option value="T-01">T-01 (tomato)</option>
                )}
              </select>
            </div>
            <div>
              <label className="text-[11px] font-bold uppercase text-graphite-600 dark:text-sand-400">Zone</label>
              <select
                value={zoneId}
                onChange={(e) => setZoneId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 text-xs dark:border-graphite-700 dark:bg-graphite-800"
              >
                <option value="zone-b">Zone B — Greenhouse Tomatoes</option>
                <option value="zone-c">Zone C — Drip Cucumber</option>
                <option value="zone-d">Zone D — Sweet Pepper</option>
                <option value="zone-a">Zone A — Date Palm</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] font-bold uppercase text-graphite-600 dark:text-sand-400">Growth Stage</label>
              <select
                value={growthStage}
                onChange={(e) => setGrowthStage(e.target.value)}
                className="mt-1 w-full rounded-lg border border-sand-300 bg-sand-50 px-2.5 py-1.5 text-xs dark:border-graphite-700 dark:bg-graphite-800"
              >
                <option value="seedling">Seedling</option>
                <option value="vegetative">Vegetative</option>
                <option value="flowering">Flowering</option>
                <option value="fruiting">Fruiting</option>
              </select>
            </div>
          </div>

          <div className="relative flex aspect-video items-center justify-center overflow-hidden rounded-lg bg-graphite-950">
            <video ref={videoRef} playsInline muted className={`h-full w-full object-cover ${cameraActive ? "block" : "hidden"}`} />
            {!cameraActive && (
              <div className="text-center text-xs text-sand-400">
                <Camera className="mx-auto mb-2 h-8 w-8 opacity-60" />
                {lang === "ar" ? "شغّل كاميرا اللابتوب أو ارفع صورة ورقة طماطم" : "Start laptop/USB webcam or upload a tomato leaf image"}
              </div>
            )}
          </div>

          {camError && <p className="mt-2 text-xs text-amber-700 dark:text-amber-400">{camError}</p>}

          <div className="mt-3 flex flex-wrap gap-2">
            {!cameraActive ? (
              <button
                onClick={startWebcam}
                className="inline-flex items-center gap-1.5 rounded-lg bg-forest-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-forest-800"
              >
                <Video className="h-4 w-4" />
                {lang === "ar" ? "تشغيل الكاميرا" : "Start Webcam"}
              </button>
            ) : (
              <>
                <button
                  onClick={captureFromWebcam}
                  disabled={running}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  <Camera className="h-4 w-4" />
                  {running ? "Analyzing..." : lang === "ar" ? "التقاط وتحليل الورقة" : "Capture & Run AI Inference"}
                </button>
                <button
                  onClick={stopWebcam}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-sand-300 px-3 py-2 text-xs font-semibold dark:border-graphite-700"
                >
                  <VideoOff className="h-4 w-4" /> Stop
                </button>
              </>
            )}

            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-forest-600 px-3.5 py-2 text-xs font-bold text-forest-800 hover:bg-forest-50 dark:text-emerald-300 dark:hover:bg-graphite-800">
              <Upload className="h-4 w-4" />
              {running ? "Running ONNX..." : lang === "ar" ? "رفع صورة ورقة" : "Upload Tomato Leaf Image"}
              <input type="file" accept="image/*" onChange={onFileUpload} className="hidden" disabled={running} />
            </label>
          </div>
          {error && <p className="mt-2 text-xs font-semibold text-red-600">{error}</p>}
        </div>

        {/* Right: Real ONNX Prediction + CAM Explainability */}
        <div className="rounded-xl border border-sand-300 bg-white p-5 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
              {lang === "ar" ? "نتيجة التشخيص البصري وتفسير CAM" : "ONNX Prediction & CAM Explainability"}
            </h2>
            {vis && (
              <span className="inline-flex items-center gap-1 rounded-full bg-sky-100 px-2.5 py-0.5 text-[11px] font-bold text-sky-900 dark:bg-sky-900/40 dark:text-sky-200">
                <Cpu className="h-3 w-3" /> {vis.inference_ms} ms CPU
              </span>
            )}
          </div>

          {!vis ? (
            <div className="mt-8 text-center text-xs text-graphite-500">
              <Eye className="mx-auto mb-2 h-8 w-8 opacity-40" />
              {lang === "ar"
                ? "بانتظار صورة ورقة طماطم لإظهار التصنيف وخريطة الحرارة CAM."
                : "Capture a webcam frame or upload a tomato leaf photo to view suspected disease classification and CAM heatmap."}
            </div>
          ) : (
            <div className="mt-3 space-y-3">
              {vis.uncertain_rejected ? (
                <div className="rounded-lg border border-amber-400 bg-amber-50 p-3 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
                  <div className="flex items-center gap-1.5 font-bold">
                    <AlertTriangle className="h-4 w-4" /> Uncertain Prediction Rejected
                  </div>
                  <p className="mt-1">{vis.rejection_reason}</p>
                </div>
              ) : (
                <div className="rounded-lg border border-emerald-300 bg-emerald-50/70 p-3 dark:border-emerald-900 dark:bg-emerald-950/40">
                  <div className="text-xs font-semibold uppercase text-graphite-600 dark:text-sand-400">
                    Suspected Classification (Plant {result.plant_id})
                  </div>
                  <div className="mt-0.5 text-lg font-extrabold text-forest-900 dark:text-emerald-300">
                    {lang === "ar" ? vis.display_name_ar : vis.display_name_en}
                  </div>
                  <div className="mt-1 text-xs font-semibold">
                    Confidence: {(vis.confidence * 100).toFixed(1)}%
                    {uiMode === "expert" && ` • Entropy: ${vis.normalized_entropy} • Model: ${vis.model_version}`}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {vis.explainability_image_b64 && (
                  <div>
                    <div className="mb-1 text-[11px] font-bold uppercase text-graphite-600 dark:text-sand-400">
                      CAM Heatmap Overlay
                    </div>
                    <img
                      src={vis.explainability_image_b64}
                      alt="CAM Explainability Heatmap"
                      className="w-full rounded-lg border border-sand-300 dark:border-graphite-700"
                    />
                  </div>
                )}
                <div className="space-y-1.5">
                  <div className="text-[11px] font-bold uppercase text-graphite-600 dark:text-sand-400">
                    Top-5 Tomato Class Probabilities
                  </div>
                  {(vis.top_predictions || []).map((tp: any) => (
                    <div key={tp.class_name} className="text-xs">
                      <div className="flex justify-between">
                        <span className="truncate pr-2">{lang === "ar" ? tp.label_ar : tp.display_name}</span>
                        <span className="font-mono font-bold">{(tp.probability * 100).toFixed(1)}%</span>
                      </div>
                      <div className="mt-0.5 h-1.5 w-full overflow-hidden rounded bg-sand-200 dark:bg-graphite-800">
                        <div className="h-full bg-forest-600" style={{ width: `${Math.round(tp.probability * 100)}%` }} />
                      </div>
                    </div>
                  ))}
                  <p className="pt-2 text-[11px] italic text-graphite-500">
                    {lang === "ar" ? vis.disclaimer_ar : vis.disclaimer_en}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Multimodal Evidence-Fusion Recommendation Card */}
      {mm && (
        <div className="rounded-xl border border-forest-300 bg-white p-5 shadow-sm dark:border-forest-900 dark:bg-graphite-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-forest-700" />
              <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
                Multimodal Crop Health Fusion — {mm.primary_assessment.replace(/_/g, " ").toUpperCase()}
              </h2>
            </div>
            <span className="rounded-full bg-sand-200 px-2.5 py-0.5 text-xs font-bold dark:bg-graphite-800">
              Uncertainty: {mm.uncertainty_level.toUpperCase()} • Sensor Source: {result.sensor_context?.source}
            </span>
          </div>

          <p className="mt-2 text-sm font-medium text-graphite-900 dark:text-sand-100">
            {lang === "ar" ? mm.recommendation_ar : mm.recommendation_en}
          </p>

          <div className="mt-4 grid grid-cols-1 gap-3 text-xs md:grid-cols-3">
            <div className="rounded-lg bg-emerald-50 p-3 dark:bg-emerald-950/30">
              <div className="font-bold text-emerald-900 dark:text-emerald-300">Supporting Evidence</div>
              <ul className="mt-1 list-disc space-y-1 pl-4">
                {(mm.supporting_evidence || []).map((s: string) => <li key={s}>{s}</li>)}
              </ul>
            </div>
            <div className="rounded-lg bg-amber-50 p-3 dark:bg-amber-950/30">
              <div className="font-bold text-amber-900 dark:text-amber-300">Conflicting Observations</div>
              {mm.conflicting_observations?.length ? (
                <ul className="mt-1 list-disc space-y-1 pl-4">
                  {mm.conflicting_observations.map((c: string) => <li key={c}>{c}</li>)}
                </ul>
              ) : (
                <p className="mt-1 text-graphite-600 dark:text-sand-400">None detected across available signals.</p>
              )}
            </div>
            <div className="rounded-lg bg-sand-100 p-3 dark:bg-graphite-800">
              <div className="font-bold">Missing Inputs</div>
              {mm.missing_inputs?.length ? (
                <ul className="mt-1 list-disc space-y-1 pl-4">
                  {mm.missing_inputs.map((m: string) => <li key={m}>{m}</li>)}
                </ul>
              ) : (
                <p className="mt-1 flex items-center gap-1 text-emerald-700"><CheckCircle2 className="h-3.5 w-3.5" /> All multimodal inputs present.</p>
              )}
            </div>
          </div>
          <p className="mt-3 text-[11px] text-graphite-500">{mm.provenance_disclosure}</p>
        </div>
      )}

      {/* Inspection History */}
      <div className="rounded-xl border border-sand-300 bg-white p-5 shadow-sm dark:border-graphite-800 dark:bg-graphite-900">
        <h2 className="text-base font-bold text-forest-900 dark:text-sand-50">
          {lang === "ar" ? "سجل فحوصات الأوراق والتنبؤات" : "Prediction & Inspection History"}
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-sand-300 dark:border-graphite-700">
                <th className="py-2 pr-3">Plant</th>
                <th className="py-2 pr-3">Zone</th>
                <th className="py-2 pr-3">Suspected Class</th>
                <th className="py-2 pr-3">Conf.</th>
                <th className="py-2 pr-3">Multimodal Status</th>
                <th className="py-2">Latency</th>
              </tr>
            </thead>
            <tbody>
              {history.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-4 text-center text-graphite-500">
                    No inspections recorded yet. Upload or capture a tomato leaf image above.
                  </td>
                </tr>
              ) : (
                history.map((h) => (
                  <tr key={h.inspection_id} className="border-b border-sand-200 dark:border-graphite-800">
                    <td className="py-2 pr-3 font-bold">{h.plant_id || "—"}</td>
                    <td className="py-2 pr-3">{h.zone_id}</td>
                    <td className="py-2 pr-3">{(h.predicted_class || "").replace("Tomato___", "").replace(/_/g, " ")}</td>
                    <td className="py-2 pr-3 font-mono">{Math.round((h.confidence || 0) * 100)}%</td>
                    <td className="py-2 pr-3">{h.multimodal_status || "—"}</td>
                    <td className="py-2 font-mono">{h.analysis_ms ? `${h.analysis_ms} ms` : "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
