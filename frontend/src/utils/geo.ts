export type LatLng = { lat: number; lng: number };

export function haversineKm(a: LatLng, b: LatLng): number {
  const R = 6371;
  const dLat = ((b.lat - a.lat) * Math.PI) / 180;
  const dLng = ((b.lng - a.lng) * Math.PI) / 180;
  const lat1 = (a.lat * Math.PI) / 180;
  const lat2 = (b.lat * Math.PI) / 180;
  const sinDLat = Math.sin(dLat / 2);
  const sinDLng = Math.sin(dLng / 2);
  const h = sinDLat * sinDLat + Math.cos(lat1) * Math.cos(lat2) * sinDLng * sinDLng;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}

export function calcRouteDistanceKm(points: LatLng[]): number {
  if (points.length < 2) return 0;
  let dist = 0;
  for (let i = 1; i < points.length; i++) {
    dist += haversineKm(points[i - 1], points[i]);
  }
  return dist;
}

export function appendPoint(points: LatLng[], lat: number, lng: number): LatLng[] {
  return [...points, { lat, lng }];
}

export function updatePointAt(points: LatLng[], idx: number, lat: number, lng: number): LatLng[] {
  if (idx < 0 || idx >= points.length) return points;
  const next = [...points];
  next[idx] = { lat, lng };
  return next;
}

export function removeLastPoint(points: LatLng[]): LatLng[] {
  if (points.length === 0) return points;
  return points.slice(0, -1);
}

function projectKm(p: LatLng, refLat: number): { x: number; y: number } {
  const k = 111.32;
  return { x: p.lng * k * Math.cos((refLat * Math.PI) / 180), y: p.lat * k };
}

function unprojectKm(x: number, y: number, refLat: number): LatLng {
  const k = 111.32;
  return { lat: y / k, lng: x / (k * Math.cos((refLat * Math.PI) / 180)) };
}

export function nearestPointOnSegment(p: LatLng, a: LatLng, b: LatLng): { point: LatLng; distanceKm: number } {
  const refLat = (a.lat + b.lat + p.lat) / 3;
  const P = projectKm(p, refLat);
  const A = projectKm(a, refLat);
  const B = projectKm(b, refLat);
  const ABx = B.x - A.x;
  const ABy = B.y - A.y;
  const ab2 = ABx * ABx + ABy * ABy;
  let t = 0;
  if (ab2 > 0) t = ((P.x - A.x) * ABx + (P.y - A.y) * ABy) / ab2;
  t = Math.max(0, Math.min(1, t));
  const closest = unprojectKm(A.x + ABx * t, A.y + ABy * t, refLat);
  return { point: closest, distanceKm: haversineKm(p, closest) };
}

export function snapToRoute(point: LatLng, routePoints: LatLng[], maxDistanceKm = 0.05): LatLng {
  if (routePoints.length < 2) return point;
  let best: LatLng = point;
  let bestDist = Infinity;
  for (let i = 1; i < routePoints.length; i++) {
    const { point: cand, distanceKm } = nearestPointOnSegment(point, routePoints[i - 1], routePoints[i]);
    if (distanceKm < bestDist) {
      bestDist = distanceKm;
      best = cand;
    }
  }
  return bestDist <= maxDistanceKm ? best : point;
}
