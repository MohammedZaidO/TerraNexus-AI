const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

// In-memory Bearer token fallback (never persisted to localStorage) so embedded HTTPS iframe previews work even when third-party cookies are blocked.
let inMemoryAccessToken: string | null = null;

export function setInMemoryAuthToken(token: string | null): void {
  inMemoryAccessToken = token;
}

export async function apiFetch<T = any>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    cache: "no-store",
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(inMemoryAccessToken ? { Authorization: `Bearer ${inMemoryAccessToken}` } : {}),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      detail = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail || err);
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    return res.json();
  }
  return (await res.text()) as unknown as T;
}

export function fmtVal(v: number | null | undefined, unit = "", unavailableLabel = "— (null)"): string {
  if (v === null || v === undefined || Number.isNaN(v)) {
    return unavailableLabel;
  }
  return `${v}${unit}`;
}
