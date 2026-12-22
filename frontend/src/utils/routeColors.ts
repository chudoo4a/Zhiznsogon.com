type Pt = { lat: number; lng: number };

export const SEGMENT_COLORS = ["#ff3b30", "#00e676", "#2979ff", "#ff9100", "#e040fb", "#00e5ff", "#ffea00", "#76ff03"] as const;
export const DEFAULT_SEGMENT_COLOR = SEGMENT_COLORS[0];

const PALETTE = [
  "#1e88e5", // blue
  "#43a047", // green
  "#fb8c00", // orange
  "#8e24aa", // purple
  "#00acc1", // cyan
  "#e53935", // red
  "#6d4c41", // brown
  "#3949ab", // indigo
  "#7cb342", // lime
  "#d81b60", // pink
  "#00897b", // teal
  "#f4511e", // deep orange
];

function bbox(points: Pt[]) {
  let minLat = Infinity, maxLat = -Infinity, minLng = Infinity, maxLng = -Infinity;
  for (const p of points) {
    if (p.lat < minLat) minLat = p.lat;
    if (p.lat > maxLat) maxLat = p.lat;
    if (p.lng < minLng) minLng = p.lng;
    if (p.lng > maxLng) maxLng = p.lng;
  }
  return { minLat, maxLat, minLng, maxLng };
}

function boxesClose(a: ReturnType<typeof bbox>, b: ReturnType<typeof bbox>, margin = 0.2) {
  return !(a.maxLat + margin < b.minLat || b.maxLat + margin < a.minLat || a.maxLng + margin < b.minLng || b.maxLng + margin < a.minLng);
}

function segmentsIntersect(a1: Pt, a2: Pt, b1: Pt, b2: Pt) {
  const d = (p: Pt, q: Pt, r: Pt) => (q.lng - p.lng) * (r.lat - p.lat) - (q.lat - p.lat) * (r.lng - p.lng);
  const o1 = d(a1, a2, b1), o2 = d(a1, a2, b2), o3 = d(b1, b2, a1), o4 = d(b1, b2, a2);
  if ((o1 > 0) !== (o2 > 0) && (o3 > 0) !== (o4 > 0)) return true;
  return false;
}

function routesIntersectOrClose(ptsA: Pt[], ptsB: Pt[]) {
  if (ptsA.length === 0 || ptsB.length === 0) return false;
  const ba = bbox(ptsA), bb = bbox(ptsB);
  if (!boxesClose(ba, bb, 1.2)) return false;
  // start/end points are often visually important (same city / nearby starts)
  const anchorsA = [ptsA[0], ptsA[ptsA.length - 1]];
  const anchorsB = [ptsB[0], ptsB[ptsB.length - 1]];
  for (const a of anchorsA) {
    for (const b of anchorsB) {
      const dlat = a.lat - b.lat;
      const dlng = a.lng - b.lng;
      if (dlat * dlat + dlng * dlng < 0.2 * 0.2) return true; // ~22km for start/end proximity
    }
  }
  // sample points for cheap proximity check
  const stepA = Math.max(1, Math.floor(ptsA.length / 80));
  const stepB = Math.max(1, Math.floor(ptsB.length / 80));
  for (let i = 0; i < ptsA.length; i += stepA) {
    for (let j = 0; j < ptsB.length; j += stepB) {
      const dlat = ptsA[i].lat - ptsB[j].lat;
      const dlng = ptsA[i].lng - ptsB[j].lng;
      if (dlat * dlat + dlng * dlng < 0.15 * 0.15) return true; // ~16km proximity
    }
  }
  // sparse segment intersection check
  const sa = Math.max(1, Math.floor(ptsA.length / 40));
  const sb = Math.max(1, Math.floor(ptsB.length / 40));
  for (let i = 0; i < ptsA.length - 1; i += sa) {
    for (let j = 0; j < ptsB.length - 1; j += sb) {
      if (segmentsIntersect(ptsA[i], ptsA[Math.min(i + sa, ptsA.length - 1)], ptsB[j], ptsB[Math.min(j + sb, ptsB.length - 1)])) return true;
    }
  }
  return false;
}

export function assignRouteColors<T extends { id: string; route_points?: Pt[] | null }>(trips: T[]): Record<string, string> {
  const items = trips.filter(t => (t.route_points?.length || 0) > 0);
  const neighbors = new Map<string, Set<string>>();
  for (const t of items) neighbors.set(t.id, new Set());
  for (let i = 0; i < items.length; i++) {
    for (let j = i + 1; j < items.length; j++) {
      const a = items[i], b = items[j];
      if (routesIntersectOrClose(a.route_points || [], b.route_points || [])) {
        neighbors.get(a.id)!.add(b.id);
        neighbors.get(b.id)!.add(a.id);
      }
    }
  }
  // stable order
  const ordered = [...items].sort((a, b) => (neighbors.get(b.id)?.size || 0) - (neighbors.get(a.id)?.size || 0) || a.id.localeCompare(b.id));
  const colorById: Record<string, string> = {};
  for (const t of ordered) {
    const used = new Set<string>();
    for (const nid of neighbors.get(t.id) || []) {
      const c = colorById[nid];
      if (c) used.add(c);
    }
    // pick first unused palette color; if all used, pick least-used among neighbors
    let chosen = PALETTE.find(c => !used.has(c));
    if (!chosen) {
      // fallback: least used among neighbors to minimize collisions
      const counts = new Map<string, number>();
      for (const c of PALETTE) counts.set(c, 0);
      for (const nid of neighbors.get(t.id) || []) {
        const c = colorById[nid];
        if (c) counts.set(c, (counts.get(c) || 0) + 1);
      }
      chosen = [...counts.entries()].sort((a, b) => a[1] - b[1])[0]?.[0] || PALETTE[0];
    }
    colorById[t.id] = chosen;
  }
  return colorById;
}

export function getRouteColor(colorById: Record<string, string>, id: string): string {
  return colorById[id] || "#1e88e5";
}

// Small deterministic offset so routes sharing the same road remain both visible.
export function offsetRoutePoints<T extends Pt>(pts: T[], routeId: string): T[] {
  if (pts.length === 0) return pts;
  let h = 0;
  for (let i = 0; i < routeId.length; i++) h = (h * 31 + routeId.charCodeAt(i)) | 0;
  const bucket = ((h % 9) + 9) % 9; // 0..8
  const step = 0.00045; // ~50m per step
  const d = (bucket - 4) * step;
  if (d === 0) return pts;
  return pts.map((p) => ({ ...p, lat: p.lat + d, lng: p.lng + d * 0.55 }));
}

