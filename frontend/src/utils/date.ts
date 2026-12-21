export function parseServerDate(value: string): Date {
  const v = value.trim();
  // Backend stores UTC but may serialize naive datetime without timezone.
  // Treat naive ISO/SQL datetimes as UTC so browser converts to local timezone.
  if (/^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(v)) {
    return new Date(v.replace(" ", "T") + "Z");
  }
  return new Date(v);
}

export function formatServerDateTime(value?: string | null): string {
  if (!value) return "";
  const d = parseServerDate(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString();
}
