export type PlaceResult = {
  displayName: string;
  lat: number;
  lng: number;
};

export async function searchPlaces(query: string, limit = 5): Promise<PlaceResult[]> {
  const q = query.trim();
  if (!q) return [];
  const url = new URL("https://nominatim.openstreetmap.org/search");
  url.searchParams.set("format", "jsonv2");
  url.searchParams.set("q", q);
  url.searchParams.set("limit", String(limit));
  url.searchParams.set("addressdetails", "1");
  url.searchParams.set("accept-language", "ru");
  const res = await fetch(url.toString(), {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) throw new Error("Не удалось выполнить поиск места");
  const data = (await res.json()) as Array<{ display_name: string; lat: string; lon: string }>;
  return (data || []).map((x) => ({ displayName: x.display_name, lat: Number(x.lat), lng: Number(x.lon) }))
    .filter((x) => Number.isFinite(x.lat) && Number.isFinite(x.lng));
}

export type RoutePoint = { lat: number; lng: number; elevation?: number | null; time?: string | null };

export async function routeByRoads(from: RoutePoint, to: RoutePoint): Promise<RoutePoint[]> {
  // OSRM public demo; optional feature. Fallback handled by caller.
  const coords = `${from.lng},${from.lat};${to.lng},${to.lat}`;
  const url = `https://router.project-osrm.org/route/v1/driving/${coords}?overview=full&geometries=geojson`;
  const res = await fetch(url, { headers: { Accept: "application/json" } });
  if (!res.ok) throw new Error("OSRM routing failed");
  const data = await res.json();
  const geom = data?.routes?.[0]?.geometry?.coordinates;
  if (!Array.isArray(geom) || geom.length < 2) throw new Error("No route geometry");
  return geom.map((c: any) => ({ lat: Number(c[1]), lng: Number(c[0]), elevation: null, time: null }))
    .filter((p: RoutePoint) => Number.isFinite(p.lat) && Number.isFinite(p.lng));
}
