import { getAuthToken } from "../api/client";

export function safeMediaUrl(
  base: string,
  p?: string | null,
  opts?: { token?: string | null; allowAbsoluteHttp?: boolean },
): string | null {
  if (!p || typeof p !== "string") return null;
  if (opts?.allowAbsoluteHttp && /^https?:\/\//i.test(p)) return p;
  if (!p.startsWith("/") || p.startsWith("//")) return null;
  const token = opts?.token ?? null;
  if (!token) return base + p;
  const sep = p.includes("?") ? "&" : "?";
  return `${base}${p}${sep}token=${encodeURIComponent(token)}`;
}

function appendToken(url: string): string {
  const token = getAuthToken();
  if (!token || !url || /[?&]token=/.test(url)) return url;
  return `${url}${url.includes("?") ? "&" : "?"}token=${encodeURIComponent(token)}`;
}

/**
 * Authenticated image URL for a backend-relative path (avatars, thumbs, files).
 * <img> tags cannot send an Authorization header, so the SPA token is passed as ?token=.
 */
export function authedImgUrl(base: string, p?: string | null, opts?: { allowAbsoluteHttp?: boolean }): string | null {
  const url = safeMediaUrl(base, p, { allowAbsoluteHttp: opts?.allowAbsoluteHttp });
  if (!url) return null;
  const isExternal = Boolean(opts?.allowAbsoluteHttp && p && /^https?:\/\//i.test(p));
  return isExternal ? url : appendToken(url);
}

/** Append the SPA token to an already-built backend URL (base-prefixed or absolute). */
export function withAuthToken(url?: string | null): string | null {
  if (!url) return null;
  return appendToken(url);
}
