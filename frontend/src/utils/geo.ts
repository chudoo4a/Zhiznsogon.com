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
