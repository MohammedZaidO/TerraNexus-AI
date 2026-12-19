"use client";

import React, { useEffect, useRef, useState } from "react";
import { ExternalLink, Play, Video, X } from "lucide-react";

export const OFFICIAL_SHOWCASE_URL = "https://youtu.be/K7rVNXAIJ4k";
export const OFFICIAL_SHOWCASE_ID = "K7rVNXAIJ4k";
export const HISTORICAL_VIDEO_URL = "https://youtu.be/XFVKTUw3sGo";

interface ProductShowcaseModalProps {
  open: boolean;
  onClose: () => void;
  isAr: boolean;
}

export function ProductShowcaseModal({ open, onClose, isAr }: ProductShowcaseModalProps) {
  const [loadedPlayer, setLoadedPlayer] = useState(false);
  const dialogRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) {
      setLoadedPlayer(false);
      return;
    }
    const prevFocus = document.activeElement as HTMLElement | null;
    dialogRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onCloseRef.current();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusables = dialogRef.current.querySelectorAll<HTMLElement>(
          'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
        );
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && (document.activeElement === first || document.activeElement === dialogRef.current)) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      prevFocus?.focus();
    };
  }, [open]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={isAr ? "العرض المرئي الرسمي لمنصة تيرا نيكسوس" : "TerraNexus AI Official Product Showcase"}
      data-testid="product-showcase-modal"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        ref={dialogRef}
        tabIndex={-1}
        className="w-full max-w-4xl overflow-hidden rounded-2xl border border-sand-300/30 bg-graphite-950 text-sand-50 shadow-2xl focus:outline-none"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Video className="h-4 w-4 text-emerald-400" />
            <h2 className="text-sm font-bold sm:text-base">
              {isAr
                ? "العرض المرئي الرسمي — TerraNexus AI (الإصدار v2.1.0)"
                : "Official Product Showcase — TerraNexus AI"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={isAr ? "إغلاق نافذة الفيديو" : "Close video modal"}
            data-testid="close-video-modal-btn"
            className="rounded-lg p-1.5 text-sand-300 hover:bg-white/10 hover:text-white focus:outline-none focus:ring-2 focus:ring-emerald-400"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="relative aspect-video w-full bg-black">
          {loadedPlayer ? (
            <iframe
              className="h-full w-full"
              src={`https://www.youtube-nocookie.com/embed/${OFFICIAL_SHOWCASE_ID}?rel=0`}
              title="TerraNexus AI Official Product Showcase"
              allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
              allowFullScreen
            />
          ) : (
            <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-forest-900 via-forest-900 to-graphite-950 p-6 text-center">
              <div className="rounded-full border border-emerald-400/30 bg-emerald-500/15 px-3 py-1 text-[11px] font-semibold text-emerald-200">
                {isAr ? "مسابقة تطوير • مسار البيئة • الظفرة" : "Tatweer Hackathon Edition 2 • Environment Track • Al Dhafra"}
              </div>
              <h3 className="mt-3 text-xl font-extrabold tracking-tight text-white sm:text-2xl">
                {isAr
                  ? "الذكاء المائي الزراعي القائم على الأدلة"
                  : "Evidence-Aware Agricultural Water Intelligence"}
              </h3>
              <p className="mt-2 max-w-xl text-xs text-sand-200 sm:text-sm">
                {isAr
                  ? "اضغط لتشغيل العرض المرئي الرسمي (لا يتم التشغيل التلقائي للصوت). يشمل قياسات COM6، والمقارنة العادلة للري، وبوابات الأمان الزراعي."
                  : "Click below to load the official 3-minute product showcase (no autoplay audio). Covers recorded COM6 telemetry, fair constrained irrigation benchmarks, and agricultural safety gates."}
              </p>
              <button
                type="button"
                onClick={() => setLoadedPlayer(true)}
                data-testid="load-youtube-embed-btn"
                className="mt-5 inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-bold text-white shadow-lg transition hover:bg-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-300"
              >
                <Play className="h-4 w-4 fill-current" />
                {isAr ? "تشغيل العرض المرئي" : "Load & Play Showcase"}
              </button>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/10 bg-graphite-900/90 px-5 py-3 text-xs text-sand-300">
          <div className="flex flex-wrap items-center gap-3">
            <a
              href={OFFICIAL_SHOWCASE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-semibold text-emerald-300 hover:underline"
            >
              {isAr ? "فتح على يوتيوب مباشرة" : "Open directly on YouTube"}
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
            <span className="opacity-40">•</span>
            <a
              href={HISTORICAL_VIDEO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-sand-300/80 hover:text-sand-100 hover:underline"
            >
              {isAr ? "العرض المرحلي السابق (أرشيف)" : "Historical milestone video"}
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>
          <span className="text-[11px] opacity-75">
            {isAr ? "اضغط Esc للإغلاق" : "Press Esc to close"}
          </span>
        </div>
      </div>
    </div>
  );
}
