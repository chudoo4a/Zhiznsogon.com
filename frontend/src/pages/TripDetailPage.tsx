import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { MapContainer, TileLayer, Marker, Popup, Polyline, CircleMarker, useMapEvents, useMap } from "react-leaflet";
import L from "leaflet";
import { apiFetch, getApiBase, getAuthToken } from "../api/client";

import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";
delete (L.Icon.Default.prototype as unknown as { _getIconUrl?: unknown })._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});

type TripDetail = {
  id: string;
  name: string;
  description?: string | null;
  route_format?: string;
  route_json?: string;
};

type MediaItem = {
  id: string;
  file_name: string;
  media_type: string;
  thumb_url?: string | null;
  file_url?: string | null;
  coordinate_lat?: number | null;
  coordinate_lng?: number | null;
};

type RoutePoint = { lat: number; lng: number };

function MapClickHandler({
  bindMediaId,
  onPick,
}: {
  bindMediaId: string | null;
  onPick: (lat: number, lng: number) => void;
}) {
  useMapEvents({
    click(e) {
      if (!bindMediaId) return;
      onPick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

function MapController({ center, zoom }: { center: [number, number]; zoom: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, zoom);
  }, [map, center[0], center[1], zoom]);
  return null;
}

function safeMediaUrl(base: string, p?: string | null): string | null {
  if (!p || typeof p !== "string") return null;
  if (!p.startsWith("/") || p.startsWith("//")) return null;
  const token = getAuthToken();
  const sep = p.includes("?") ? "&" : "?";
  return base + p + (token ? `${sep}token=${encodeURIComponent(token)}` : "");
}

function haversineKm(a: { lat: number; lng: number }, b: { lat: number; lng: number }): number {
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

export default function TripDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [trip, setTrip] = useState<TripDetail | null>(null);
  const [media, setMedia] = useState<MediaItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadingRoute, setUploadingRoute] = useState(false);
  const [routeError, setRouteError] = useState<string | null>(null);
  const [lastRouteInfo, setLastRouteInfo] = useState<{ count: number; distanceKm: number; format: string } | null>(null);
  const [showRoutePoints, setShowRoutePoints] = useState(false);
  const [bindMediaId, setBindMediaId] = useState<string | null>(null);
  const [bindBusy, setBindBusy] = useState(false);
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null);

  async function loadData() {
    if (!id) return;
    setLoading(true);
    setError(null);
    setLastRouteInfo(null);
    try {
      const [t, m] = await Promise.all([
        apiFetch<{ trip: TripDetail }>(`/trips/${id}`),
        apiFetch<{ media: MediaItem[] }>(`/trips/${id}/media`),
      ]);
      setTrip(t.trip);
      setMedia(m.media || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !id) return;
    setUploadError(null);
    setActionError(null);
    const maxSize = 25 * 1024 * 1024;
    if (file.size > maxSize) {
      setUploadError("Файл слишком большой (макс. 25 МБ)");
      e.target.value = "";
      return;
    }
    if (!file.type.startsWith("image/") && !file.type.startsWith("video/")) {
      setUploadError("Неподдерживаемый тип файла (нужны изображения или видео)");
      e.target.value = "";
      return;
    }
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("trip_id", id);
      await apiFetch("/media/upload", { method: "POST", body: form });
      await loadData();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Ошибка загрузки файла");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function onUploadRoute(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !id) return;
    setRouteError(null);
    setActionError(null);
    setUploadingRoute(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const parsed = await apiFetch<{
        format: string;
        points: Array<{ lat: number; lng: number }>;
        count: number;
        total_distance_km?: number;
      }>("/routes/parse", { method: "POST", body: form });
      await apiFetch(`/trips/${id}`, {
        method: "PUT",
        body: JSON.stringify({ route_points: parsed.points, route_format: parsed.format }),
      });
      setLastRouteInfo({
        count: parsed.count,
        distanceKm: typeof parsed.total_distance_km === "number" ? parsed.total_distance_km : 0,
        format: parsed.format,
      });
      await loadData();
    } catch (err) {
      setRouteError(err instanceof Error ? err.message : "Ошибка загрузки маршрута");
    } finally {
      setUploadingRoute(false);
      e.target.value = "";
    }
  }

  async function onPickMap(lat: number, lng: number) {
    if (!bindMediaId) return;
    setBindBusy(true);
    setActionError(null);
    try {
      await apiFetch(`/media/${bindMediaId}`, {
        method: "PATCH",
        body: JSON.stringify({ lat, lng }),
      });
      setBindMediaId(null);
      await loadData();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось привязать координаты");
    } finally {
      setBindBusy(false);
    }
  }

  async function onUnbind(mediaId: string) {
    setActionError(null);
    try {
      await apiFetch(`/media/${mediaId}`, {
        method: "PATCH",
        body: JSON.stringify({ clear_coordinates: true }),
      });
      await loadData();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось отвязать");
    }
  }

  async function onDeleteMedia(mediaId: string) {
    setActionError(null);
    try {
      await apiFetch(`/media/${mediaId}`, { method: "DELETE" });
      if (bindMediaId === mediaId) setBindMediaId(null);
      setPendingDeleteId(null);
      await loadData();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось удалить фото");
    }
  }

  const routePoints = useMemo<RoutePoint[]>(() => {
    if (!trip?.route_json) return [];
    try {
      const parsed = JSON.parse(trip.route_json);
      if (!Array.isArray(parsed)) return [];
      return parsed
        .map((p: { lat?: number; lng?: number }) => ({
          lat: Number(p.lat),
          lng: Number(p.lng),
        }))
        .filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lng));
    } catch {
      return [];
    }
  }, [trip?.route_json]);

  const downsampledRoutePoints = useMemo<RoutePoint[]>(() => {
    if (routePoints.length === 0) return [];
    const result: RoutePoint[] = [routePoints[0]];
    for (let i = 1; i < routePoints.length; i++) {
      const d = haversineKm(result[result.length - 1], routePoints[i]);
      if (d >= 1.0) {
        result.push(routePoints[i]);
      }
    }
    const last = routePoints[routePoints.length - 1];
    const lastKept = result[result.length - 1];
    if (lastKept.lat !== last.lat || lastKept.lng !== last.lng) {
      result.push(last);
    }
    return result;
  }, [routePoints]);

  const routeInfoDisplay = useMemo(() => {
    if (lastRouteInfo) return lastRouteInfo;
    if (routePoints.length === 0) return null;
    let dist = 0;
    for (let i = 1; i < routePoints.length; i++) {
      dist += haversineKm(routePoints[i - 1], routePoints[i]);
    }
    return { count: routePoints.length, distanceKm: dist, format: trip?.route_format || "—" };
  }, [lastRouteInfo, routePoints, trip?.route_format]);

  const mediaWithCoords = useMemo(
    () =>
      media.filter(
        (m) =>
          m.coordinate_lat != null &&
          m.coordinate_lng != null &&
          Number.isFinite(Number(m.coordinate_lat)) &&
          Number.isFinite(Number(m.coordinate_lng))
      ),
    [media]
  );

  const center: [number, number] = useMemo(() => {
    if (routePoints.length > 0) return [routePoints[0].lat, routePoints[0].lng];
    if (mediaWithCoords.length > 0)
      return [Number(mediaWithCoords[0].coordinate_lat), Number(mediaWithCoords[0].coordinate_lng)];
    return [55.7558, 37.6173];
  }, [routePoints, mediaWithCoords]);
  const mapZoom = routePoints.length > 0 || mediaWithCoords.length > 0 ? 10 : 5;

  if (loading) {
    return (
      <div>
        <p>
          <Link to="/">← К списку</Link>
        </p>
        <p>Загрузка...</p>
      </div>
    );
  }
  if (error || !trip) {
    return (
      <div>
        <p>
          <Link to="/">← К списку</Link>
        </p>
        <p style={{ color: "crimson" }}>{error || "Поездка не найдена."}</p>
        <button type="button" onClick={() => void loadData()}>
          Повторить
        </button>
      </div>
    );
  }

  const base = getApiBase();

  return (
    <div>
      <p>
        <Link to="/">← К списку</Link>
      </p>
      <h2>{trip.name}</h2>
      {trip.description && <p>{trip.description}</p>}
      <p>Формат маршрута: {trip.route_format || "—"}</p>
      <div style={{ marginBottom: 12 }}>
        <label>
          Добавить данные маршрута (.gpx/.kml/.tcx):{" "}
          <input type="file" accept=".gpx,.kml,.tcx,application/gpx+xml,application/vnd.google-earth.kml+xml,application/xml,text/xml" onChange={onUploadRoute} disabled={uploadingRoute} />
        </label>
        {uploadingRoute && <span style={{ marginLeft: 8 }}>Загрузка маршрута...</span>}
        {routeError && <p style={{ color: "crimson" }}>{routeError}</p>}
        {routeInfoDisplay && (
          <p style={{ marginTop: 4 }}>
            Точек маршрута: {routeInfoDisplay.count}, ~{routeInfoDisplay.distanceKm.toFixed(2)} км (формат {routeInfoDisplay.format})
          </p>
        )}
        {routePoints.length > 0 && (
          <label style={{ display: "block", marginTop: 4 }}>
            <input
              type="checkbox"
              checked={showRoutePoints}
              onChange={(e) => setShowRoutePoints(e.target.checked)}
            />{" "}
            Показывать точки маршрута (не чаще 1 на км, показано {downsampledRoutePoints.length})
          </label>
        )}
      </div>
      {actionError && <p style={{ color: "crimson" }}>{actionError}</p>}

      <h3>Карта</h3>
      {bindMediaId && (
        <p style={{ color: "#6a1b9a", fontWeight: 600 }}>
          Режим привязки: кликните по карте, чтобы поставить точку для выбранного фото.{" "}
          <button type="button" onClick={() => setBindMediaId(null)} disabled={bindBusy}>
            Отмена
          </button>
        </p>
      )}
      <div style={{ height: 400, width: "100%", marginBottom: 16 }}>
        <MapContainer center={center} zoom={mapZoom} style={{ height: "100%", width: "100%" }}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <MapController center={center} zoom={mapZoom} />
          <MapClickHandler bindMediaId={bindMediaId} onPick={onPickMap} />
          {routePoints.length > 1 && (
            <Polyline positions={routePoints.map((p) => [p.lat, p.lng])} pathOptions={{ color: "blue" }} />
          )}
          {routePoints.length >= 1 && (
            <Marker position={[routePoints[0].lat, routePoints[0].lng]}>
              <Popup>Старт маршрута</Popup>
            </Marker>
          )}
          {routePoints.length > 1 && (
            <Marker position={[routePoints[routePoints.length - 1].lat, routePoints[routePoints.length - 1].lng]}>
              <Popup>Финиш маршрута</Popup>
            </Marker>
          )}
          {showRoutePoints &&
            downsampledRoutePoints.map((p, idx) => (
              <CircleMarker
                key={`rp-${idx}`}
                center={[p.lat, p.lng]}
                radius={4}
                pathOptions={{ color: "green", fillColor: "green", fillOpacity: 0.8 }}
              />
            ))}
          {mediaWithCoords.map((m) => {
            const thumbSrc = safeMediaUrl(base, m.thumb_url);
            const icon =
              thumbSrc && m.media_type === "photo"
                ? L.divIcon({
                    className: "",
                    html: `<div style="width:44px;height:44px;border-radius:50%;overflow:hidden;border:2px solid #6a1b9a;box-shadow:0 1px 4px rgba(0,0,0,0.4);background:#fff;"><img src="${thumbSrc.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`,
                    iconSize: [44, 44],
                    iconAnchor: [22, 22],
                  })
                : undefined;
            return (
              <Marker
                key={m.id}
                position={[Number(m.coordinate_lat), Number(m.coordinate_lng)]}
                draggable
                {...(icon ? { icon } : {})}
                eventHandlers={{
                  dragend: (e) => {
                    const pos = e.target.getLatLng();
                    void (async () => {
                      try {
                        setActionError(null);
                        await apiFetch(`/media/${m.id}`, {
                          method: "PATCH",
                          body: JSON.stringify({ lat: pos.lat, lng: pos.lng }),
                        });
                        await loadData();
                      } catch (err) {
                        setActionError(err instanceof Error ? err.message : "Не удалось переместить маркер");
                      }
                    })();
                  },
                }}
              >
                <Popup>
                  <div>
                    <strong>{m.file_name}</strong>
                    <br />
                    {thumbSrc && (
                      <img
                        src={thumbSrc}
                        alt={m.file_name}
                        style={{ maxWidth: 200, display: "block", marginTop: 4 }}
                      />
                    )}
                    <div style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        onClick={() => {
                          if (window.confirm("Удалить привязку координат у этого фото? Маркер будет убран с карты.")) {
                            void onUnbind(m.id);
                          }
                        }}
                      >
                        Удалить привязку
                      </button>
                    </div>
                  </div>
                </Popup>
              </Marker>
            );
          })}
        </MapContainer>
      </div>

      <h3>Фото ({media.length})</h3>
      <div style={{ marginBottom: 12 }}>
        <label>
          Добавить фото:{" "}
          <input type="file" accept="image/*,video/*" onChange={onUpload} disabled={uploading} />
        </label>
        {uploading && <span style={{ marginLeft: 8 }}>Загрузка...</span>}
        {uploadError && <p style={{ color: "crimson" }}>{uploadError}</p>}
      </div>
      {media.length === 0 ? (
        <p>Нет медиа.</p>
      ) : (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
          {media.map((m) => (
            <div key={m.id} style={{ width: 200, border: "1px solid #ddd", padding: 6, borderRadius: 4 }}>
              {safeMediaUrl(base, m.thumb_url) ? (
                <img
                  src={safeMediaUrl(base, m.thumb_url)!}
                  alt={m.file_name}
                  style={{ width: 188, height: 188, objectFit: "cover", borderRadius: 4 }}
                />
              ) : (
                <div style={{ width: 188, height: 188, background: "#eee" }} />
              )}
              <div style={{ fontSize: 12, wordBreak: "break-word", marginTop: 4 }}>{m.file_name}</div>
              {m.coordinate_lat != null && m.coordinate_lng != null ? (
                <div style={{ fontSize: 11, color: "#555" }}>
                  📍 {Number(m.coordinate_lat).toFixed(4)}, {Number(m.coordinate_lng).toFixed(4)}
                </div>
              ) : (
                <div style={{ fontSize: 11, color: "#999" }}>Без координат</div>
              )}
              <div style={{ marginTop: 6, display: "flex", flexDirection: "column", gap: 4 }}>
                <button type="button" onClick={() => setBindMediaId(m.id)} disabled={bindBusy}>
                  Привязать на карте
                </button>
                {m.coordinate_lat != null && m.coordinate_lng != null && (
                  <button type="button" onClick={() => void onUnbind(m.id)} disabled={bindBusy}>
                    Отвязать
                  </button>
                )}
                {safeMediaUrl(base, m.file_url) && (
                  <a href={safeMediaUrl(base, m.file_url)!} target="_blank" rel="noreferrer">
                    Открыть файл
                  </a>
                )}
                {pendingDeleteId === m.id ? (
                  <div style={{ fontSize: 12 }}>
                    <div style={{ marginBottom: 4 }}>Удалить фото? Файл будет в корзине на сервере.</div>
                    <div style={{ display: "flex", gap: 6 }}>
                      <button type="button" onClick={() => void onDeleteMedia(m.id)} disabled={bindBusy} style={{ color: "#b00" }}>
                        Да, удалить
                      </button>
                      <button type="button" onClick={() => setPendingDeleteId(null)} disabled={bindBusy}>
                        Отмена
                      </button>
                    </div>
                  </div>
                ) : (
                  <button type="button" onClick={() => setPendingDeleteId(m.id)} disabled={bindBusy} style={{ color: "#b00" }}>
                    Удалить
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
