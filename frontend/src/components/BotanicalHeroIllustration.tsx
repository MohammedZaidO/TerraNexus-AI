"use client";

import React from "react";

export function BotanicalHeroIllustration({ isAr }: { isAr: boolean }) {
  return (
    <div
      className="relative overflow-hidden rounded-2xl border border-emerald-400/20 bg-gradient-to-b from-forest-950/90 via-forest-900/95 to-graphite-950/95 p-4 shadow-inner"
      aria-label={
        isAr
          ? "رسم توضيحي نباتي لنمو الجذور وتدفق مياه الري في طبقات التربة"
          : "Illustrative botanical visualization of plant growth and root-zone water movement"
      }
    >
      <div className="mb-2 flex items-center justify-between text-[10px] font-medium tracking-wide text-emerald-200/80">
        <span>{isAr ? "تصور نباتي توضيحي • منطقة الجذور" : "ILLUSTRATIVE BOTANICAL VISUALIZATION • ROOT ZONE"}</span>
        <span className="rounded-full border border-emerald-400/25 bg-emerald-500/10 px-2 py-0.5 font-mono text-[9px] text-emerald-200">
          {isAr ? "توضيحي فقط" : "Illustrative"}
        </span>
      </div>

      <svg
        viewBox="0 0 420 250"
        className="h-auto w-full"
        role="img"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="soilTop" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#8B6F47" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#5C472B" stopOpacity="0.72" />
          </linearGradient>
          <linearGradient id="soilDeep" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#4A3820" stopOpacity="0.78" />
            <stop offset="100%" stopColor="#1E2922" stopOpacity="0.92" />
          </linearGradient>
          <linearGradient id="leafGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#6EE7B7" />
            <stop offset="100%" stopColor="#059669" />
          </linearGradient>
          <linearGradient id="waterGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#7DD3FC" />
            <stop offset="100%" stopColor="#0EA5E9" />
          </linearGradient>
        </defs>

        {/* Subtle warm Al Dhafra sun halo */}
        <circle cx="348" cy="44" r="24" fill="#FDE68A" fillOpacity="0.12" />
        <circle cx="348" cy="44" r="14" fill="#FCD34D" fillOpacity="0.22" />

        {/* Drip irrigation line & emitter */}
        <line x1="56" y1="138" x2="364" y2="138" stroke="#64748B" strokeWidth="3.5" strokeLinecap="round" />
        <rect x="136" y="133" width="14" height="10" rx="3" fill="#38BDF8" />
        <rect x="270" y="133" width="14" height="10" rx="3" fill="#38BDF8" />

        {/* Soil horizon layers */}
        <path d="M18 148 Q210 138 402 148 L402 192 L18 192 Z" fill="url(#soilTop)" />
        <path d="M18 192 L402 192 L402 240 L18 240 Z" fill="url(#soilDeep)" />
        <line x1="18" y1="148" x2="402" y2="148" stroke="#D6B588" strokeOpacity="0.4" strokeWidth="1.5" />
        <line x1="18" y1="192" x2="402" y2="192" stroke="#D6B588" strokeOpacity="0.22" strokeDasharray="5 5" />

        {/* Animated water droplets permeating soil */}
        <g className="animate-water-drip">
          <path d="M143 146 C143 146 138 154 143 158 C148 154 143 146 143 146 Z" fill="url(#waterGrad)" />
        </g>
        <g className="animate-water-drip-delay">
          <path d="M277 146 C277 146 272 154 277 158 C282 154 277 146 277 146 Z" fill="url(#waterGrad)" />
        </g>

        {/* Root system with subtle moisture pulse */}
        <g className="animate-root-pulse" stroke="#A7F3D0" strokeLinecap="round" fill="none">
          <path d="M210 148 C208 168 192 184 172 204" strokeWidth="2.2" />
          <path d="M210 148 C212 172 228 188 248 208" strokeWidth="2.2" />
          <path d="M210 152 C210 176 208 198 204 224" strokeWidth="2" />
          <path d="M196 178 C184 184 174 188 162 190" strokeWidth="1.3" strokeOpacity="0.8" />
          <path d="M224 180 C236 186 246 190 258 194" strokeWidth="1.3" strokeOpacity="0.8" />
          <circle cx="172" cy="204" r="3" fill="#38BDF8" stroke="none" />
          <circle cx="248" cy="208" r="3" fill="#38BDF8" stroke="none" />
          <circle cx="204" cy="224" r="2.8" fill="#34D399" stroke="none" />
        </g>

        {/* Growing plant stem & swaying leaves */}
        <path
          d="M210 148 C210 118 209 86 210 52"
          stroke="#34D399"
          strokeWidth="4"
          strokeLinecap="round"
          fill="none"
          className="animate-stem-grow"
        />
        <g className="animate-leaf-sway">
          <path d="M210 108 C184 102 166 86 164 68 C186 70 202 84 210 108 Z" fill="url(#leafGrad)" />
          <path d="M210 108 C194 94 180 82 168 72" stroke="#ECFDF5" strokeOpacity="0.45" strokeWidth="1.2" fill="none" />
        </g>
        <g className="animate-leaf-sway-alt">
          <path d="M210 92 C236 86 254 70 256 52 C234 54 218 68 210 92 Z" fill="url(#leafGrad)" />
          <path d="M210 92 C226 78 240 66 252 56" stroke="#ECFDF5" strokeOpacity="0.45" strokeWidth="1.2" fill="none" />
        </g>
        <g className="animate-leaf-sway">
          <path d="M210 58 C196 42 198 24 210 16 C222 24 224 42 210 58 Z" fill="#6EE7B7" />
        </g>

        {/* Clean scientific layer annotations */}
        <text x="26" y="176" fill="#E2E8F0" fontSize="9.5" fontFamily="monospace" opacity="0.82">
          {isAr ? "طبقة الجذور 0–40 سم" : "Root Zone 0–40 cm"}
        </text>
        <text x="26" y="224" fill="#94A3B8" fontSize="9.5" fontFamily="monospace" opacity="0.82">
          {isAr ? "توازن الكتلة المائية = 0.000 لتر" : "Mass Balance Residual: 0.000 L"}
        </text>
        <text x="282" y="176" fill="#7DD3FC" fontSize="9.5" fontFamily="monospace" opacity="0.9">
          {isAr ? "ري بالتنقيط مقيّد" : "Constrained Drip"}
        </text>
      </svg>

      {/* Measurement-to-Decision Pipeline Strip */}
      <div className="mt-2 grid grid-cols-3 gap-1.5 text-center text-[10px]">
        <div className="rounded-lg border border-white/10 bg-white/5 px-2 py-1.5 text-sand-100">
          <div className="font-bold text-emerald-300">{isAr ? "1. القياس" : "1. Evidence"}</div>
          <div className="opacity-80">{isAr ? "COM6 + VPD" : "COM6 + VPD"}</div>
        </div>
        <div className="rounded-lg border border-white/10 bg-white/5 px-2 py-1.5 text-sand-100">
          <div className="font-bold text-emerald-300">{isAr ? "2. بوابة الأمان" : "2. Safety Gate"}</div>
          <div className="opacity-80">{isAr ? "6 حالات صريحة" : "6 Explicit States"}</div>
        </div>
        <div className="rounded-lg border border-white/10 bg-white/5 px-2 py-1.5 text-sand-100">
          <div className="font-bold text-emerald-300">{isAr ? "3. خطة معتمدة" : "3. Approved Plan"}</div>
          <div className="opacity-80">{isAr ? "قرار بشري" : "Human-Approved"}</div>
        </div>
      </div>
    </div>
  );
}
