"use client";

import React, { useState } from "react";
import { Lock, ShieldCheck } from "lucide-react";
import { useApp } from "./AppContext";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const { authReady, user, login, lang, setLang, t } = useApp();
  const [username, setUsername] = useState("operator");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!authReady) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center p-6 text-sm text-graphite-700 dark:text-sand-300">
        {lang === "ar" ? "جارٍ التحقق من الجلسة..." : "Checking session..."}
      </div>
    );
  }

  if (user) {
    return <>{children}</>;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      setPassword("");
    } catch (err: any) {
      setError(err?.message || "Invalid credentials");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto my-10 max-w-md rounded-2xl border border-sand-300 bg-sand-50 p-6 shadow-md dark:border-graphite-800 dark:bg-graphite-900">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-forest-800 text-sand-50">
            <Lock className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-extrabold text-forest-800 dark:text-sand-50">
              {t("brand")} — {t("signIn")}
            </h1>
            <p className="text-xs text-graphite-700 dark:text-sand-300">
              {lang === "ar"
                ? "تسجيل دخول المشغّل أو المشاهد المحلي"
                : "Local Operator or Read-Only Viewer Sign-In"}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setLang(lang === "en" ? "ar" : "en")}
          className="rounded-lg border border-sand-300 px-2.5 py-1 text-xs font-bold dark:border-graphite-700"
        >
          {lang === "en" ? "العربية" : "EN"}
        </button>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label
            htmlFor="tn-username"
            className="mb-1 block text-xs font-semibold text-graphite-700 dark:text-sand-300"
          >
            {lang === "ar" ? "اسم المستخدم (operator أو viewer)" : "Username (operator or viewer)"}
          </label>
          <input
            id="tn-username"
            data-testid="login-username"
            type="text"
            autoComplete="username"
            required
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className="w-full rounded-xl border border-sand-300 bg-white px-3 py-2 text-sm text-graphite-900 outline-none focus:border-forest-700 dark:border-graphite-700 dark:bg-graphite-950 dark:text-sand-100"
          />
        </div>

        <div>
          <label
            htmlFor="tn-password"
            className="mb-1 block text-xs font-semibold text-graphite-700 dark:text-sand-300"
          >
            {lang === "ar" ? "كلمة المرور" : "Password"}
          </label>
          <input
            id="tn-password"
            data-testid="login-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-xl border border-sand-300 bg-white px-3 py-2 text-sm text-graphite-900 outline-none focus:border-forest-700 dark:border-graphite-700 dark:bg-graphite-950 dark:text-sand-100"
          />
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-red-300 bg-red-50 px-3 py-2 text-xs font-semibold text-red-800 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
          >
            {error}
          </div>
        )}

        <button
          type="submit"
          data-testid="login-submit"
          disabled={submitting}
          className="w-full rounded-xl bg-forest-800 px-4 py-2.5 text-sm font-bold text-sand-50 transition hover:bg-forest-700 disabled:opacity-60"
        >
          {submitting
            ? lang === "ar"
              ? "جارٍ تسجيل الدخول..."
              : "Signing in..."
            : t("signIn")}
        </button>
      </form>

      <div className="mt-4 flex items-start gap-2 rounded-xl border border-sand-300 bg-sand-100/80 p-3 text-xs text-graphite-700 dark:border-graphite-800 dark:bg-graphite-950 dark:text-sand-300">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-forest-700 dark:text-emerald-400" />
        <p>
          {lang === "ar"
            ? "يتم ضبط كلمات المرور محلياً عبر متغيرات البيئة (.env) أو ملف .terranexus-lab-secrets.env. بيانات الروبوت الفعلي مفصولة عن حسابات المستخدمين."
            : "Credentials are configured locally via .env or auto-generated in .terranexus-lab-secrets.env (chmod 600). Physical robot device tokens are strictly separated from user accounts."}
        </p>
      </div>
    </div>
  );
}
