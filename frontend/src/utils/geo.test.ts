import { describe, it, expect } from "vitest";
import { calcRouteDistanceKm, appendPoint, updatePointAt, removeLastPoint, haversineKm, snapToRoute } from "./geo";

describe("geo utils", () => {
  it("haversineKm returns 0 for same point", () => {
    expect(haversineKm({ lat: 0, lng: 0 }, { lat: 0, lng: 0 })).toBe(0);
  });

  it("calcRouteDistanceKm returns 0 for < 2 points", () => {
    expect(calcRouteDistanceKm([])).toBe(0);
    expect(calcRouteDistanceKm([{ lat: 1, lng: 2 }])).toBe(0);
  });

  it("calcRouteDistanceKm sums distances", () => {
    const pts = [
      { lat: 0, lng: 0 },
      { lat: 0, lng: 1 }, // ~111km at equator roughly
    ];
    const d = calcRouteDistanceKm(pts);
    expect(d).toBeGreaterThan(100);
    expect(d).toBeLessThan(120);
  });

  it("appendPoint adds a point", () => {
    const pts = [{ lat: 1, lng: 2 }];
    const next = appendPoint(pts, 3, 4);
    expect(next).toHaveLength(2);
    expect(next[1]).toEqual({ lat: 3, lng: 4 });
    expect(pts).toHaveLength(1); // immutable
  });

  it("updatePointAt updates correctly", () => {
    const pts = [{ lat: 1, lng: 2 }, { lat: 3, lng: 4 }];
    const next = updatePointAt(pts, 1, 5, 6);
    expect(next[1]).toEqual({ lat: 5, lng: 6 });
    expect(updatePointAt(pts, -1, 0, 0)).toBe(pts);
    expect(updatePointAt(pts, 5, 0, 0)).toBe(pts);
  });

  it("removeLastPoint removes last", () => {
    const pts = [{ lat: 1, lng: 2 }, { lat: 3, lng: 4 }];
    expect(removeLastPoint(pts)).toHaveLength(1);
    expect(removeLastPoint([])).toEqual([]);
  });
});


describe("snapToRoute", () => {
  it("snaps point near route segment", () => {
    const route = [{ lat: 0, lng: 0 }, { lat: 0, lng: 0.01 }];
    const p = { lat: 0.0001, lng: 0.005 }; // ~11m north of middle
    const snapped = snapToRoute(p, route, 0.05);
    expect(snapped.lat).toBeCloseTo(0, 4);
    expect(snapped.lng).toBeCloseTo(0.005, 4);
  });

  it("keeps point when far from route", () => {
    const route = [{ lat: 0, lng: 0 }, { lat: 0, lng: 0.01 }];
    const p = { lat: 1, lng: 1 };
    const snapped = snapToRoute(p, route, 0.05);
    expect(snapped).toEqual(p);
  });
});
