import { describe, expect, it } from "vitest";
import { formatServerDateTime, parseServerDate } from "./date";

describe("parseServerDate", () => {
  it("treats naive ISO datetime as UTC", () => {
    const d = parseServerDate("2026-12-22T05:00:00");
    expect(d.toISOString()).toBe("2026-12-22T05:00:00.000Z");
  });

  it("treats naive SQL datetime as UTC", () => {
    const d = parseServerDate("2026-12-22 05:00:00");
    expect(d.toISOString()).toBe("2026-12-22T05:00:00.000Z");
  });

  it("keeps explicit timezone", () => {
    const d = parseServerDate("2026-12-22T05:00:00Z");
    expect(d.toISOString()).toBe("2026-12-22T05:00:00.000Z");
  });
});

describe("formatServerDateTime", () => {
  it("returns empty string for empty value", () => {
    expect(formatServerDateTime(null)).toBe("");
    expect(formatServerDateTime(undefined)).toBe("");
    expect(formatServerDateTime("")).toBe("");
  });

  it("returns original value for invalid date", () => {
    expect(formatServerDateTime("not-a-date")).toBe("not-a-date");
  });

  it("formats valid date to non-empty string", () => {
    const out = formatServerDateTime("2026-12-22T05:00:00");
    expect(typeof out).toBe("string");
    expect(out.length).toBeGreaterThan(0);
  });
});
