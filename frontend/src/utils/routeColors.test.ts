import { describe, expect, it } from "vitest";
import { assignRouteColors, getRouteColor, offsetRoutePoints } from "./routeColors";

describe("assignRouteColors", () => {
  it("assigns different colors to routes that are close to each other", () => {
    const trips = [
      {
        id: "a",
        route_points: [
          { lat: 54.245389, lng: 45.179178 },
          { lat: 55.41029289936987, lng: 43.8683920886395 },
        ],
      },
      {
        id: "b",
        route_points: [
          { lat: 54.16005240920255, lng: 45.21295718525325 },
          { lat: 54.18604, lng: 45.183426 },
        ],
      },
    ];

    const colors = assignRouteColors(trips);
    expect(colors.a).toBeTruthy();
    expect(colors.b).toBeTruthy();
    expect(colors.a).not.toBe(colors.b);
  });

  it("keeps far routes independent (can reuse colors when not neighbors)", () => {
    const trips = [
      { id: "a", route_points: [{ lat: 10, lng: 10 }, { lat: 11, lng: 11 }] },
      { id: "b", route_points: [{ lat: 50, lng: 50 }, { lat: 51, lng: 51 }] },
    ];
    const colors = assignRouteColors(trips);
    expect(colors.a).toBeTruthy();
    expect(colors.b).toBeTruthy();
  });
});

describe("getRouteColor", () => {
  it("returns fallback for unknown id", () => {
    expect(getRouteColor({}, "missing")).toBe("#1e88e5");
  });
});

describe("offsetRoutePoints", () => {
  it("returns same array reference when offset bucket is zero or points empty", () => {
    const empty: Array<{ lat: number; lng: number }> = [];
    expect(offsetRoutePoints(empty, "x")).toBe(empty);
  });

  it("returns shifted points for non-zero bucket route id", () => {
    const pts = [{ lat: 10, lng: 20 }, { lat: 11, lng: 21 }];
    // find an id that produces non-zero offset
    const candidates = ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j"];
    const id = candidates.find((c) => {
      const out = offsetRoutePoints(pts, c);
      return out !== pts;
    });
    expect(id).toBeTruthy();
    const out = offsetRoutePoints(pts, id!);
    expect(out).not.toBe(pts);
    expect(out).toHaveLength(2);
    expect(out[0].lat).not.toBe(pts[0].lat);
    expect(out[0].lng).not.toBe(pts[0].lng);
    // preserves other fields
    const pts2 = [{ lat: 10, lng: 20, extra: 1 }];
    const out2 = offsetRoutePoints(pts2, id!);
    expect((out2[0] as any).extra).toBe(1);
  });
});
