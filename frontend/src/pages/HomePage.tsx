import { FormEvent, Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import {
  Box,
  Typography,
  Alert,
  List,
  ListItemButton,
  ListItemText,
  CircularProgress,
  TextField,
  Divider,
} from "@mui/material";
import { AppButton, AppCard } from "../components/ui";
import AddIcon from "@mui/icons-material/Add";
import { MapContainer, Marker, Popup, Polyline, useMap, CircleMarker } from "react-leaflet";
import { BaseMapLayers } from "../components/map/BaseMapLayers";
import { CompassOverlay } from "../components/map/CompassOverlay";
import L from "leaflet";
import { apiFetch, getApiBase, getAuthToken } from "../api/client";
import { assignRouteColors, getRouteColor } from "../utils/routeColors";
import { useAuth } from "../contexts/AuthContext";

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

function safeMediaUrl(base: string, url: string | null | undefined): string | null {
  if (!url) return null;
  if (url.startsWith("http")) return url;
  return base + url;
}


function FitBounds({ points, fitKey }: { points: Array<[number, number]>; fitKey: string }) {
  const map = useMap();
  const lastKeyRef = useRef<string>("");
  useEffect(() => {
    if (points.length === 0) return;
    if (fitKey === lastKeyRef.current) return;
    lastKeyRef.current = fitKey;
    if (points.length === 1) {
      map.setView(points[0], 14);
      return;
    }
    const bounds = L.latLngBounds(points.map((p) => L.latLng(p[0], p[1])));
    map.fitBounds(bounds, { padding: [40, 40] });
  }, [fitKey, points, map]);
  return null;
}
export default function HomePage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [trips, setTrips] = useState<TripSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [creating, setCreating] = useState(false);
  const [selectedTripId, setSelectedTripId] = useState<string | null>(null);
  const selectedTripIdRef = useRef<string | null>(null);
  const [selectedRoutePoints, setSelectedRoutePoints] = useState<Array<{lat:number;lng:number}>>([]);
  const [selectedTripMedia, setSelectedTripMedia] = useState<MediaItem[]>([]);
  const [mapTrips, setMapTrips] = useState<MapTrip[]>([]);
  const routeColors = useMemo(() => assignRouteColors(mapTrips), [mapTrips]);
  const [showTripsLayer, setShowTripsLayer] = useState(true);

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
    void (async () => {
      try {
        const data = await apiFetch<{ trips: MapTrip[] }>("/map/trips");
        setMapTrips(data.trips || []);
      } catch {
        setMapTrips([]);
      }
    })();
  }, []);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setError(null);
    try {
      await apiFetch("/trips", {
        method: "POST",
        body: JSON.stringify({ name: name.trim(), description: "", route_points: [], route_format: "gpx" }),
      });
      setName("");
      await loadTrips();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка создания поездки");
    } finally {
      setCreating(false);
    }
  }

  async function onSelectTrip(t: TripSummary) {
    if (selectedTripId === t.id) {
      navigate(`/trips/${t.id}`);
      return;
    }
    selectedTripIdRef.current = t.id;
    setSelectedTripId(t.id);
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


  const fitPoints: Array<[number, number]> = [
    ...selectedRoutePoints.map((p) => [p.lat, p.lng] as [number, number]),
    ...selectedTripMedia
      .map((m) => [Number(m.coordinate_lat), Number(m.coordinate_lng)] as [number, number])
      .filter((p) => Number.isFinite(p[0]) && Number.isFinite(p[1])),
  ];

  let userIcon: L.DivIcon | undefined;
  if (hasUserPos) {
    const avatarUrl = user?.avatar_url;
    const fullAvatarUrl = avatarUrl ? getApiBase() + avatarUrl : null;
    const label = (user?.display_name || user?.username || "?").slice(0, 1).toUpperCase();
    const html = fullAvatarUrl
      ? `<div style="width:40px;height:40px;border-radius:50%;overflow:hidden;border:3px solid #6a1b9a;box-shadow:0 2px 6px rgba(0,0,0,0.35);background:#fff;"><img src="${fullAvatarUrl.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`
      : `<div style="width:40px;height:40px;border-radius:50%;border:3px solid #6a1b9a;box-shadow:0 2px 6px rgba(0,0,0,0.35);background:#6a1b9a;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:16px;">${label}</div>`;
    userIcon = L.divIcon({ className: "", html, iconSize: [40, 40], iconAnchor: [20, 20] });
  }

  return (
    <Box>
      <Box sx={{ mb: 1 }}>
        <AppButton component={RouterLink} to="/" variant="contained" size="small">← На стартовую</AppButton>
      </Box>
      <Box sx={{ display: "flex", gap: 2, height: "calc(100vh - 180px)", minHeight: 400 }}>
      <AppCard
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
          <Box component="form" onSubmit={onCreate} sx={{ display: "flex", gap: 1, flexWrap: "wrap", alignItems: "center" }}>
            <TextField
              label="Новая поездка"
              value={name}
              onChange={(e) => setName(e.target.value)}
              size="small"
              sx={{ flex: 1, minWidth: 120 }}
            />
            <AppButton type="submit" variant="contained" size="small" disabled={creating} startIcon={<AddIcon />}>
              Добавить
            </AppButton>
          </Box>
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
              <ListItemButton
                key={t.id}
                selected={selectedTripId === t.id}
                onClick={() => onSelectTrip(t)}
                divider
              >
                <ListItemText primary={t.name} secondary={t.description || undefined} />
              </ListItemButton>
            ))}
          </List>
        )}
      </AppCard>
      <Box sx={{ flex: 1, minWidth: 0, borderRadius: 1, overflow: "hidden", border: "1px solid", borderColor: "divider", position: "relative" }}>
        <Box sx={{ position: "absolute", top: 10, left: 56, zIndex: 1000, bgcolor: "transparent", px: 0.5, py: 0.25, borderRadius: 1 }}>
          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, cursor: "pointer", color: "#000", fontWeight: 500, textShadow: "0 0 2px #fff, 0 0 2px #fff" }}>
            <input type="checkbox" checked={showTripsLayer} onChange={(e) => setShowTripsLayer(e.target.checked)} />
            Показывать прогулки
          </label>
        </Box>
        <MapContainer center={mapCenter} zoom={mapZoom} style={{ height: "100%", width: "100%" }}>
          <BaseMapLayers />
          <FitBounds points={fitPoints} fitKey={selectedTripId ?? "none"} />
          {showTripsLayer && (selectedTripId ? mapTrips.filter((t) => t.id === selectedTripId) : mapTrips).map((t) => {
            if (!t.route_points || t.route_points.length === 0) return null;
            const pts = t.route_points.map((p) => [p.lat, p.lng] as [number, number]);
            const color = getRouteColor(routeColors, t.id);
            return (
              <Fragment key={`all-${t.id}`}>
                {pts.length > 1 && (
                  <Polyline
                    positions={pts}
                    pathOptions={{ color, weight: 5, opacity: 0.95 }}
                    eventHandlers={{ click: () => navigate(`/trips/${t.id}`) }}
                  />
                )}
                <CircleMarker
                  center={pts[0]}
                  radius={4}
                  pathOptions={{ color, fillColor: color, fillOpacity: 0.85 }}
                  eventHandlers={{ click: () => navigate(`/trips/${t.id}`) }}
                >
                  <Popup>{t.name} — {t.owner_name}</Popup>
                </CircleMarker>
              </Fragment>
            );
          })}
          {selectedRoutePoints.length > 1 && (
            <Polyline positions={selectedRoutePoints.map((p) => [p.lat, p.lng])} pathOptions={{ color: "#1565c0", weight: 5, opacity: 1 }} />
          )}
          {selectedTripMedia.map((m) => {
            const base = getApiBase();
            const thumbSrc = safeMediaUrl(base, m.thumb_url || m.file_url);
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
    </Box>
  );
}
