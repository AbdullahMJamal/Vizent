/**
 * Browser calls same-origin /backend/* which Next.js proxies to Cloud Run API.
 */

const TOKEN_KEY = "vizent_token";

const API =
  typeof window === "undefined"
    ? (process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "")
    : "/backend";

function authHeaders(): HeadersInit {
  if (typeof window === "undefined") return {};
  const token = localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function friendlyError(res: Response, path: string): Promise<string> {
  const text = await res.text().catch(() => "");
  try {
    const j = JSON.parse(text) as { detail?: unknown; error?: string };
    if (typeof j.detail === "string") return j.detail;
    if (typeof j.error === "string") return j.error;
    if (Array.isArray(j.detail) && j.detail[0]) {
      const d = j.detail[0] as { msg?: string; loc?: (string | number)[]; type?: string };
      const field = Array.isArray(d.loc) ? String(d.loc[d.loc.length - 1]) : "";
      if (d.msg?.includes("at least 8")) return "Password must be at least 8 characters";
      if (d.type === "missing") return `Missing required field${field ? `: ${field}` : ""}`;
      if (d.type === "string_too_short") return `${field || "Value"} is too short`;
      if (d.type === "value_error") return d.msg || "Invalid value";
      return d.msg || "Invalid input — check the form and try again";
    }
  } catch {
    /* ignore */
  }
  if (res.status === 401) return "Please sign in again";
  if (res.status === 403) return "You don’t have permission for that";
  if (res.status === 404) return "Not found — it may have been removed or the link is wrong";
  if (res.status === 409) return "Already exists — try signing in instead";
  if (res.status === 502 || res.status === 503) return "Service temporarily unavailable — retry in a moment";
  if (res.status >= 500)
    return "Server error — try again. On an empty store, add a supplier on Orders first; demo re-seed is only for View demo store";
  return text?.slice(0, 160) || `Request failed (${res.status})`;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const url = path.startsWith("http") ? path : `${API}${path}`;
  const res = await fetch(url, {
    method,
    headers: {
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...authHeaders(),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await friendlyError(res, path));
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export async function apiGet<T>(path: string): Promise<T> {
  return request<T>("GET", path);
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  return request<T>("POST", path, body ?? {});
}

export async function apiPatch<T>(path: string, body?: unknown): Promise<T> {
  return request<T>("PATCH", path, body ?? {});
}

export async function apiDelete<T>(path: string): Promise<T> {
  return request<T>("DELETE", path);
}

export { API };
