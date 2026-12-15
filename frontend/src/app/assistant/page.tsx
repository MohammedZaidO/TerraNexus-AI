"use client";

import React, { useState } from "react";
import { FileText, Mic, MicOff, Printer, Send, ShieldCheck, Sparkles, Volume2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/AppContext";

interface ChatTurn {
  role: "user" | "assistant";
  content: string;
  engine_mode?: string;
  structured_card?: {
    observed_evidence: string;
    scientific_reasoning: string;
    recommended_human_action: string;
    confidence_and_uncertainty: string;
    missing_measurements: string[];
    agricultural_references: { id: string; title: string }[];
  };
  tool_calls?: any[];
  sources?: any[];
  proposed_action?: any;
  safety_notice?: string;
}

export default function AssistantPage() {
  const { lang, t, unoStatus } = useApp();
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [actionResult, setActionResult] = useState<string | null>(null);

  const sendQuery = async (textOverride?: string) => {
    const q = (textOverride ?? input).trim();
    if (!q) return;
    setInput("");
    setTurns((prev) => [...prev, { role: "user", content: q }]);
    setBusy(true);
    try {
      const res = await apiFetch("/api/assistant/query", {
        method: "POST",
        body: JSON.stringify({ message: q, language: lang }),
      });
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.reply,
          engine_mode: res.engine_mode,
          structured_card: res.structured_card,
          tool_calls: res.tool_calls,
          sources: res.sources,
          proposed_action: res.proposed_action,
          safety_notice: res.safety_notice,
        },
      ]);
    } catch (e: any) {
      setTurns((prev) => [...prev, { role: "assistant", content: `Error: ${e.message}` }]);
    } finally {
      setBusy(false);
    }
  };

  const startVoiceInput = () => {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setActionResult(
        lang === "ar"
          ? "الإدخال الصوتي غير مدعوم في هذا المتصفح — استخدم الكتابة النصية."
          : "Web Speech recognition is not available in this browser — use text input."
      );
      return;
    }
    const rec = new SpeechRec();
    rec.lang = lang === "ar" ? "ar-AE" : "en-US";
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (e: any) => {
      const transcript = e.results?.[0]?.[0]?.transcript || "";
      setListening(false);
      if (transcript) sendQuery(transcript);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const speakText = (text: string) => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = lang === "ar" ? "ar-AE" : "en-US";
    window.speechSynthesis.speak(utter);
  };

  const approveProposedAction = async (act: any) => {
    setActionResult(null);
    try {
      if (act.type === "IRRIGATION_APPROVAL") {
        const apr = await apiFetch("/api/irrigation/approve", {
          method: "POST",
          body: JSON.stringify({ zone_id: act.zone_id, approved_by: "Assistant Human Approval" }),
        });
        const exe = await apiFetch(`/api/irrigation/execute/${apr.approval_id}`, { method: "POST" });
        setActionResult(`Approved & executed: ${exe.ack.message}`);
      } else if (act.type === "SAMPLE_SOIL_MISSION") {
        const res = await apiFetch("/api/soil/sample", {
          method: "POST",
          body: JSON.stringify({ zone_id: act.zone_id }),
        });
        setActionResult(`Soil sample collected: ${res.sample.sample_id} (${res.sample.moisture_calibrated}%)`);
      }
    } catch (e: any) {
      setActionResult(`Blocked: ${e.message}`);
    }
  };

  const quickPrompts =
    lang === "ar"
      ? [
          "هل تحتاج المنطقة أ إلى ري الآن؟",
          "قارن بين مناطق المزرعة",
          "ما هي أفضل المحاصيل المناسبة للظفرة؟",
          "جهز مهمة أخذ عينة تربة",
        ]
      : [
          "Should I irrigate zone-a right now?",
          "Compare all farm zones",
          "Which crops are suitable for Al Dhafra?",
          "Prepare a soil sampling mission for zone-b",
        ];

  const exportBilingualReport = () => {
    const latest = unoStatus?.latest_reading;
    const html = `<!doctype html><html lang="${lang}" dir="${lang === "ar" ? "rtl" : "ltr"}"><head><meta charset="utf-8"><title>TerraNexus AI — Bilingual Farm Report</title><style>body{font-family:system-ui,sans-serif;max-width:860px;margin:24px auto;padding:0 16px;color:#111}h1,h2{color:#14532d}.box{border:1px solid #d1d5db;border-radius:10px;padding:12px;margin:12px 0;background:#f9fafb}code{background:#eef2ff;padding:2px 6px;border-radius:4px}</style></head><body><h1>TerraNexus AI — Farm Intelligence Report / تقرير الذكاء الزراعي</h1><p>Generated: ${new Date().toISOString()} | Source: <code>${unoStatus?.data_source || "disconnected"}</code> | Connected: ${unoStatus?.connected ? "Live USB" : unoStatus?.is_replay ? "Recorded COM6 Replay" : "Disconnected"}</p><div class="box"><h2>Sensor Snapshot / لقطة الحساسات</h2><p>Temperature: ${latest?.air_temperature_c ?? "null"} °C | Humidity: ${latest?.air_humidity_percent ?? "null"}% | VPD: ${latest?.air_vpd_kpa ?? "null"} kPa | Soil Raw ADC: ${latest?.soil_moisture_raw ?? "null"} | Relative Moisture: ${latest?.soil_moisture_percent ?? "UNCALIBRATED"}%</p><p><small>Relative soil moisture is not volumetric water content (VWC). Unmeasured channels (EC/pH/NPK/radiation) remain null.</small></p></div><div class="box"><h2>AI Agronomist Transcript / سجل المستشار الزراعي</h2>${turns.map((tr) => `<p><b>${tr.role.toUpperCase()}:</b> ${tr.content.replace(/</g, "&lt;")}</p>`).join("") || "<p>No queries logged in current session.</p>"}</div><p><small>TerraNexus AI 2.0 • Team The Elites • Al Dhafra, UAE — Non-diagnostic decision support; mandatory human approval.</small></p></body></html>`;
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "TerraNexus_Bilingual_Farm_Report.html";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-extrabold text-forest-900 dark:text-sand-50">
            {t("navAssistant")}
          </h1>
          <p className="text-xs text-graphite-700 dark:text-sand-300">
            {lang === "ar"
              ? "مساعد زراعي ثنائي اللغة مع بطاقة تحليل مهيكلة من 6 أقسام، مصادر موثوقة (FAO / MOCCAE / ICBA)، وموافقة بشرية إلزامية."
              : "Bilingual EN/AR assistant with 6-part explainable reasoning cards, FAO/MOCCAE/ICBA references, voice support, and mandatory human approval."}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => window.print()}
            className="flex items-center gap-1 rounded-lg border border-sand-300 bg-white px-3 py-1.5 text-xs font-bold text-forest-900 hover:bg-sand-100 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
          >
            <Printer className="h-3.5 w-3.5" /> {lang === "ar" ? "طباعة" : "Print"}
          </button>
          <button
            type="button"
            onClick={exportBilingualReport}
            className="flex items-center gap-1 rounded-lg bg-forest-700 px-3 py-1.5 text-xs font-bold text-white hover:bg-forest-800"
          >
            <FileText className="h-3.5 w-3.5" /> {lang === "ar" ? "تصدير تقرير المزرعة" : "Export Bilingual Report"}
          </button>
        </div>
      </div>

      {actionResult && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs font-bold text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200">
          {actionResult}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {quickPrompts.map((p) => (
          <button
            key={p}
            onClick={() => sendQuery(p)}
            className="max-w-full whitespace-normal break-words rounded-2xl border border-sand-300 bg-white px-3 py-1.5 text-start text-xs font-semibold text-forest-900 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
          >
            {p}
          </button>
        ))}
      </div>

      <section className="card-industrial flex min-h-[380px] flex-col justify-between gap-4">
        <div className="space-y-3 overflow-y-auto">
          {turns.length === 0 && (
            <div className="flex flex-col items-center justify-center py-12 text-center text-xs text-graphite-700 dark:text-sand-400">
              <Sparkles className="mb-2 h-8 w-8 text-forest-700 dark:text-emerald-400" />
              <p>
                {lang === "ar"
                  ? "اختر سؤالاً سريعاً أو تحدث/اكتب سؤالك الزراعي."
                  : "Select a quick prompt, speak, or type your agricultural question."}
              </p>
            </div>
          )}

          {turns.map((turn, idx) => (
            <div
              key={idx}
              className={`rounded-2xl p-3.5 text-sm ${
                turn.role === "user"
                  ? "ms-auto max-w-xl bg-forest-800 text-sand-50"
                  : "me-auto max-w-2xl border border-sand-300 bg-sand-50 dark:border-graphite-700 dark:bg-graphite-800"
              }`}
            >
              <div className="whitespace-pre-line leading-relaxed">{turn.content}</div>

              {turn.role === "assistant" && (
                <div className="mt-3 space-y-2">
                  {turn.engine_mode && (
                    <div className="inline-block rounded-full bg-forest-100 px-2.5 py-0.5 text-[10px] font-bold uppercase text-forest-900 dark:bg-emerald-950 dark:text-emerald-300">
                      {turn.engine_mode === "optional_external_llm"
                        ? "Optional External LLM (Grounded)"
                        : "Offline Deterministic Agronomist"}
                    </div>
                  )}
                  {turn.structured_card && (
                    <div className="grid grid-cols-1 gap-2 rounded-xl border border-sand-300 bg-white/90 p-3 text-[11px] dark:border-graphite-700 dark:bg-graphite-900/80 sm:grid-cols-2">
                      <div>
                        <div className="font-extrabold text-forest-900 dark:text-emerald-300">
                          {lang === "ar" ? "1. الأدلة المرصودة" : "1. Observed Evidence"}
                        </div>
                        <p className="mt-0.5 font-mono text-[10px] text-graphite-700 dark:text-sand-300">
                          {turn.structured_card.observed_evidence}
                        </p>
                      </div>
                      <div>
                        <div className="font-extrabold text-forest-900 dark:text-emerald-300">
                          {lang === "ar" ? "2. التعليل العلمي" : "2. Scientific Reasoning"}
                        </div>
                        <p className="mt-0.5 text-graphite-700 dark:text-sand-300">
                          {turn.structured_card.scientific_reasoning}
                        </p>
                      </div>
                      <div>
                        <div className="font-extrabold text-forest-900 dark:text-emerald-300">
                          {lang === "ar" ? "3. الإجراء البشري الموصى به" : "3. Recommended Human Action"}
                        </div>
                        <p className="mt-0.5 text-graphite-700 dark:text-sand-300">
                          {turn.structured_card.recommended_human_action}
                        </p>
                      </div>
                      <div>
                        <div className="font-extrabold text-forest-900 dark:text-emerald-300">
                          {lang === "ar" ? "4. الثقة وعدم اليقين" : "4. Confidence & Uncertainty"}
                        </div>
                        <p className="mt-0.5 text-graphite-700 dark:text-sand-300">
                          {turn.structured_card.confidence_and_uncertainty}
                        </p>
                      </div>
                      <div className="sm:col-span-2">
                        <div className="font-extrabold text-amber-800 dark:text-amber-300">
                          {lang === "ar" ? "5. القياسات غير المتوفرة" : "5. Missing Measurements"}
                        </div>
                        <ul className="mt-0.5 list-disc ps-4 text-graphite-700 dark:text-sand-300">
                          {turn.structured_card.missing_measurements.map((m, mi) => (
                            <li key={mi}>{m}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}
                  {turn.proposed_action && (
                    <div className="rounded-xl border border-emerald-400 bg-white p-3 dark:border-emerald-700 dark:bg-graphite-900">
                      <div className="text-xs font-bold text-forest-900 dark:text-emerald-300">
                        {lang === "ar" ? turn.proposed_action.label_ar : turn.proposed_action.label_en}
                      </div>
                      <button
                        onClick={() => approveProposedAction(turn.proposed_action)}
                        className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-forest-800 px-3 py-1.5 text-xs font-bold text-white hover:bg-forest-700"
                      >
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {lang === "ar" ? "اعتماد بشري وتنفيذ" : "Human Approve & Execute"}
                      </button>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-graphite-700 dark:text-sand-400">
                    <div className="flex flex-wrap gap-1.5">
                      {(turn.sources || []).map((s: any) => (
                        <span
                          key={s.id}
                          className="rounded bg-sand-200 px-1.5 py-0.5 font-mono text-[10px] dark:bg-graphite-700"
                        >
                          {s.id}
                        </span>
                      ))}
                    </div>
                    <button
                      onClick={() => speakText(turn.content)}
                      className="inline-flex items-center gap-1 rounded px-2 py-0.5 hover:bg-sand-200 dark:hover:bg-graphite-700"
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                      {t("voiceSpeakReply")}
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuery();
          }}
          className="flex items-center gap-2 border-t border-sand-200 pt-3 dark:border-graphite-800"
        >
          <button
            type="button"
            onClick={startVoiceInput}
            aria-label={t("voiceListen")}
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2.5 text-xs font-bold ${
              listening
                ? "border-red-500 bg-red-600 text-white"
                : "border-sand-300 bg-sand-50 text-forest-900 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
            }`}
          >
            {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            <span className="hidden sm:inline">{listening ? t("voiceListening") : t("voiceListen")}</span>
          </button>

          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={lang === "ar" ? "اسأل عن الري، التربة، المحاصيل..." : "Ask about irrigation, soil samples, crops..."}
            data-testid="assistant-input"
            className="min-w-0 flex-1 rounded-xl border border-sand-300 bg-sand-50 px-3 py-2.5 text-sm dark:border-graphite-700 dark:bg-graphite-800"
          />

          <button
            type="submit"
            disabled={busy}
            data-testid="assistant-send-btn"
            className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-forest-800 px-3 py-2.5 text-sm font-bold text-sand-50 hover:bg-forest-700 disabled:opacity-50 sm:px-4"
          >
            <Send className="h-4 w-4" />
            <span>{t("send")}</span>
          </button>
        </form>
      </section>
    </div>
  );
}
