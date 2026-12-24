import { API_BASE_URL } from "./config";

type HttpMethod = "GET" | "POST" | "PATCH" | "DELETE";

export const API_TIMEOUT_MS = 20000;

export class ApiError extends Error {
  status: number;
  code?: string;
  requestId?: string;

  constructor(message: string, status: number, code?: string, requestId?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

let authToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setAuthToken(token: string | null) {
  authToken = token;
}

export function getAuthToken() {
  return authToken;
}

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

function isAuthEndpoint(path: string) {
  return path === "/auth/login" || path === "/auth/register";
}

export async function apiRequest<T>(
  path: string,
  options?: { method?: HttpMethod; body?: unknown; token?: string | null; timeoutMs?: number },
): Promise<T> {
  const method = options?.method ?? "GET";
  const token = options?.token ?? authToken;
  const timeoutMs = options?.timeoutMs ?? API_TIMEOUT_MS;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: {
        Accept: "application/json",
        ...(options?.body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: options?.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });
  } catch (e: any) {
    if (e && e.name === "AbortError") {
      throw new ApiError("Превышено время ожидания ответа сервера", 0, "TIMEOUT");
    }
    throw new ApiError(e?.message || "Нет соединения с сервером", 0, "NETWORK");
  } finally {
    clearTimeout(timer);
  }

  const data: any = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = data?.error;
    const detail = typeof data?.detail === "string" ? data.detail : undefined;
    const message = err?.message || detail || `HTTP ${res.status}`;
    const apiError = new ApiError(message, res.status, err?.code, err?.metadata?.request_id || err?.request_id);
    if (res.status === 401 && token && !isAuthEndpoint(path)) {
      authToken = null;
      unauthorizedHandler?.();
    }
    throw apiError;
  }
  return data as T;
}
