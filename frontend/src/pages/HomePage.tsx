import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import {
  Box,
  Typography,
  Alert,
  List,
  ListItemButton,
  ListItemText,
  CircularProgress,
  Divider,
} from "@mui/material";
import { AppButton, AppCard } from "../components/ui";
import AddIcon from "@mui/icons-material/Add";
import { MapContainer, Marker, Popup, Polyline, useMap, CircleMarker } from "react-leaflet";
import { BaseMapLayers } from "../components/map/BaseMapLayers";
import { CompassOverlay } from "../components/map/CompassOverlay";
import L from "leaflet";
import { apiFetch, getApiBase, getAuthToken } from "../api/client";
import { assignRouteColors, getRouteColor, offsetRoutePoints } from "../utils/routeColors";
import { useAuth } from "../contexts/AuthContext";
import { WallCreateTripForm } from "../components/wall/WallCreateTripForm";
import { TripChatPanel } from "../components/trip/TripChatPanel";
import { authedImgUrl, safeMediaUrl } from "../utils/mediaUrl";
import type { CSSProperties } from "react";

const WALL_BACKGROUNDS: Array<{ id: string; name: string; style: CSSProperties }> = [
  { id: "page", name: "Как страница", style: { background: "#E5F0FA" } },
  { id: "paper", name: "Бумага", style: { background: "linear-gradient(180deg,#fffdf9 0%,#f7f2ea 100%)" } },
  { id: "sand", name: "Песок", style: { background: "linear-gradient(135deg,#f6efe4 0%,#efe2c8 100%)" } },
  { id: "sea", name: "Море", style: { background: "linear-gradient(180deg,#eef8ff 0%,#d8ecfb 100%)" } },
  { id: "forest", name: "Лес", style: { background: "linear-gradient(180deg,#f2f8f1 0%,#dfeee0 100%)" } },
  { id: "sunset", name: "Закат", style: { background: "linear-gradient(135deg,#fff3e8 0%,#f7d9c9 50%,#f2e6d8 100%)" } },
];

function mediaThumbUrl(mediaId: string | null | undefined): string | null {
  if (!mediaId) return null;
  return authedImgUrl(getApiBase(), `/media/${encodeURIComponent(mediaId)}/thumb`);
}

import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";
delete (L.Icon.Default.prototype as unknown as { _getIconUrl?: unknown })._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});

type TripSummary = {
  id: string;
  name: string;
  description?: string | null;
  route_format?: string;
  created_at?: string;
};

type MediaItem = {
  id: string;
  file_name: string;
  media_type: string;
  coordinate_lat: string | number | null;
  coordinate_lng: string | number | null;
  thumb_url?: string | null;
  file_url?: string | null;
};

type MapTrip = {
  id: string;
  name: string;
  user_id: string;
  owner_name: string;
  is_owner: boolean;
  route_points: Array<{lat:number; lng:number}>;
};



function FitBounds({ points, fitKey, defaultCenter, defaultZoom }: { points: Array<[number, number]>; fitKey: string; defaultCenter: [number, number]; defaultZoom: number }) {
  const map = useMap();
  const lastKeyRef = useRef<string>("");
  useEffect(() => {
    if (fitKey === lastKeyRef.current) return;
    lastKeyRef.current = fitKey;
    if (fitKey === "none") {
      map.setView(defaultCenter, defaultZoom);
      return;
    }
    if (points.length === 0) {
      // Selected trip but points not loaded yet — wait for points.
      return;
    }
    if (points.length === 1) {
      map.setView(points[0], 14);
      return;
    }
    const bounds = L.latLngBounds(points.map((p) => L.latLng(p[0], p[1])));
    map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 });
  }, [fitKey, points, map, defaultCenter, defaultZoom]);
  return null;
}
export default function HomePage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [trips, setTrips] = useState<TripSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newOpacity, setNewOpacity] = useState(1);
  const [newBg, setNewBg] = useState("page");
  const [newCover, setNewCover] = useState<string | null>(null);
  const [newRoutePoints, setNewRoutePoints] = useState<any[] | null>(null);
  const [newRouteName, setNewRouteName] = useState("");
  const [newRouteFormat, setNewRouteFormat] = useState("gpx");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionTripId, setActionTripId] = useState<string | null>(null);
  const [selectedTripId, setSelectedTripId] = useState<string | null>(null);
  const selectedTripIdRef = useRef<string | null>(null);
  const [selectedRoutePoints, setSelectedRoutePoints] = useState<Array<{lat:number;lng:number}>>([]);
  const [selectedTripMedia, setSelectedTripMedia] = useState<MediaItem[]>([]);
  const [mapTrips, setMapTrips] = useState<MapTrip[]>([]);
  const routeColors = useMemo(() => assignRouteColors(mapTrips), [mapTrips]);
  const [showTripsLayer, setShowTripsLayer] = useState(true);
  const showTripsLayerBeforeSelectRef = useRef<boolean>(true);
  const newDescInputRef = useRef<HTMLTextAreaElement | HTMLInputElement | null>(null);

  const loadTrips = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<{ trips: TripSummary[] }>("/trips");
      setTrips(data.trips || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки поездок");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTrips();
  }, [loadTrips]);

  useEffect(() => {
    // My Trips page: show own trips on map (including private ones).
    let cancelled = false;
    void (async () => {
      try {
        const details = await Promise.all(trips.map(async (t) => {
          try {
            const d = await apiFetch<{ trip: { id:string; name:string; user_id:string; route_json:string } }>(`/trips/${t.id}`);
            const parsed = JSON.parse(d.trip.route_json || "[]");
            const route_points = Array.isArray(parsed)
              ? parsed.map((p: any) => ({ lat: Number(p.lat), lng: Number(p.lng) }))
                  .filter((p: any) => Number.isFinite(p.lat) && Number.isFinite(p.lng))
              : [];
            return { id: t.id, name: t.name, user_id: d.trip.user_id, owner_name: user?.display_name || user?.username || "", is_owner: true, route_points } as MapTrip;
          } catch {
            return null;
          }
        }));
        if (!cancelled) setMapTrips(details.filter(Boolean) as MapTrip[]);
      } catch {
        if (!cancelled) setMapTrips([]);
      }
    })();
    return () => { cancelled = true; };
  }, [trips, user?.display_name, user?.username]);

  async function createTrip() {
    if (!newName.trim()) return;
    setCreating(true);
    setError(null);
    try {
      const created = await apiFetch<{ trip: TripSummary & { id: string } }>("/trips", {
        method: "POST",
        body: JSON.stringify({ name: newName.trim(), description: newDesc, route_points: newRoutePoints || [], route_format: newRouteFormat || "gpx" }),
      });
      const tripId = (created as any)?.trip?.id;
      if (tripId) {
        const patch: any = { wall_opacity: newOpacity, wall_bg: newBg };
        if (newCover) patch.cover_media_id = newCover;
        try { await apiFetch(`/wall/items/${tripId}`, { method: "PUT", body: JSON.stringify(patch) }); } catch { /* non-blocking */ }
      }
      setCreateOpen(false);
      setNewName(""); setNewDesc(""); setNewOpacity(1); setNewBg("page"); setNewCover(null); setNewRoutePoints(null); setNewRouteName(""); setNewRouteFormat("gpx");
      await loadTrips();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка создания поездки");
    } finally {
      setCreating(false);
    }
  }

  async function uploadCoverForNew(file: File) {
    setBusyId("new");
    try {
      const base = getApiBase();
      const form = new FormData(); form.append("file", file);
      const res = await fetch(`${base}/media/upload`, { method: "POST", headers: getAuthToken() ? { Authorization: `Bearer ${getAuthToken()}` } : {}, body: form });
      const data = await res.json(); if (!res.ok || !data?.media?.id) throw new Error(data?.error?.message || "Ошибка загрузки");
      setNewCover(data.media.id);
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка загрузки аватара"); }
    finally { setBusyId(null); }
  }

  async function parseRouteFile(file: File) {
    try {
      const base = getApiBase();
      const form = new FormData(); form.append("file", file);
      const res = await fetch(`${base}/routes/parse`, { method: "POST", headers: getAuthToken() ? { Authorization: `Bearer ${getAuthToken()}` } : {}, body: form });
      const data = await res.json();
      if (!res.ok || !Array.isArray(data?.points)) throw new Error(data?.error?.message || "Не удалось разобрать маршрут");
      setNewRoutePoints(data.points); setNewRouteName(file.name); setNewRouteFormat((data?.format as string) || "gpx");
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка чтения маршрута"); }
  }

  function insertEmojiNew(token: string) {
    const el = newDescInputRef.current as any;
    const value = newDesc || "";
    const start = el && typeof el.selectionStart === "number" ? el.selectionStart : value.length;
    const end = el && typeof el.selectionEnd === "number" ? el.selectionEnd : value.length;
    const next = value.slice(0, start) + token + value.slice(end);
    setNewDesc(next);
    requestAnimationFrame(() => { if (el && typeof el.focus === "function") { el.focus(); const pos = start + token.length; if (typeof el.setSelectionRange === "function") el.setSelectionRange(pos, pos); } });
  }

  async function deleteTrip(tripId: string) {
    if (!window.confirm("Удалить поездку?")) return;
    setError(null);
    try {
      await apiFetch(`/trips/${tripId}`, { method: "DELETE" });
      if (selectedTripId === tripId) { setSelectedTripId(null); setSelectedRoutePoints([]); setSelectedTripMedia([]); }
      setActionTripId(null);
      await loadTrips();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка удаления поездки");
    }
  }

  async function onSelectTrip(t: TripSummary) {
    if (selectedTripId === t.id) {
      selectedTripIdRef.current = null;
      setSelectedTripId(null);
      setActionTripId(null);
      setSelectedRoutePoints([]);
      setSelectedTripMedia([]);
      setShowTripsLayer(showTripsLayerBeforeSelectRef.current);
      return;
    }
    showTripsLayerBeforeSelectRef.current = showTripsLayer;
    setShowTripsLayer(false);
    selectedTripIdRef.current = t.id;
    setSelectedTripId(t.id);
    setActionTripId(t.id);
    setSelectedRoutePoints([]);
    setSelectedTripMedia([]);
    try {
      const [tripData, mediaData] = await Promise.all([
        apiFetch<{ trip: { route_json: string } }>(`/trips/${t.id}`),
        apiFetch<{ media: MediaItem[] }>(`/trips/${t.id}/media`),
      ]);
      if (selectedTripIdRef.current !== t.id) return;
      const parsed = JSON.parse(tripData.trip.route_json || "[]");
      if (Array.isArray(parsed)) {
        const pts = parsed
          .map((p: { lat?: number; lng?: number }) => ({ lat: Number(p.lat), lng: Number(p.lng) }))
          .filter((p: { lat: number; lng: number }) => Number.isFinite(p.lat) && Number.isFinite(p.lng));
        setSelectedRoutePoints(pts);
      } else {
        setSelectedRoutePoints([]);
      }
      const mediaList = (mediaData.media || []).filter(
        (m) => m.coordinate_lat != null && m.coordinate_lng != null
      );
      if (selectedTripIdRef.current !== t.id) return;
      setSelectedTripMedia(mediaList);
    } catch {
      if (selectedTripIdRef.current !== t.id) return;
      setSelectedRoutePoints([]);
      setSelectedTripMedia([]);
    }
  }

  const userLat = user?.home_lat ?? null;
  const userLng = user?.home_lng ?? null;
  const hasUserPos = typeof userLat === "number" && typeof userLng === "number" && !Number.isNaN(userLat) && !Number.isNaN(userLng);
  const mapCenter: [number, number] = hasUserPos ? [userLat, userLng] : [55.751244, 37.618423];
  const mapZoom = hasUserPos ? 10 : 4;


  const fitPoints: Array<[number, number]> = selectedTripId
    ? [
        ...selectedRoutePoints.map((p) => [p.lat, p.lng] as [number, number]),
        ...selectedTripMedia
          .map((m) => [Number(m.coordinate_lat), Number(m.coordinate_lng)] as [number, number])
          .filter((p) => Number.isFinite(p[0]) && Number.isFinite(p[1])),
      ]
    : [];

  let userIcon: L.DivIcon | undefined;
  if (hasUserPos) {
    const avatarUrl = user?.avatar_url;
    const fullAvatarUrl = avatarUrl ? authedImgUrl(getApiBase(), avatarUrl) : null;
    const label = (user?.display_name || user?.username || "?").slice(0, 1).toUpperCase();
    const html = fullAvatarUrl
      ? `<div style="width:40px;height:40px;border-radius:50%;overflow:hidden;border:3px solid #6a1b9a;box-shadow:0 2px 6px rgba(0,0,0,0.35);background:#fff;"><img src="${fullAvatarUrl.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`
      : `<div style="width:40px;height:40px;border-radius:50%;border:3px solid #6a1b9a;box-shadow:0 2px 6px rgba(0,0,0,0.35);background:#6a1b9a;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:16px;">${label}</div>`;
    userIcon = L.divIcon({ className: "", html, iconSize: [40, 40], iconAnchor: [20, 20] });
  }

  return (
    <Box data-ui-module="MyTrips: layout" data-ui-note="Экран моих поездок: действия, список, карта">
      <Box data-ui-module="MyTrips: верхние действия" data-ui-note="Навигация назад и создание новой поездки" sx={{ mb: 1, display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
        <AppButton component={RouterLink} to="/" variant="contained" size="small">← На стартовую</AppButton>
        <AppButton variant="contained" size="small" startIcon={<AddIcon />} onClick={() => { setError(null); setNewName(""); setNewDesc(""); setNewOpacity(1); setNewBg("page"); setNewCover(null); setNewRoutePoints(null); setNewRouteName(""); setNewRouteFormat("gpx"); setCreateOpen(true); }}>
          Добавить
        </AppButton>
      </Box>
      <Box sx={{ display: "flex", gap: 2, height: "calc(100vh - 180px)", minHeight: 400 }}>
      <AppCard
        data-ui-module="MyTrips: список поездок" data-ui-note="Список поездок пользователя, выбор/переход"
        sx={{
          width: 320,
          flexShrink: 0,
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
        }}
      >
        <Box sx={{ p: 2, pb: 1 }}>
          <Typography variant="h6" gutterBottom>
            Мои поездки
          </Typography>
        </Box>
        <Divider />
        {error && (
          <Alert severity="error" sx={{ m: 1 }}>
            {error}
          </Alert>
        )}
        {loading ? (
          <Box sx={{ display: "flex", justifyContent: "center", p: 3 }}>
            <CircularProgress size={28} />
          </Box>
        ) : trips.length === 0 ? (
          <Typography color="text.secondary" sx={{ p: 2 }}>
            Поездок пока нет.
          </Typography>
        ) : (
          <List dense sx={{ overflow: "auto", flex: 1 }}>
            {trips.map((t) => (
              <Box key={t.id}>
                <ListItemButton
                  selected={selectedTripId === t.id}
                  onClick={() => void onSelectTrip(t)}
                  divider={actionTripId !== t.id}
                >
                  <ListItemText primary={t.name} secondary={t.description ? (t.description.length > 220 ? t.description.slice(0, 220) + "..." : t.description) : undefined} />
                </ListItemButton>
                {actionTripId === t.id && (
                  <Box sx={{ display: "flex", gap: 1, px: 2, py: 1, borderBottom: "1px solid", borderColor: "divider", bgcolor: "rgba(229,240,250,0.6)" }}>
                    <AppButton size="small" variant="contained" onClick={() => navigate(`/trips/${t.id}`)}>Открыть</AppButton>
                    <AppButton size="small" variant="outlined" color="error" onClick={() => void deleteTrip(t.id)}>Удалить</AppButton>
                  </Box>
                )}
              </Box>
            ))}
          </List>
        )}
      </AppCard>
      <Box sx={{ flex: 1, minWidth: 0, borderRadius: 1, overflow: "hidden", border: "1px solid", borderColor: "divider", position: "relative" }}>
        {!selectedTripId && (
          <Box sx={{ position: "absolute", top: 10, left: 56, zIndex: 1000, bgcolor: "transparent", px: 0.5, py: 0.25, borderRadius: 1 }}>
            <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, cursor: "pointer", color: "#000", fontWeight: 500, textShadow: "0 0 2px #fff, 0 0 2px #fff" }}>
              <input type="checkbox" checked={showTripsLayer} onChange={(e) => setShowTripsLayer(e.target.checked)} />
              Показывать прогулки
            </label>
          </Box>
        )}
        <MapContainer center={mapCenter} zoom={mapZoom} style={{ height: "100%", width: "100%" }}>
          <BaseMapLayers />
          <FitBounds points={fitPoints} fitKey={selectedTripId ? `${selectedTripId}:${fitPoints.length}:${selectedRoutePoints.length}` : "none"} defaultCenter={mapCenter} defaultZoom={mapZoom} />
          {(showTripsLayer || !!selectedTripId) && (selectedTripId ? mapTrips.filter((t) => t.id === selectedTripId) : mapTrips).map((t) => {
            if (!t.route_points || t.route_points.length === 0) return null;
            const basePts = t.route_points.map((p) => ({ lat: Number(p.lat), lng: Number(p.lng) }));
            const drawBase = selectedTripId ? basePts : offsetRoutePoints(basePts, t.id);
            const pts = drawBase.map((p) => [p.lat, p.lng] as [number, number]);
            const color = selectedTripId ? "#1565c0" : getRouteColor(routeColors, t.id);
            return (
              <Fragment key={`all-${t.id}`}>
                {pts.length > 1 && (
                  <Polyline
                    positions={pts}
                    pathOptions={{ color, weight: 5, opacity: selectedTripId ? 1 : 0.9 }}
                    eventHandlers={{ click: () => void onSelectTrip({ id: t.id, name: t.name } as TripSummary) }}
                  />
                )}
                <CircleMarker
                  center={pts[0]}
                  radius={selectedTripId ? 5 : 4}
                  pathOptions={{ color, fillColor: color, fillOpacity: selectedTripId ? 0.95 : 0.85 }}
                  eventHandlers={{ click: () => void onSelectTrip({ id: t.id, name: t.name } as TripSummary) }}
                >
                  <Popup>{t.name}{t.owner_name ? ` — ${t.owner_name}` : ""}</Popup>
                </CircleMarker>
              </Fragment>
            );
          })}
          {selectedTripId && !mapTrips.some((t) => t.id === selectedTripId) && selectedRoutePoints.length > 0 && (
            <>
              {selectedRoutePoints.length > 1 && (
                <Polyline positions={selectedRoutePoints.map((p) => [p.lat, p.lng])} pathOptions={{ color: "#1565c0", weight: 5, opacity: 1 }} />
              )}
              <CircleMarker center={[selectedRoutePoints[0].lat, selectedRoutePoints[0].lng]} radius={5} pathOptions={{ color: "#1565c0", fillColor: "#1565c0", fillOpacity: 0.95 }} />
            </>
          )}
          {selectedTripMedia.map((m) => {
            const base = getApiBase();
            const thumbSrc = safeMediaUrl(base, m.thumb_url || m.file_url, { allowAbsoluteHttp: true, token: getAuthToken() });
            const icon =
              thumbSrc && m.media_type === "photo"
                ? L.divIcon({
                    className: "",
                    html: `<div style="width:36px;height:36px;border-radius:50%;overflow:hidden;border:2px solid #6a1b9a;box-shadow:0 1px 4px rgba(0,0,0,0.4);background:#fff;"><img src="${thumbSrc.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`,
                    iconSize: [36, 36],
                    iconAnchor: [18, 18],
                  })
                : undefined;
            return (
              <Marker
                key={m.id}
                position={[Number(m.coordinate_lat), Number(m.coordinate_lng)]}
                {...(icon ? { icon } : {})}
              >
                <Popup>
                  <div>
                    <strong>{m.file_name}</strong>
                    {thumbSrc && m.media_type === "photo" && (
                      <img src={thumbSrc} alt={m.file_name} style={{ maxWidth: 180, display: "block", marginTop: 4 }} />
                    )}
                  </div>
                </Popup>
              </Marker>
            );
          })}
          {hasUserPos && userIcon && (
            <Marker position={[userLat!, userLng!]} icon={userIcon}>
              <Popup>
                <div>
                  <strong>{user?.display_name || user?.username || "Вы"}</strong>
                  <br />
                  Моя метка (из профиля)
                </div>
              </Popup>
            </Marker>
          )}
        </MapContainer>
        <CompassOverlay position="bottom-left" />
      </Box>
    </Box>
    {selectedTripId && <TripChatPanel tripId={selectedTripId} canPost={true} />}
    {createOpen && (
      <WallCreateTripForm
        newName={newName} setNewName={setNewName}
        newDesc={newDesc} setNewDesc={setNewDesc}
        newOpacity={newOpacity} setNewOpacity={setNewOpacity}
        newBg={newBg} setNewBg={setNewBg}
        newCover={newCover} setNewCover={setNewCover}
        newRouteName={newRouteName} newRoutePoints={newRoutePoints}
        creating={creating} busyId={busyId}
        backgrounds={WALL_BACKGROUNDS}
        mediaThumbUrl={mediaThumbUrl}
        onClose={() => setCreateOpen(false)}
        onCreate={() => { void createTrip(); }}
        onUploadCover={(file) => { void uploadCoverForNew(file); }}
        onParseRouteFile={(file) => { void parseRouteFile(file); }}
        onClearRoute={() => { setNewRoutePoints(null); setNewRouteName(""); setNewRouteFormat("gpx"); }}
        onInsertEmoji={(token) => insertEmojiNew(token)}
        newDescInputRef={newDescInputRef}
      />
    )}
    </Box>
  );
}
