"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bot,
  Compass,
  Droplets,
  FlaskConical,
  HelpCircle,
  Leaf,
  LogOut,
  Map,
  Menu,
  Moon,
  OctagonAlert,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Sprout,
  Sun,
  TrendingUp,
  Usb,
  Wifi,
  WifiOff,
  Wrench,
  X,
} from "lucide-react";
import { useApp } from "./AppContext";
import { AuthGate } from "./AuthGate";
import { OnboardingModal } from "./OnboardingModal";
import { isVercelDemoMode } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", key: "navCommand", icon: Compass },
  { href: "/plant-health", key: "navPlant", icon: Leaf },
  { href: "/soil", key: "navSoil", icon: FlaskConical },
  { href: "/twin", key: "navTwin", icon: Map },
  { href: "/irrigation", key: "navIrrigation", icon: Droplets },
  { href: "/assistant", key: "navAssistant", icon: Sparkles },
  { href: "/research", key: "navResearch", icon: Activity },
  { href: "/hardware-setup", key: "navHardware", icon: Wrench },
  { href: "/crops", key: "navCrops", icon: Sprout },
  { href: "/robot", key: "navRobot", icon: Bot },
  { href: "/treatments", key: "navTreatments", icon: ShieldAlert },
  { href: "/analytics", key: "navAnalytics", icon: TrendingUp },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const {
    lang,
    setLang,
    t,
    uiMode,
    setUiMode,
    theme,
    toggleTheme,
    user,
    logout,
    operatingMode,
    switchOperatingMode,
    robotConnected,
    unoStatus,
    hardwareConnected,
    emergencyStop,
    triggerEstop,
    resetEstop,
    networkError,
    refreshGlobalStatus,
    setShowOnboarding,
  } = useApp();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div
      className={`min-h-screen bg-sand-100 text-graphite-900 transition-colors dark:bg-graphite-950 dark:text-sand-100 ${
        lang === "ar" ? "font-arabic" : "font-sans"
      }`}
    >
      <OnboardingModal />

      {/* Top Industrial Header */}
      <header className="sticky top-0 z-30 border-b border-sand-300 bg-sand-50/95 backdrop-blur dark:border-graphite-800 dark:bg-graphite-900/95">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-2 px-3 py-2.5 sm:px-5">
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label="Menu"
              className="rounded-lg border border-sand-300 p-2 lg:hidden dark:border-graphite-700"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <Link href="/" className="flex items-center gap-2.5">
              <img src="/icon.svg" alt="TerraNexus AI" className="h-9 w-9 rounded-lg shadow-sm" />
              <div className="leading-tight">
                <div className="text-base font-extrabold tracking-tight text-forest-800 dark:text-sand-50">
                  {t("brand")}
                </div>
                <div className="hidden text-[11px] font-medium text-graphite-700 sm:block dark:text-sand-300">
                  {t("subtitle")}
                </div>
              </div>
            </Link>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            {/* Farmer / Expert Mode Toggle */}
            <div className="flex rounded-xl border border-sand-300 bg-sand-200/70 p-0.5 text-xs font-semibold dark:border-graphite-700 dark:bg-graphite-800">
              <button
                onClick={() => setUiMode("farmer")}
                data-testid="mode-farmer-btn"
                className={`rounded-lg px-2.5 py-1.5 transition ${
                  uiMode === "farmer"
                    ? "bg-forest-800 text-sand-50 shadow-sm"
                    : "text-graphite-700 dark:text-sand-300"
                }`}
              >
                {t("farmerMode")}
              </button>
              <button
                onClick={() => setUiMode("expert")}
                data-testid="mode-expert-btn"
                className={`rounded-lg px-2.5 py-1.5 transition ${
                  uiMode === "expert"
                    ? "bg-forest-800 text-sand-50 shadow-sm"
                    : "text-graphite-700 dark:text-sand-300"
                }`}
              >
                {t("expertMode")}
              </button>
            </div>

            {/* Simulation / Physical Switch */}
            <div className="hidden rounded-xl border border-sand-300 bg-sand-200/70 p-0.5 text-xs font-semibold md:flex dark:border-graphite-700 dark:bg-graphite-800">
              <button
                onClick={() => switchOperatingMode("simulation")}
                data-testid="hw-sim-btn"
                className={`rounded-lg px-2.5 py-1.5 transition ${
                  operatingMode === "simulation"
                    ? "bg-amber-600 text-white shadow-sm"
                    : "text-graphite-700 dark:text-sand-300"
                }`}
              >
                {t("simulationMode")}
              </button>
              <button
                onClick={() => switchOperatingMode("physical")}
                data-testid="hw-physical-btn"
                className={`rounded-lg px-2.5 py-1.5 transition ${
                  operatingMode === "physical"
                    ? "bg-emerald-700 text-white shadow-sm"
                    : "text-graphite-700 dark:text-sand-300"
                }`}
              >
                {t("physicalMode")}
              </button>
            </div>

            {/* Global Hardware Connection Pill (Uno USB priority, explicit Recorded Replay badge) */}
            <span
              data-testid="robot-connection-pill"
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${
                unoStatus?.connected
                  ? unoStatus?.is_stale
                    ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
                    : "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
                  : unoStatus?.is_replay
                  ? "bg-indigo-100 text-indigo-900 dark:bg-indigo-950 dark:text-indigo-200"
                  : robotConnected
                  ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-300"
              }`}
            >
              {unoStatus?.connected || unoStatus?.is_replay ? (
                <Usb className="h-3.5 w-3.5" />
              ) : robotConnected ? (
                <Wifi className="h-3.5 w-3.5" />
              ) : (
                <WifiOff className="h-3.5 w-3.5" />
              )}
              <span className="hidden sm:inline">
                {unoStatus?.connected
                  ? `UNO ${unoStatus.port}${unoStatus.is_stale ? " (Stale)" : " Live"}`
                  : unoStatus?.is_replay
                  ? "RECORDED COM6 REPLAY"
                  : robotConnected
                  ? operatingMode === "simulation"
                    ? `${t("connected")} (Sim)`
                    : t("connected")
                  : t("offline")}
              </span>
            </span>

            {/* Language Switch */}
            <button
              onClick={() => setLang(lang === "en" ? "ar" : "en")}
              data-testid="lang-toggle-btn"
              className="rounded-lg border border-sand-300 bg-white px-2.5 py-1.5 text-xs font-bold text-forest-800 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
            >
              {lang === "en" ? "العربية" : "EN"}
            </button>

            {/* Theme Switch */}
            <button
              onClick={toggleTheme}
              aria-label="Toggle theme"
              data-testid="theme-toggle-btn"
              className="rounded-lg border border-sand-300 bg-white p-1.5 text-graphite-800 hover:bg-sand-200 dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
            >
              {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </button>

            {/* Onboarding Guide */}
            <button
              onClick={() => setShowOnboarding(true)}
              aria-label={t("startOnboarding")}
              className="hidden rounded-lg border border-sand-300 bg-white p-1.5 text-graphite-800 hover:bg-sand-200 sm:inline-flex dark:border-graphite-700 dark:bg-graphite-800 dark:text-sand-100"
            >
              <HelpCircle className="h-4 w-4" />
            </button>

            {/* Global Emergency Stop */}
            {emergencyStop ? (
              <button
                onClick={resetEstop}
                data-testid="header-reset-estop-btn"
                className="inline-flex items-center gap-1.5 rounded-xl bg-amber-600 px-3 py-1.5 text-xs font-extrabold text-white shadow hover:bg-amber-700"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                {t("resetEstop")}
              </button>
            ) : (
              <button
                onClick={triggerEstop}
                data-testid="header-estop-btn"
                className="inline-flex items-center gap-1.5 rounded-xl bg-red-600 px-3 py-1.5 text-xs font-extrabold text-white shadow hover:bg-red-700"
              >
                <OctagonAlert className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">{t("estopButton")}</span>
                <span className="sm:hidden">E-STOP</span>
              </button>
            )}
          </div>
        </div>

        {/* Network Error / Recovery Banner */}
        {networkError && (
          <div
            data-testid="network-error-banner"
            className="flex items-center justify-between bg-red-700 px-4 py-2 text-xs font-semibold text-white"
          >
            <span>{t("networkError")}</span>
            <button
              onClick={refreshGlobalStatus}
              className="rounded bg-white/20 px-2.5 py-1 hover:bg-white/30"
            >
              {t("retryNow")}
            </button>
          </div>
        )}

        {/* Discreet Evaluation Workspace Indicator */}
        {isVercelDemoMode() && (
          <div
            data-testid="vercel-demo-banner"
            className="border-b border-forest-700/40 bg-forest-900 px-4 py-1 text-center text-[11px] font-medium text-sand-100"
          >
            {lang === "ar"
              ? "مساحة التقييم التفاعلية • قياسات COM6 المسجّلة ونماذج الري العلمية (وصّل جهاز ويندوز محلياً للقراءة المباشرة عبر USB)"
              : "Evaluation Workspace • Recorded COM6 Telemetry & Scientific Irrigation Models (Connect local Windows gateway for live USB hardware)"}
          </div>
        )}

        {/* Physical Mode Isolation Notice (hidden when Arduino Uno USB is connected) */}
        {unoStatus?.is_replay && (
        <div
          data-testid="recorded-replay-banner"
          className="border-b border-indigo-400 bg-indigo-700 px-4 py-2 text-center text-xs font-bold text-white"
        >
          RECORDED PHYSICAL HARDWARE SESSION — COM6 • Replayed from verified Arduino Uno capture (34 packets, 0 errors, UNCALIBRATED) — not currently connected live hardware.
        </div>
      )}
      {operatingMode === "physical" && !hardwareConnected && !unoStatus?.is_replay && (
          <div
            data-testid="physical-offline-banner"
            className="bg-amber-900/90 px-4 py-1.5 text-center text-xs font-medium text-amber-100"
          >
            {t("noFallbackNotice")}
          </div>
        )}
      </header>

      <div className="mx-auto flex max-w-[1600px]">
        {/* Desktop Sidebar */}
        <aside className="hidden w-60 shrink-0 border-e border-sand-300 bg-sand-50/70 p-3 lg:block dark:border-graphite-800 dark:bg-graphite-900/60">
          <nav className="space-y-1">
            {NAV_ITEMS.map(({ href, key, icon: Icon }) => {
              const active = pathname === href;
              return (
                <Link
                  key={href}
                  href={href}
                  className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                    active
                      ? "bg-forest-800 text-sand-50 shadow-sm"
                      : "text-graphite-800 hover:bg-sand-200 dark:text-sand-200 dark:hover:bg-graphite-800"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{t(key)}</span>
                </Link>
              );
            })}
          </nav>

          <div className="mt-6 rounded-xl border border-sand-300 bg-white/80 p-3 text-xs dark:border-graphite-800 dark:bg-graphite-800/80">
            <div className="flex items-center gap-1.5 font-bold text-forest-800 dark:text-emerald-300">
              <Activity className="h-3.5 w-3.5" />
              <span>{unoStatus?.connected ? `TerraNode UNO • ${unoStatus.port}` : "TerraNode UNO / Protocol v1.0"}</span>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-graphite-700 dark:text-sand-300">
              {unoStatus?.connected
                ? `Live Physical USB (${unoStatus.total_readings ?? 0} pkts, ${unoStatus.freshness_seconds ?? 0}s fresh)`
                : operatingMode === "simulation"
                ? t("simulatedBadge")
                : t("physicalBadge")}
            </p>
            <p className="mt-1 font-mono text-[10px] text-graphite-700/80 dark:text-sand-400">
              The Elites • Al Dhafra UAE
            </p>
          </div>
        </aside>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-40 bg-black/50 lg:hidden" onClick={() => setMobileMenuOpen(false)}>
            <aside
              className="h-full w-72 bg-sand-50 p-4 shadow-xl dark:bg-graphite-900"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="mb-4 flex items-center justify-between">
                <span className="font-bold text-forest-800 dark:text-sand-50">{t("brand")}</span>
                <button onClick={() => setMobileMenuOpen(false)} className="p-1">
                  <X className="h-5 w-5" />
                </button>
              </div>
              <div className="mb-3 flex gap-1">
                <button
                  onClick={() => switchOperatingMode("simulation")}
                  className={`flex-1 rounded-lg py-1.5 text-xs font-bold ${
                    operatingMode === "simulation" ? "bg-amber-600 text-white" : "bg-sand-200 dark:bg-graphite-800"
                  }`}
                >
                  {t("simulationMode")}
                </button>
                <button
                  onClick={() => switchOperatingMode("physical")}
                  className={`flex-1 rounded-lg py-1.5 text-xs font-bold ${
                    operatingMode === "physical" ? "bg-emerald-700 text-white" : "bg-sand-200 dark:bg-graphite-800"
                  }`}
                >
                  {t("physicalMode")}
                </button>
              </div>
              <nav className="space-y-1">
                {NAV_ITEMS.map(({ href, key, icon: Icon }) => {
                  const active = pathname === href;
                  return (
                    <Link
                      key={href}
                      href={href}
                      onClick={() => setMobileMenuOpen(false)}
                      className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold ${
                        active
                          ? "bg-forest-800 text-sand-50"
                          : "text-graphite-800 hover:bg-sand-200 dark:text-sand-200 dark:hover:bg-graphite-800"
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                      <span>{t(key)}</span>
                    </Link>
                  );
                })}
              </nav>
            </aside>
          </div>
        )}

        {/* Main Content */}
        <main className="min-w-0 flex-1 p-3 sm:p-5 lg:p-6">
          {user && (
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sand-300 bg-sand-50 px-3 py-1.5 text-xs dark:border-graphite-800 dark:bg-graphite-900">
              <div className="flex items-center gap-2">
                <span
                  data-testid="auth-role-badge"
                  className={`rounded-md px-2 py-0.5 font-bold ${
                    user.role === "operator"
                      ? "bg-forest-800 text-sand-50"
                      : "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200"
                  }`}
                >
                  {user.username} • {user.role === "operator" ? t("operatorRole") : t("viewerRole")}
                </span>
                {user.role === "viewer" && (
                  <span className="text-graphite-700 dark:text-sand-300">{t("readOnlyBanner")}</span>
                )}
              </div>
              <button
                type="button"
                data-testid="logout-btn"
                onClick={logout}
                className="inline-flex items-center gap-1 rounded-lg border border-sand-300 px-2 py-1 font-semibold hover:bg-sand-200 dark:border-graphite-700 dark:hover:bg-graphite-800"
              >
                <LogOut className="h-3.5 w-3.5" />
                {t("signOut")}
              </button>
            </div>
          )}
          <AuthGate>{children}</AuthGate>
        </main>
      </div>
    </div>
  );
}
