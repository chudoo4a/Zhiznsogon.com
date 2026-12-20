const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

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
  const res = await fetch(`${getApiBase()}${path.startsWith("/") ? path : `/${path}`}`, {
    ...options,
    headers,
    credentials: "include",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401) {
      setAuthToken(null);
      if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("auth:unauthorized"));
      throw new Error("UNAUTHORIZED");
    }
    const msg = (data && data.error && data.error.message) || res.statusText || "Request failed";
    throw new Error(msg);
  }
  return data as T;
}
