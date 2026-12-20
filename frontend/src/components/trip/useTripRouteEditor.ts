import { useMemo, useState } from "react";
import { haversineKm } from "../../utils/geo";

export type RoutePoint = { lat: number; lng: number; elevation?: number | null; time?: string | null };

export function useTripRouteEditor(initialPoints: RoutePoint[] = []) {
  const [drawnPoints, setDrawnPoints] = useState<RoutePoint[]>([]);
  const [isDrawingRoute, setIsDrawingRoute] = useState(false);

  const drawnDistanceKm = useMemo(() => {
    let d = 0;
    for (let i = 1; i < drawnPoints.length; i++) d += haversineKm(drawnPoints[i - 1], drawnPoints[i]);
    return d;
  }, [drawnPoints]);

  function startDrawingRoute(routePoints: RoutePoint[]) {
    setDrawnPoints(routePoints.length > 0 ? routePoints.map((p) => ({ lat: p.lat, lng: p.lng })) : []);
    setIsDrawingRoute(true);
  }
  function finishDrawingRoute() { setIsDrawingRoute(false); }
  function clearDrawnRoute() { setDrawnPoints([]); setIsDrawingRoute(false); }

  return {
    drawnPoints, setDrawnPoints,
    isDrawingRoute, setIsDrawingRoute,
    drawnDistanceKm,
    startDrawingRoute, finishDrawingRoute, clearDrawnRoute,
  };
}
