import { describe, it, expect, vi } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useTripRouteEditor } from "./useTripRouteEditor";

vi.mock("../../api/client", () => ({
  apiFetch: vi.fn(),
}));
vi.mock("../../utils/logger", () => ({
  appLog: { info: vi.fn(), error: vi.fn(), warn: vi.fn() },
}));
vi.mock("../../utils/geoSearch", () => ({
  routeByRoads: vi.fn(),
}));

describe("useTripRouteEditor", () => {
  const baseOpts = () => ({
    trip: { id: "t1", route_format: "gpx", original_route_json: null },
    id: "t1",
    loadData: vi.fn().mockResolvedValue(undefined),
    setActionError: vi.fn(),
    setLastRouteInfo: vi.fn(),
  });

  it("starts with empty state", () => {
    const { result } = renderHook(() => useTripRouteEditor(baseOpts()));
    expect(result.current.isDrawingRoute).toBe(false);
    expect(result.current.drawnPoints).toEqual([]);
    expect(result.current.hasUnsavedChanges()).toBe(false);
  });

  it("startDrawingRoute loads baseline and has no unsaved changes initially", () => {
    const { result } = renderHook(() => useTripRouteEditor(baseOpts()));
    act(() => {
      result.current.startDrawingRoute([{ lat: 1, lng: 2 }, { lat: 3, lng: 4 }]);
    });
    expect(result.current.isDrawingRoute).toBe(true);
    expect(result.current.drawnPoints).toHaveLength(2);
    expect(result.current.hasUnsavedChanges()).toBe(false);
  });

  it("detects unsaved changes after adding a point (no road routing)", async () => {
    const { result } = renderHook(() => useTripRouteEditor(baseOpts()));
    act(() => {
      result.current.startDrawingRoute([{ lat: 1, lng: 2, manual: true }]);
    });
    await act(async () => {
      await result.current.addPoint(5, 6, "City");
    });
    expect(result.current.hasUnsavedChanges()).toBe(true);
    expect(result.current.drawnPoints).toHaveLength(2);
    expect(result.current.drawnPoints[1]).toMatchObject({ lat: 5, lng: 6, label: "City", manual: true });
  });

  it("rollbackToBaseline restores baseline and stops drawing", async () => {
    const { result } = renderHook(() => useTripRouteEditor(baseOpts()));
    act(() => {
      result.current.startDrawingRoute([{ lat: 1, lng: 2, manual: true }, { lat: 3, lng: 4, manual: true }]);
    });
    await act(async () => {
      await result.current.addPoint(5, 6, "Added");
    });
    expect(result.current.drawnPoints).toHaveLength(3);
    act(() => {
      result.current.rollbackToBaseline();
    });
    expect(result.current.isDrawingRoute).toBe(false);
    expect(result.current.drawnPoints).toHaveLength(2);
    expect(result.current.hasUnsavedChanges()).toBe(false);
  });

  it("finishDrawingRoute only stops drawing mode (keeps points)", () => {
    const { result } = renderHook(() => useTripRouteEditor(baseOpts()));
    act(() => {
      result.current.startDrawingRoute([{ lat: 1, lng: 2, manual: true }]);
    });
    act(() => {
      result.current.finishDrawingRoute();
    });
    expect(result.current.isDrawingRoute).toBe(false);
    expect(result.current.drawnPoints).toHaveLength(1);
  });

  it("does not auto-mark legacy points as manual on start", () => {
    const { result } = renderHook(() => useTripRouteEditor(baseOpts()));
    act(() => {
      result.current.startDrawingRoute([{ lat: 1, lng: 2 }, { lat: 3, lng: 4 }, { lat: 5, lng: 6 }]);
    });
    expect(result.current.drawnPoints.filter((p) => p.manual)).toHaveLength(0);
  });


  it("update/delete/move points are undoable via history", async () => {
    const { result } = renderHook(() => useTripRouteEditor(baseOpts()));
    act(() => {
      result.current.startDrawingRoute([
        { lat: 1, lng: 1, manual: true, label: "A" },
        { lat: 2, lng: 2, manual: true, label: "B" },
        { lat: 3, lng: 3, manual: true, label: "C" },
      ]);
    });

    act(() => { result.current.moveDrawPoint(0, 1); });
    expect(result.current.drawnPoints[0].label).toBe("B");
    act(() => { result.current.undoLastPoint(); });
    expect(result.current.drawnPoints[0].label).toBe("A");

    act(() => { result.current.updateDrawPoint(1, 9, 9); });
    expect(result.current.drawnPoints[1]).toMatchObject({ lat: 9, lng: 9, label: "B" });
    act(() => { result.current.undoLastPoint(); });
    expect(result.current.drawnPoints[1]).toMatchObject({ lat: 2, lng: 2, label: "B" });

    act(() => { result.current.deleteDrawPoint(1); });
    expect(result.current.drawnPoints).toHaveLength(2);
    expect(result.current.drawnPoints.map((p) => p.label)).toEqual(["A", "C"]);
    act(() => { result.current.undoLastPoint(); });
    expect(result.current.drawnPoints).toHaveLength(3);
    expect(result.current.drawnPoints.map((p) => p.label)).toEqual(["A", "B", "C"]);
  });
});
