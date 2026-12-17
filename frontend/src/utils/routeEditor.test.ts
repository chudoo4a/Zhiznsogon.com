import { describe, it, expect } from "vitest";
import {
  emptyRouteEditor,
  startRouteEditing,
  stopRouteEditing,
  addRoutePoint,
  updateRoutePoint,
  undoLastRoutePoint,
  clearRouteEditor,
  canSaveRoute,
} from "./routeEditor";

describe("routeEditor", () => {
  it("starts empty", () => {
    expect(emptyRouteEditor()).toEqual({ isDrawing: false, points: [] });
  });

  it("starts editing with existing points copy", () => {
    const src = [{ lat: 1, lng: 2 }];
    const s = startRouteEditing(src);
    expect(s.isDrawing).toBe(true);
    expect(s.points).toEqual(src);
    expect(s.points).not.toBe(src);
  });

  it("adds point only while drawing", () => {
    const s0 = emptyRouteEditor();
    expect(addRoutePoint(s0, 1, 2)).toEqual(s0);
    const s1 = startRouteEditing([]);
    const s2 = addRoutePoint(s1, 1, 2);
    expect(s2.points).toEqual([{ lat: 1, lng: 2 }]);
  });

  it("updates and ignores invalid index", () => {
    const s1 = startRouteEditing([{ lat: 1, lng: 2 }]);
    expect(updateRoutePoint(s1, 0, 3, 4).points[0]).toEqual({ lat: 3, lng: 4 });
    expect(updateRoutePoint(s1, 5, 3, 4)).toEqual(s1);
  });

  it("undo removes last point", () => {
    const s1 = startRouteEditing([{ lat: 1, lng: 2 }, { lat: 3, lng: 4 }]);
    expect(undoLastRoutePoint(s1).points).toEqual([{ lat: 1, lng: 2 }]);
    expect(undoLastRoutePoint(emptyRouteEditor())).toEqual(emptyRouteEditor());
  });

  it("stop/clear/canSave", () => {
    let s = startRouteEditing([{ lat: 1, lng: 2 }, { lat: 3, lng: 4 }]);
    expect(canSaveRoute(s)).toBe(false);
    s = stopRouteEditing(s);
    expect(s.isDrawing).toBe(false);
    expect(canSaveRoute(s)).toBe(true);
    expect(clearRouteEditor()).toEqual({ isDrawing: false, points: [] });
  });
});
