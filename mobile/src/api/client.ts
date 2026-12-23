import { API_BASE_URL } from "./config";

type HttpMethod = "GET" | "POST" | "PATCH" | "DELETE";

let authToken: string | null = null;

export function setAuthToken(token: string | null) {
  authToken = token;
}

export function getAuthToken() {
  return authToken;
}

export async function apiRequest<T>(path: string, options?: { method?: HttpMethod; body?: unknown; token?: string | null }): Promise<T> {
  const method = options?.method ?? "GET";
  const token = options?.token ?? authToken;
  const res = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: options?.body !== undefined ? JSON.stringify(options.body) : undefined,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message = (data as any)?.error?.message || (data as any)?.detail || `HTTP ${res.status}`;
    throw new Error(message);
  }
  return data as T;
}
