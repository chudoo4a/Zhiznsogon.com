import { appLog } from "../utils/logger";

const envBase = import.meta.env.VITE_API_BASE_URL as string | undefined;
const API_BASE = envBase ?? (import.meta.env.DEV ? "http://localhost:8000" : "");

export function getApiBase(): string {
  return API_BASE.replace(/\/$/, "");
}

export function getAuthToken(): string | null {
  return sessionStorage.getItem("access_token");
}

export function setAuthToken(token: string | null) {
  if (token) sessionStorage.setItem("access_token", token);
  else sessionStorage.removeItem("access_token");
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  const token = getAuthToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const method = (options.method || "GET").toUpperCase();
  const url = `${getApiBase()}${path.startsWith("/") ? path : `/${path}`}`;
  const started = performance.now();
  try {
    const res = await fetch(url, {
      ...options,
      headers,
      credentials: "include",
    });
    const data = await res.json().catch(() => ({}));
    const requestId = res.headers.get("x-request-id") || undefined;
    const durationMs = Math.round(performance.now() - started);
    if (!res.ok) {
      if (res.status === 401) {
        setAuthToken(null);
        if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("auth:unauthorized"));
        appLog.warn("api.unauthorized", { method, path, status: res.status, durationMs, requestId });
        throw new Error("UNAUTHORIZED");
      }
      const msg = (data && data.error && data.error.message) || res.statusText || "Request failed";
      appLog.warn("api.error", { method, path, status: res.status, durationMs, requestId, message: msg });
      throw new Error(msg);
    }
    appLog.info("api.ok", { method, path, status: res.status, durationMs, requestId });
    return data as T;
  } catch (e) {
    if (e instanceof Error && (e.message === "UNAUTHORIZED" || e.message)) {
      // already logged above for HTTP errors; log network errors
      if (!(e.message === "UNAUTHORIZED")) {
        // http error already logged
      }
    }
    if (e instanceof TypeError) {
      appLog.error("api.network_error", { method, path, message: e.message });
    }
    throw e;
  }
}
