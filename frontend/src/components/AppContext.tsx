"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, setInMemoryAuthToken } from "@/lib/api";
import { Lang, TRANSLATIONS, UiMode } from "@/lib/i18n";

export type OperatingMode = "simulation" | "physical";
export type UserRole = "viewer" | "operator";

export interface AuthSessionUser {
  username: string;
  role: UserRole;
}

interface AppState {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: string) => string;
  uiMode: UiMode;
  setUiMode: (m: UiMode) => void;
  theme: "light" | "dark";
  toggleTheme: () => void;
  authReady: boolean;
  user: AuthSessionUser | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  operatingMode: OperatingMode;
  switchOperatingMode: (mode: OperatingMode) => Promise<void>;
  robotConnected: boolean;
  unoStatus: any | null;
  hardwareConnected: boolean;
  emergencyStop: boolean;
  triggerEstop: () => Promise<void>;
  resetEstop: () => Promise<void>;
  networkError: string | null;
  refreshGlobalStatus: () => Promise<void>;
  showOnboarding: boolean;
  setShowOnboarding: (v: boolean) => void;
}

const AppContext = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");
  const [uiMode, setUiModeState] = useState<UiMode>("farmer");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [authReady, setAuthReady] = useState<boolean>(false);
  const [user, setUser] = useState<AuthSessionUser | null>(null);
  const [operatingMode, setOperatingMode] = useState<OperatingMode>("simulation");
  const [robotConnected, setRobotConnected] = useState<boolean>(true);
  const [unoStatus, setUnoStatus] = useState<any | null>(null);
  const [emergencyStop, setEmergencyStop] = useState<boolean>(false);
  const [networkError, setNetworkError] = useState<string | null>(null);
  const [showOnboarding, setShowOnboarding] = useState<boolean>(false);

  const checkSession = useCallback(async () => {
    try {
      const me = await apiFetch<any>("/api/auth/me");
      if (me?.authenticated && me.username && me.role) {
        setUser({ username: me.username, role: me.role });
      } else {
        setUser(null);
      }
    } catch {
      setUser(null);
    } finally {
      setAuthReady(true);
    }
  }, []);

  useEffect(() => {
    checkSession();
  }, [checkSession]);

  const login = async (username: string, password: string) => {
    const res = await apiFetch<any>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    if (res?.access_token) setInMemoryAuthToken(res.access_token);
    setUser({ username: res.username, role: res.role });
    setNetworkError(null);
  };

  const logout = async () => {
    await apiFetch("/api/auth/logout", { method: "POST" }).catch(() => {});
    setInMemoryAuthToken(null);
    setUser(null);
  };

  useEffect(() => {
    const savedLang = (localStorage.getItem("tn_lang") as Lang) || "en";
    const savedMode = (localStorage.getItem("tn_ui_mode") as UiMode) || "farmer";
    const savedTheme = (localStorage.getItem("tn_theme") as "light" | "dark") || "light";
    const seenOnboarding = localStorage.getItem("tn_onboarding_done");
    setLangState(savedLang);
    setUiModeState(savedMode);
    setTheme(savedTheme);
    if (!seenOnboarding) {
      setShowOnboarding(true);
    }
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    localStorage.setItem("tn_lang", lang);
  }, [lang]);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    localStorage.setItem("tn_theme", theme);
  }, [theme]);

  const setLang = (l: Lang) => setLangState(l);
  const setUiMode = (m: UiMode) => {
    setUiModeState(m);
    localStorage.setItem("tn_ui_mode", m);
  };
  const toggleTheme = () => setTheme((prev) => (prev === "light" ? "dark" : "light"));

  const t = useCallback(
    (key: string) => TRANSLATIONS[lang][key] || TRANSLATIONS.en[key] || key,
    [lang]
  );

  const refreshGlobalStatus = useCallback(async () => {
    if (!user) return;
    try {
      const [data, uno] = await Promise.all([
        apiFetch<any>("/api/robot/status"),
        apiFetch<any>("/api/serial/status").catch(() => null),
      ]);
      setOperatingMode(data.operating_mode);
      setRobotConnected(Boolean(data.status?.connected));
      setUnoStatus(uno);
      setEmergencyStop(Boolean(data.status?.emergency_stop));
      setNetworkError(null);
    } catch (e: any) {
      if (String(e?.message || "").includes("Authentication required")) {
        setUser(null);
        return;
      }
      setNetworkError(e?.message || "Connection lost");
    }
  }, [user]);

  useEffect(() => {
    if (!user) return;
    refreshGlobalStatus();
    const timer = setInterval(refreshGlobalStatus, 6000);
    return () => clearInterval(timer);
  }, [user, refreshGlobalStatus]);

  const switchOperatingMode = async (mode: OperatingMode) => {
    const res = await apiFetch<any>("/api/robot/mode", {
      method: "POST",
      body: JSON.stringify({ operating_mode: mode }),
    });
    setOperatingMode(res.operating_mode);
    setRobotConnected(Boolean(res.status?.connected));
    setEmergencyStop(Boolean(res.status?.emergency_stop));
  };

  const triggerEstop = async () => {
    await apiFetch("/api/robot/commands", {
      method: "POST",
      body: JSON.stringify({
        action: "EMERGENCY_STOP",
        parameters: { reason: "Operator triggered header E-STOP" },
      }),
    });
    await refreshGlobalStatus();
  };

  const resetEstop = async () => {
    await apiFetch("/api/robot/commands", {
      method: "POST",
      body: JSON.stringify({
        action: "RESET_ESTOP",
        parameters: { operator_confirmed: true },
      }),
    });
    await refreshGlobalStatus();
  };

  return (
    <AppContext.Provider
      value={{
        lang,
        setLang,
        t,
        uiMode,
        setUiMode,
        theme,
        toggleTheme,
        authReady,
        user,
        login,
        logout,
        operatingMode,
        switchOperatingMode,
        robotConnected,
        unoStatus,
        hardwareConnected: Boolean(unoStatus?.connected) || robotConnected,
        emergencyStop,
        triggerEstop,
        resetEstop,
        networkError,
        refreshGlobalStatus,
        showOnboarding,
        setShowOnboarding,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
