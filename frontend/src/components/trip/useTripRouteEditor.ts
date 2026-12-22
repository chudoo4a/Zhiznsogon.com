import { useEffect, useMemo, useRef, useState } from "react";
import { haversineKm } from "../../utils/geo";
import { routeByRoads } from "../../utils/geoSearch";
import { apiFetch } from "../../api/client";
import { appLog } from "../../utils/logger";

function simplifyByDistance(points: RoutePoint[], minKm = 1): RoutePoint[] {
  if (points.length <= 2) return points;
  const result: RoutePoint[] = [points[0]];
  for (let i = 1; i < points.length - 1; i++) {
    if (haversineKm(result[result.length - 1], points[i]) >= minKm) result.push(points[i]);
  }
  result.push(points[points.length - 1]);
  return result;
}

export type RoutePoint = { lat: number; lng: number; elevation?: number | null; time?: string | null; label?: string | null; manual?: boolean };

type TripLike = { id: string; route_format?: string | null; original_route_json?: string | null } | null;

export function useTripRouteEditor(opts: {
  trip: TripLike;
  id?: string;
  loadData: (opts?: { silent?: boolean }) => Promise<void>;
  setActionError: (v: string | null) => void;
  setLastRouteInfo: (v: { count: number; distanceKm: number; format: string } | null) => void;
}) {
  const { trip, id, loadData, setActionError, setLastRouteInfo } = opts;
  const [drawnPoints, setDrawnPoints] = useState<RoutePoint[]>([]);
  const [isDrawingRoute, setIsDrawingRoute] = useState(false);
  const [useRoadRouting, setUseRoadRouting] = useState(false); // default off
  const [routingBusy, setRoutingBusy] = useState(false);
  const pointsRef = useRef<RoutePoint[]>([]);
  const historyRef = useRef<RoutePoint[][]>([]);
  const baselineRef = useRef<RoutePoint[]>([]);
  useEffect(() => { pointsRef.current = drawnPoints; }, [drawnPoints]);

  const drawnDistanceKm = useMemo(() => {
    let d = 0;
    for (let i = 1; i < drawnPoints.length; i++) d += haversineKm(drawnPoints[i - 1], drawnPoints[i]);
    return d;
  }, [drawnPoints]);

  function startDrawingRoute(routePoints: RoutePoint[]) {
    const pts = routePoints.length > 0 ? routePoints.map((p) => ({ ...p, lat: Number(p.lat), lng: Number(p.lng), label: p.label ?? null, manual: !!p.manual })) : [];
    // Preserve points exactly as loaded. Do not auto-mark start/end as manual for legacy routes:
    // that creates fake "main points" and can overwrite saved route metadata on confirm-save.
    const normalized = pts;
    baselineRef.current = normalized.map((p) => ({ ...p }));
    setDrawnPoints(normalized);
    historyRef.current = [];
    setIsDrawingRoute(true);
  }
  function finishDrawingRoute() { setIsDrawingRoute(false); }
  function hasUnsavedChanges() {
    const a = baselineRef.current;
    const b = drawnPoints;
    if (a.length !== b.length) return true;
    for (let i = 0; i < a.length; i++) {
      if (
        a[i].lat !== b[i].lat ||
        a[i].lng !== b[i].lng ||
        (a[i].label ?? null) !== (b[i].label ?? null) ||
        !!a[i].manual !== !!b[i].manual ||
        (a[i].elevation ?? null) !== (b[i].elevation ?? null) ||
        (a[i].time ?? null) !== (b[i].time ?? null)
      ) return true;
    }
    return false;
  }
  function rollbackToBaseline() {
    setDrawnPoints(baselineRef.current.map((p) => ({ ...p })));
    historyRef.current = [];
    setIsDrawingRoute(false);
  }
  function clearDrawnRoute() { setDrawnPoints([]); historyRef.current = []; /* keep drawing mode; user may want to redraw or save empty */ }
  function undoLastPoint() {
    const snapshot = historyRef.current.pop();
    if (snapshot) {
      setDrawnPoints(snapshot);
      return;
    }
    // Fallback (e.g. after hot reload / old state): remove last manual point and trailing auto points.
    setDrawnPoints((prev) => {
      if (prev.length === 0) return prev;
      let lastManual = -1;
      for (let i = prev.length - 1; i >= 0; i--) {
        if (prev[i].manual) { lastManual = i; break; }
      }
      if (lastManual === -1) return prev.slice(0, -1);
      if (lastManual === 0) return [];
      // keep everything before last manual point
      return prev.slice(0, lastManual);
    });
  }

  async function addPoint(lat: number, lng: number, label?: string | null) {
    const to: RoutePoint = { lat, lng, elevation: null, time: null, label: label ?? null, manual: true };
    const prev = pointsRef.current;
    const from = prev[prev.length - 1];
    // Save snapshot for one-step undo of the whole action (manual point or routed segment).
    historyRef.current.push([...prev]);
    if (!useRoadRouting || !from) {
      setDrawnPoints((p) => [...p, to]);
      return;
    }
    setRoutingBusy(true);
    try {
      const segment = await routeByRoads(from, to);
      // Avoid duplicating the first point of segment (same as "from")
      const raw = segment.length > 1 ? segment.slice(1) : [to];
      // Downsample dense road geometry for manual-edit usability.
      const simplified = raw.length > 2 ? simplifyByDistance(raw, 1) : raw;
      const toAppend: RoutePoint[] = simplified.map((p, i) => ({
        ...p,
        manual: i === simplified.length - 1,
        label: i === simplified.length - 1 ? (label ?? null) : null,
      }));
      setDrawnPoints((p) => [...p, ...toAppend]);
    } catch {
      // Fallback: straight line point
      setDrawnPoints((p) => [...p, to]);
      setActionError("Не удалось проложить по дорогам, добавлена прямая точка.");
    } finally {
      setRoutingBusy(false);
    }
  }


  function updateDrawPoint(idx: number, lat: number, lng: number) {
    const prev = pointsRef.current;
    if (idx < 0 || idx >= prev.length) return;
    historyRef.current.push([...prev]);
    const next = [...prev];
    next[idx] = { ...next[idx], lat, lng };
    setDrawnPoints(next);
  }

  function deleteDrawPoint(idx: number) {
    const prev = pointsRef.current;
    if (idx < 0 || idx >= prev.length) return;
    historyRef.current.push([...prev]);
    setDrawnPoints(prev.filter((_, i) => i !== idx));
  }

  function moveDrawPoint(idx: number, dir: -1 | 1) {
    const prev = pointsRef.current;
    const j = idx + dir;
    if (idx < 0 || j < 0 || idx >= prev.length || j >= prev.length) return;
    historyRef.current.push([...prev]);
    const next = [...prev];
    const t = next[idx]; next[idx] = next[j]; next[j] = t;
    setDrawnPoints(next);
  }

  function replaceDrawnPoints(next: RoutePoint[]) {
    const prev = pointsRef.current;
    historyRef.current.push([...prev]);
    setDrawnPoints(next);
  }

  async function saveDrawnRoute(): Promise<boolean> {
    if (!id) return false;
    // allow saving empty route (clear route)
    const format = trip?.route_format || "gpx";
    const payloadPoints = drawnPoints.map((p) => ({
      lat: p.lat,
      lng: p.lng,
      elevation: p.elevation ?? null,
      time: p.time ?? null,
      ...(p.label ? { label: p.label } : {}),
      ...(p.manual ? { manual: true } : {}),
    }));
    const manualCount = payloadPoints.filter((p: any) => p.manual).length;
    const labeledCount = payloadPoints.filter((p: any) => p.label).length;
    appLog.info("route.save.start", { tripId: id, points: payloadPoints.length, manual: manualCount, labeled: labeledCount, format });
    try {
      await apiFetch(`/trips/${id}`, {
        method: "PUT",
        body: JSON.stringify({ route_points: payloadPoints, route_format: format }),
      });
      appLog.info("route.save.ok", { tripId: id, points: payloadPoints.length, manual: manualCount, labeled: labeledCount });
      setLastRouteInfo(payloadPoints.length >= 2 ? { count: drawnPoints.length, distanceKm: drawnDistanceKm, format } : null);
      setDrawnPoints([]);
      historyRef.current = [];
      setIsDrawingRoute(false);
      await loadData({ silent: true });
      return true;
    } catch (err) {
      appLog.error("route.save.error", { tripId: id, points: payloadPoints.length, manual: manualCount, labeled: labeledCount, message: err instanceof Error ? err.message : String(err) });
      setActionError(err instanceof Error ? err.message : "Ошибка сохранения маршрута");
      return false;
    }
  }

  return {
    drawnPoints, setDrawnPoints,
    isDrawingRoute, setIsDrawingRoute,
    drawnDistanceKm,
    useRoadRouting, setUseRoadRouting,
    routingBusy,
    addPoint,
    updateDrawPoint, deleteDrawPoint, moveDrawPoint, replaceDrawnPoints,
    startDrawingRoute, finishDrawingRoute, clearDrawnRoute, undoLastPoint,
    hasUnsavedChanges, rollbackToBaseline,
    saveDrawnRoute,
  };
}
