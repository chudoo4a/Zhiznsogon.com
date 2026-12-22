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
