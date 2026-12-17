import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { MapContainer, TileLayer, LayersControl, Marker, Popup, Polyline, CircleMarker, useMapEvents, useMap } from "react-leaflet";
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
  is_owner?: boolean;
  owner_name?: string | null;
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
  isDrawingRoute,
  onAddDrawPoint,
}: {
  bindMediaId: string | null;
  onPick: (lat: number, lng: number) => void;
  isDrawingRoute?: boolean;
  onAddDrawPoint?: (lat: number, lng: number) => void;
}) {
  useMapEvents({
    click(e) {
      if (isDrawingRoute && onAddDrawPoint) {
        onAddDrawPoint(e.latlng.lat, e.latlng.lng);
        return;
      }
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

type MapViewProps = {
  center: [number, number];
  zoom: number;
  bindMediaId: string | null;
  onPickMap: (lat: number, lng: number) => void;
  isDrawingRoute?: boolean;
  onAddDrawPoint?: (lat: number, lng: number) => void;
  onUpdateDrawPoint?: (index: number, lat: number, lng: number) => void;
  drawnPoints?: RoutePoint[];
  routePoints: RoutePoint[];
  showRoutePoints: boolean;
  downsampledRoutePoints: RoutePoint[];
  mediaWithCoords: MediaItem[];
  base: string;
  onUnbind: (id: string) => void;
  setActionError: (s: string | null) => void;
  loadData: () => Promise<void>;
  canEdit?: boolean;
};

function MapView(props: MapViewProps) {
  const { center, zoom: propZoom, bindMediaId, onPickMap, isDrawingRoute, onAddDrawPoint, onUpdateDrawPoint, drawnPoints = [], routePoints, showRoutePoints, downsampledRoutePoints, mediaWithCoords, base, onUnbind, setActionError, loadData, canEdit = true } = props;
  const map = useMap();
  const [zoom, setZoom] = useState(map.getZoom());
  const fittedRouteRef = useRef(false);
  useEffect(() => {
    if (routePoints.length === 0) {
      fittedRouteRef.current = false;
      return;
    }
    if (!fittedRouteRef.current && routePoints.length >= 1) {
      if (routePoints.length === 1) {
        map.setView([routePoints[0].lat, routePoints[0].lng], 14);
      } else {
        const bounds = L.latLngBounds(routePoints.map((p) => L.latLng(p.lat, p.lng)));
        map.fitBounds(bounds, { padding: [30, 30] });
      }
      fittedRouteRef.current = true;
    }
  }, [routePoints, map]);
  useEffect(() => {
    const onZoom = () => setZoom(map.getZoom());
    map.on("zoomend", onZoom);
    return () => { map.off("zoomend", onZoom); };
  }, [map]);
  const iconSize = Math.max(18, Math.min(48, zoom * 4));
  return (
    <>
      <MapController center={center} zoom={propZoom} />
      <MapClickHandler bindMediaId={canEdit ? bindMediaId : null} onPick={onPickMap} isDrawingRoute={canEdit && !!isDrawingRoute} onAddDrawPoint={onAddDrawPoint} />
      {drawnPoints.length > 1 && (
        <Polyline positions={drawnPoints.map((p) => [p.lat, p.lng])} pathOptions={{ color: "red", weight: 4 }} />
      )}
      {drawnPoints.map((p, idx) => (
        <Marker
          key={`draw-${idx}`}
          position={[p.lat, p.lng]}
          draggable
          eventHandlers={{
            dragend: (e) => {
              const pos = e.target.getLatLng();
              onUpdateDrawPoint?.(idx, pos.lat, pos.lng);
            },
          }}
        />
      ))}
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
            key={`rp-${p.lat.toFixed(5)}-${p.lng.toFixed(5)}-${idx}`}
            center={[p.lat, p.lng]}
            radius={Math.max(3, Math.min(8, zoom * 0.6))}
            pathOptions={{ color: "green", fillColor: "green", fillOpacity: 0.8 }}
          />
        ))}
      {mediaWithCoords.map((m) => {
        const thumbSrc = safeMediaUrl(base, m.thumb_url);
        const icon =
          thumbSrc && m.media_type === "photo"
            ? L.divIcon({
                className: "",
                html: `<div style="width:${iconSize}px;height:${iconSize}px;border-radius:50%;overflow:hidden;border:2px solid #6a1b9a;box-shadow:0 1px 4px rgba(0,0,0,0.4);background:#fff;"><img src="${thumbSrc.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`,
                iconSize: [iconSize, iconSize],
                iconAnchor: [iconSize / 2, iconSize / 2],
              })
            : undefined;
        return (
          <Marker
            key={m.id}
            position={[Number(m.coordinate_lat), Number(m.coordinate_lng)]}
            draggable={canEdit}
            {...(icon ? { icon } : {})}
            eventHandlers={canEdit ? {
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
            } : {}}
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
                {canEdit && (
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
                )}
              </div>
            </Popup>
          </Marker>
        );
      })}
    </>
  );
}

export default function TripDetailPage() {
  const { id } = useParams<{ id: string }>();
  const location = useLocation();
  const backTo = (location.state as { from?: string } | null)?.from === "/" ? "/" : "/my";
  const backLabel = backTo === "/" ? "← На стартовую" : "← К списку";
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
  const [selectedMediaId, setSelectedMediaId] = useState<string | null>(null);
  const [chatMessages, setChatMessages] = useState<Array<{id:string;user_id:string;text:string;created_at?:string;author_name?:string}>>([]);
  const [chatText, setChatText] = useState("");
  const [chatError, setChatError] = useState<string | null>(null);
  const [chatSending, setChatSending] = useState(false);
  const [mapExpanded, setMapExpanded] = useState(false);
  const [showEmoji, setShowEmoji] = useState(false);
  const [editingName, setEditingName] = useState(false);
  const [nameDraft, setNameDraft] = useState("");
  const [isDrawingRoute, setIsDrawingRoute] = useState(false);
  const [drawnPoints, setDrawnPoints] = useState<RoutePoint[]>([]);
  const [editedRoutePoints, setEditedRoutePoints] = useState<RoutePoint[] | null>(null);
  const travelEmojis = ["✈️","🌍","🗺️","🧳","🏔️","🏕️","⛺","🚗","🚲","🛶","🚀","📸","🌴","🔥","🤪","😂","🎉","🦄","🍻","🥾","🧭","🌊","🏖️","🌋","🛸","💀","🤡"];
  const chatScrollRef = useRef<HTMLDivElement | null>(null);
  const currentIdRef = useRef(id);

  async function loadData() {
    if (!id) return;
    const loadId = id;
    setLoading(true);
    setError(null);
    setLastRouteInfo(null);
    setEditedRoutePoints(null);
    try {
      const [t, m, c] = await Promise.all([
        apiFetch<{ trip: TripDetail }>(`/trips/${loadId}`),
        apiFetch<{ media: MediaItem[] }>(`/trips/${loadId}/media`),
        apiFetch<{ messages: Array<{id:string;user_id:string;text:string;created_at?:string;author_name?:string}> }>(`/trips/${loadId}/chat`),
      ]);
      if (currentIdRef.current !== loadId) return;
      setTrip(t.trip);
      setMedia(m.media || []);
      setChatMessages(c.messages || []);
    } catch (e) {
      if (currentIdRef.current !== loadId) return;
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      if (currentIdRef.current === loadId) setLoading(false);
    }
  }

  useEffect(() => {
    currentIdRef.current = id;
    setBindMediaId(null);
    setMapExpanded(false);
    setSelectedMediaId(null);
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => {
    if (chatScrollRef.current) {
      chatScrollRef.current.scrollTop = chatScrollRef.current.scrollHeight;
    }
  }, [chatMessages]);

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files || []);
    if (files.length === 0 || !id) return;
    setUploadError(null);
    setActionError(null);
    const maxSize = 25 * 1024 * 1024;
    const allowed = files.filter((f) => {
      if (f.size > maxSize) return false;
      if (!f.type.startsWith("image/") && !f.type.startsWith("video/")) return false;
      return true;
    });
    const skipped = files.length - allowed.length;
    if (allowed.length === 0) {
      setUploadError("Нет подходящих файлов (проверка: тип image/video, максимум 25 МБ каждый)");
      e.target.value = "";
      return;
    }
    setUploading(true);
    const errors: string[] = [];
    try {
      for (const file of allowed) {
        try {
          const form = new FormData();
          form.append("file", file);
          form.append("trip_id", id);
          await apiFetch("/media/upload", { method: "POST", body: form });
        } catch (err) {
          errors.push(`${file.name}: ${err instanceof Error ? err.message : "ошибка загрузки"}`);
        }
      }
      await loadData();
      if (errors.length > 0) {
        setUploadError(
          `Загружено ${allowed.length - errors.length} из ${allowed.length}${skipped > 0 ? `, пропущено ${skipped}` : ""}. Ошибки: ${errors.slice(0, 3).join("; ")}${errors.length > 3 ? "…" : ""}`
        );
      } else if (skipped > 0) {
        setUploadError(`Загружено ${allowed.length}. Пропущено ${skipped} файл(ов) (тип/размер).`);
      }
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

  async function onSendChat() {
    if (!id || !chatText.trim() || chatSending) return;
    const sendId = id;
    setChatError(null);
    setChatSending(true);
    try {
      const res = await apiFetch<{ messages: Array<{id:string;user_id:string;text:string;created_at?:string;author_name?:string}> }>(`/trips/${sendId}/chat`, {
        method: "POST",
        body: JSON.stringify({ text: chatText.trim() }),
      });
      if (currentIdRef.current !== sendId) return;
      setChatMessages(res.messages || []);
      setChatText("");
    } catch (err) {
      if (currentIdRef.current !== sendId) return;
      setChatError(err instanceof Error ? err.message : "Ошибка отправки");
    } finally {
      if (currentIdRef.current === sendId) setChatSending(false);
    }
  }

  async function saveTripName() {
    if (!id || !trip) return;
    const newName = nameDraft.trim();
    if (!newName) {
      setEditingName(false);
      setNameDraft(trip.name);
      return;
    }
    if (newName === trip.name) {
      setEditingName(false);
      return;
    }
    try {
      const res = await apiFetch<{ trip: TripDetail }>(`/trips/${id}`, {
        method: "PUT",
        body: JSON.stringify({ name: newName }),
      });
      setTrip(res.trip);
      setEditingName(false);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Ошибка сохранения названия");
      setEditingName(false);
      setNameDraft(trip.name);
    }
  }

  function startDrawingRoute() {
    setIsDrawingRoute(true);
    // If there is an existing route, edit only kilometer markers (downsampled points)
    const basePoints = routePoints.length > 0 ? downsampledRoutePoints.slice() : [];
    setDrawnPoints(basePoints);
    setBindMediaId(null);
    setEditedRoutePoints(null);
  }
  function finishDrawingRoute() {
    setIsDrawingRoute(false);
  }
  function clearDrawnRoute() {
    setDrawnPoints([]);
    setIsDrawingRoute(false);
  }
  function undoLastDrawnPoint() {
    setDrawnPoints((prev) => prev.slice(0, -1));
  }
  function updateRoutePoint(idx: number, lat: number, lng: number) {
    setEditedRoutePoints((prev) => {
      const base = prev || routePoints.slice();
      const next = [...base];
      next[idx] = { lat, lng };
      return next;
    });
  }
  async function saveEditedRoute() {
    if (!id || !editedRoutePoints || editedRoutePoints.length < 2) return;
    try {
      await apiFetch(`/trips/${id}`, {
        method: "PUT",
        body: JSON.stringify({ route_points: editedRoutePoints, route_format: trip?.route_format || "gpx" }),
      });
      setEditedRoutePoints(null);
      await loadData();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Ошибка сохранения маршрута");
    }
  }
  async function saveDrawnRoute() {
    if (!id || drawnPoints.length < 2) return;
    try {
      await apiFetch(`/trips/${id}`, {
        method: "PUT",
        body: JSON.stringify({ route_points: drawnPoints, route_format: "gpx" }),
      });
      setLastRouteInfo({ count: drawnPoints.length, distanceKm: drawnDistanceKm, format: "gpx" });
      setDrawnPoints([]);
      setIsDrawingRoute(false);
      await loadData();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Ошибка сохранения маршрута");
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
    if (editedRoutePoints) return editedRoutePoints;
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
  }, [editedRoutePoints, trip?.route_json]);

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

  const drawnDistanceKm = useMemo(() => {
    if (drawnPoints.length < 2) return 0;
    let dist = 0;
    for (let i = 1; i < drawnPoints.length; i++) {
      dist += haversineKm(drawnPoints[i - 1], drawnPoints[i]);
    }
    return dist;
  }, [drawnPoints]);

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
          <Link to={backTo}>{backLabel}</Link>
        </p>
        <p>Загрузка...</p>
      </div>
    );
  }
  if (error || !trip) {
    return (
      <div>
        <p>
          <Link to={backTo}>{backLabel}</Link>
        </p>
        <p style={{ color: "crimson" }}>{error || "Поездка не найдена."}</p>
        <button type="button" onClick={() => void loadData()}>
          Повторить
        </button>
      </div>
    );
  }

  const base = getApiBase();
  const isOwner = !!trip.is_owner;

  return (
    <div style={{ paddingRight: 360 }}>
      <p>
        <Link to={backTo}>{backLabel}</Link>
      </p>
      {editingName && isOwner ? (
        <input
          autoFocus
          value={nameDraft}
          onChange={(e) => setNameDraft(e.target.value)}
          onBlur={() => void saveTripName()}
          onKeyDown={(e) => {
            if (e.key === "Enter") void saveTripName();
            if (e.key === "Escape") { setEditingName(false); setNameDraft(trip.name); }
          }}
          style={{ fontSize: "1.5em", fontWeight: 600, padding: 4, width: "100%", maxWidth: 500 }}
        />
      ) : (
        <h2
          onDoubleClick={() => { if (isOwner) { setNameDraft(trip.name); setEditingName(true); } }}
          style={{ cursor: isOwner ? "text" : "default" }}
          title={isOwner ? "Двойной клик для редактирования" : undefined}
        >
          {trip.name}
        </h2>
      )}
      {!isOwner && trip.owner_name && <p style={{ color: "#666" }}>Автор: {trip.owner_name}</p>}
      {trip.description && <p>{trip.description}</p>}
      <h3>Карта и чат</h3>
      {bindMediaId && (
        <p style={{ color: "#6a1b9a", fontWeight: 600 }}>
          Режим привязки: кликните по карте, чтобы поставить точку для выбранного фото.{" "}
          <button type="button" onClick={() => setBindMediaId(null)} disabled={bindBusy}>
            Отмена
          </button>
        </p>
      )}
      <div style={{ marginBottom: 8 }}>
        <div style={{ position: "relative", height: 600, width: "100%" }}>
          <div style={{ position: "absolute", top: 8, right: 8, zIndex: 1000, display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
            {isOwner && (!isDrawingRoute ? (
              <button type="button" onClick={startDrawingRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }}>
                {routePoints.length > 0 ? "Изменить маршрут" : "Нарисовать маршрут"}
              </button>
            ) : (
              <>
                <button type="button" onClick={finishDrawingRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #6a1b9a", background: "#6a1b9a", color: "#fff", cursor: "pointer" }}>
                  Закончить
                </button>
                {drawnPoints.length > 0 && (
                  <button type="button" onClick={undoLastDrawnPoint} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }}>
                    Отменить точку
                  </button>
                )}
                <button type="button" onClick={clearDrawnRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }}>
                  Очистить
                </button>
              </>
            ))}
            <button
              type="button"
              onClick={() => setMapExpanded(true)}
              style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }}
            >
              Развернуть
            </button>
          </div>
          <MapContainer center={center} zoom={mapZoom} style={{ height: "100%", width: "100%", borderRadius: 8 }}>
            <LayersControl position="topright">
              <LayersControl.BaseLayer checked name="OpenStreetMap">
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
              </LayersControl.BaseLayer>
              <LayersControl.BaseLayer name="Esri World Imagery (спутник)">
                <TileLayer
                  attribution='Tiles &copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
                  url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
                />
              </LayersControl.BaseLayer>
              <LayersControl.BaseLayer name="CyclOSM (велосипед)">
                <TileLayer
                  attribution='&copy; <a href="https://www.cyclosm.org">CyclOSM</a> | Map data &copy; OpenStreetMap contributors'
                  url="https://{s}.tile-cyclosm.openstreetmap.fr/cyclosm/{z}/{x}/{y}.png"
                />
              </LayersControl.BaseLayer>
            </LayersControl>
            <MapView
              center={center}
              zoom={mapZoom}
              bindMediaId={bindMediaId}
              onPickMap={onPickMap}
              isDrawingRoute={isDrawingRoute}
              onAddDrawPoint={(lat, lng) => setDrawnPoints((p) => [...p, { lat, lng }])}
              onUpdateDrawPoint={(i, lat, lng) => setDrawnPoints((prev) => { const n = [...prev]; n[i] = { lat, lng }; return n; })}
              drawnPoints={drawnPoints}
              routePoints={routePoints}
              showRoutePoints={showRoutePoints}
              downsampledRoutePoints={downsampledRoutePoints}
              mediaWithCoords={mediaWithCoords}
              base={base}
              onUnbind={onUnbind}
              setActionError={setActionError}
              loadData={loadData}
              canEdit={isOwner}
            />
          </MapContainer>
        </div>
        {isOwner && (isDrawingRoute || drawnPoints.length > 0) && (
          <div style={{ marginTop: 8, padding: 8, border: "1px solid #e0e0e0", borderRadius: 8, background: "#fafafa" }}>
            <div>Нарисовано точек: {drawnPoints.length}, длина: ~{drawnDistanceKm.toFixed(2)} км</div>
            {drawnPoints.length >= 2 && !isDrawingRoute && (
              <div style={{ marginTop: 6, display: "flex", gap: 8 }}>
                <button type="button" onClick={() => void saveDrawnRoute()} style={{ padding: "4px 10px" }}>
                  Сохранить маршрут
                </button>
                <button type="button" onClick={clearDrawnRoute} style={{ padding: "4px 10px" }}>
                  Очистить
                </button>
              </div>
            )}
            {isDrawingRoute && <div style={{ fontSize: 12, color: "#666", marginTop: 4 }}>Кликайте по карте, чтобы добавить точки. Нажмите «Закончить» когда готово.</div>}
          </div>
        )}
      </div>
      <details style={{ marginBottom: 16 }}>
        <summary style={{ cursor: "pointer", fontWeight: 600 }}>Настройки маршрута</summary>
        <div style={{ marginTop: 8 }}>
          <p>Формат маршрута: {trip.route_format || "—"}</p>
          <div style={{ marginBottom: 12 }}>
            {isOwner && (
              <label>
                Добавить данные маршрута (.gpx/.kml/.tcx):{" "}
                <input type="file" accept=".gpx,.kml,.tcx,application/gpx+xml,application/vnd.google-earth.kml+xml,application/xml,text/xml" onChange={onUploadRoute} disabled={uploadingRoute} />
              </label>
            )}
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
        </div>
      </details>

      <h3>Фото ({media.length})</h3>
      {isOwner && (
        <div style={{ marginBottom: 12 }}>
          <label>
            Добавить фото:{" "}
            <input type="file" accept="image/*,video/*" multiple onChange={onUpload} disabled={uploading} />
          </label>
          {uploading && <span style={{ marginLeft: 8 }}>Загрузка...</span>}
          {uploadError && <p style={{ color: "crimson" }}>{uploadError}</p>}
        </div>
      )}
      {media.length === 0 ? (
        <p>Нет медиа.</p>
      ) : (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))",
            gap: 12,
          }}
        >
          {media.map((m) => {
            const isSelected = selectedMediaId === m.id;
            const thumb = safeMediaUrl(base, m.thumb_url);
            const fileUrl = safeMediaUrl(base, m.file_url);
            return (
              <div key={m.id} style={{ display: "flex", flexDirection: "column" }}>
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => setSelectedMediaId(isSelected ? null : m.id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setSelectedMediaId(isSelected ? null : m.id);
                    }
                  }}
                  style={{
                    border: isSelected ? "2px solid #6a1b9a" : "1px solid #ddd",
                    borderRadius: 8,
                    overflow: "hidden",
                    cursor: "pointer",
                    background: "#fafafa",
                  }}
                  title="Нажмите, чтобы показать действия"
                >
                  {thumb ? (
                    <img
                      src={thumb}
                      alt={m.file_name}
                      style={{ width: "100%", aspectRatio: "1", objectFit: "cover", display: "block" }}
                    />
                  ) : (
                    <div
                      style={{
                        width: "100%",
                        aspectRatio: "1",
                        background: "#eee",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: 12,
                        color: "#666",
                      }}
                    >
                      {m.media_type}
                    </div>
                  )}
                </div>
                {isSelected && (
                  <div
                    style={{
                      marginTop: 6,
                      padding: 8,
                      border: "1px solid #e0e0e0",
                      borderRadius: 8,
                      background: "#fff",
                      boxShadow: "0 2px 6px rgba(0,0,0,0.08)",
                      fontSize: 12,
                    }}
                  >
                    <div style={{ fontWeight: 600, wordBreak: "break-word", marginBottom: 4 }}>{m.file_name}</div>
                    {m.coordinate_lat != null && m.coordinate_lng != null ? (
                      <div style={{ color: "#2e7d32", marginBottom: 6 }}>
                        Привязано: {Number(m.coordinate_lat).toFixed(4)}, {Number(m.coordinate_lng).toFixed(4)}
                      </div>
                    ) : (
                      <div style={{ color: "#666", marginBottom: 6 }}>Не привязано</div>
                    )}
                    <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                      {isOwner && (
                        <button type="button" onClick={() => setBindMediaId(m.id)} disabled={bindBusy}>
                          Привязать
                        </button>
                      )}
                      {isOwner && m.coordinate_lat != null && m.coordinate_lng != null && (
                        <button type="button" onClick={() => void onUnbind(m.id)} disabled={bindBusy}>
                          Отвязать координаты
                        </button>
                      )}
                      {fileUrl && (
                        <a href={fileUrl} target="_blank" rel="noreferrer">
                          Открыть
                        </a>
                      )}
                      {isOwner && (pendingDeleteId === m.id ? (
                        <div>
                          <div style={{ marginBottom: 4 }}>Удалить фото?</div>
                          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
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
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
      <div style={{ position: "fixed", right: 16, top: 120, width: 320, height: 400, border: "1px solid #e0e0e0", borderRadius: 12, padding: 12, display: "flex", flexDirection: "column", background: "#fff", boxShadow: "0 4px 16px rgba(0,0,0,0.12)", zIndex: 1000 }}>
        <div style={{ fontWeight: 600, marginBottom: 8 }}>Чат поездки</div>
        {chatError && <div style={{ color: "crimson", fontSize: 12, marginBottom: 4 }}>{chatError}</div>}
        <div style={{ flex: 1, overflowY: "auto", fontSize: 13, marginBottom: 8, border: "1px solid #eee", borderRadius: 8, padding: 8, background: "#fafafa" }}>
          {chatMessages.length === 0 ? (
            <div style={{ color: "#666" }}>Пока нет сообщений</div>
          ) : (
            chatMessages.map((m) => (
              <div key={m.id} style={{ marginBottom: 8, paddingBottom: 6, borderBottom: "1px solid #eee" }}>
                <div style={{ fontWeight: 600, fontSize: 12, color: "#6a1b9a" }}>{m.author_name || "Пользователь"}</div>
                <div style={{ whiteSpace: "pre-wrap", wordBreak: "break-word" }}>{m.text}</div>
              </div>
            ))
          )}
        </div>
        {isOwner && showEmoji && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginBottom: 6, padding: 6, border: "1px solid #eee", borderRadius: 8, background: "#fff", maxHeight: 120, overflowY: "auto" }}>
            {travelEmojis.map((em) => (
              <button key={em} type="button" onClick={() => { setChatText((t) => t + em); setShowEmoji(false); }} style={{ fontSize: 18, border: "none", background: "transparent", cursor: "pointer", padding: 2 }}>
                {em}
              </button>
            ))}
          </div>
        )}
        {isOwner ? (
          <div style={{ display: "flex", gap: 6 }}>
            <button type="button" onClick={() => setShowEmoji((v) => !v)} style={{ padding: "6px 8px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }} title="Эмодзи">
              😊
            </button>
            <input
              type="text"
              placeholder="Сообщение..."
              value={chatText}
              onChange={(e) => setChatText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") void onSendChat(); }}
              style={{ flex: 1, padding: 6, borderRadius: 6, border: "1px solid #ccc" }}
            />
            <button type="button" onClick={() => void onSendChat()} disabled={!chatText.trim() || chatSending}>
              Отправить
            </button>
          </div>
        ) : (
          <div style={{ fontSize: 12, color: "#666" }}>Только автор поездки может писать в чат.</div>
        )}
      </div>
      {mapExpanded && (
        <div style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.45)", zIndex: 2000, display: "flex", alignItems: "center", justifyContent: "center", padding: 16 }} onClick={() => setMapExpanded(false)}>
          <div style={{ position: "relative", width: "95vw", height: "90vh", background: "#fff", borderRadius: 12, overflow: "hidden", boxShadow: "0 8px 32px rgba(0,0,0,0.3)" }} onClick={(e) => e.stopPropagation()}>
            <div style={{ position: "absolute", top: 8, right: 8, zIndex: 2001, display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
              {isOwner && (!isDrawingRoute ? (
                <button type="button" onClick={startDrawingRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }}>
                  {routePoints.length > 0 ? "Изменить маршрут" : "Нарисовать маршрут"}
                </button>
              ) : (
                <>
                  <button type="button" onClick={finishDrawingRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #6a1b9a", background: "#6a1b9a", color: "#fff", cursor: "pointer" }}>
                    Закончить
                  </button>
                  {drawnPoints.length > 0 && (
                    <button type="button" onClick={undoLastDrawnPoint} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }}>
                      Отменить точку
                    </button>
                  )}
                  <button type="button" onClick={clearDrawnRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }}>
                    Очистить
                  </button>
                </>
              ))}
              <button type="button" onClick={() => setMapExpanded(false)} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #ccc", background: "#fff", cursor: "pointer" }}>Свернуть</button>
            </div>
            <MapContainer center={center} zoom={mapZoom} style={{ height: "100%", width: "100%" }}>
              <LayersControl position="topright">
                <LayersControl.BaseLayer checked name="OpenStreetMap">
                  <TileLayer
                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  />
                </LayersControl.BaseLayer>
                <LayersControl.BaseLayer name="Esri World Imagery (спутник)">
                  <TileLayer
                    attribution='Tiles &copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
                    url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
                  />
                </LayersControl.BaseLayer>
                <LayersControl.BaseLayer name="CyclOSM (велосипед)">
                  <TileLayer
                    attribution='&copy; <a href="https://www.cyclosm.org">CyclOSM</a> | Map data &copy; OpenStreetMap contributors'
                    url="https://{s}.tile-cyclosm.openstreetmap.fr/cyclosm/{z}/{x}/{y}.png"
                  />
                </LayersControl.BaseLayer>
              </LayersControl>
              <MapView
                center={center}
                zoom={mapZoom}
                bindMediaId={bindMediaId}
                onPickMap={onPickMap}
                isDrawingRoute={isDrawingRoute}
                onAddDrawPoint={(lat, lng) => setDrawnPoints((p) => [...p, { lat, lng }])}
                onUpdateDrawPoint={(i, lat, lng) => setDrawnPoints((prev) => { const n = [...prev]; n[i] = { lat, lng }; return n; })}
                drawnPoints={drawnPoints}
                routePoints={routePoints}
                showRoutePoints={showRoutePoints}
                downsampledRoutePoints={downsampledRoutePoints}
                mediaWithCoords={mediaWithCoords}
                base={base}
                onUnbind={onUnbind}
                setActionError={setActionError}
                loadData={loadData}
                canEdit={isOwner}
              />
            </MapContainer>
            {isOwner && (isDrawingRoute || drawnPoints.length > 0) && (
              <div style={{ position: "absolute", bottom: 8, left: 8, right: 8, background: "rgba(255,255,255,0.95)", borderRadius: 8, padding: 8, fontSize: 13, zIndex: 2001 }}>
                <div>Нарисовано точек: {drawnPoints.length}, длина: ~{drawnDistanceKm.toFixed(2)} км</div>
                {drawnPoints.length >= 2 && !isDrawingRoute && (
                  <div style={{ marginTop: 6, display: "flex", gap: 8 }}>
                    <button type="button" onClick={() => void saveDrawnRoute()} style={{ padding: "4px 10px" }}>Сохранить маршрут</button>
                    <button type="button" onClick={clearDrawnRoute} style={{ padding: "4px 10px" }}>Очистить</button>
                  </div>
                )}
                {isDrawingRoute && <div style={{ fontSize: 12, color: "#666", marginTop: 4 }}>Кликайте по карте, чтобы добавить точки. Нажмите «Закончить» когда готово.</div>}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
