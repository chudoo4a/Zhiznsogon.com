import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Button,
  Typography,
  Alert,
  List,
  ListItemButton,
  ListItemText,
  CircularProgress,
  TextField,
  Paper,
  Divider,
} from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import { MapContainer, TileLayer, Marker, Popup, Polyline, useMap, CircleMarker, LayersControl } from "react-leaflet";
import L from "leaflet";
import { apiFetch, getApiBase, getAuthToken } from "../api/client";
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

function safeMediaUrl(base: string, url: string | null | undefined): string | null {
  if (!url) return null;
  if (url.startsWith("http")) return url;
  const token = getAuthToken();
  const sep = url.includes("?") ? "&" : "?";
  return base + url + (token ? `${sep}token=${encodeURIComponent(token)}` : "");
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
  const [selectedRoutePoints, setSelectedRoutePoints] = useState<Array<{lat:number;lng:number}>>([]);
  const [selectedTripMedia, setSelectedTripMedia] = useState<MediaItem[]>([]);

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
    setSelectedTripId(t.id);
    setSelectedRoutePoints([]);
    setSelectedTripMedia([]);
    try {
      const [tripData, mediaData] = await Promise.all([
        apiFetch<{ trip: { route_json: string } }>(`/trips/${t.id}`),
        apiFetch<{ media: MediaItem[] }>(`/trips/${t.id}/media`),
      ]);
      const parsed = JSON.parse(tripData.trip.route_json || "[]");
      if (Array.isArray(parsed)) {
        const pts = parsed
          .map((p: { lat?: number; lng?: number }) => ({ lat: Number(p.lat), lng: Number(p.lng) }))
          .filter((p: { lat: number; lng: number }) => Number.isFinite(p.lat) && Number.isFinite(p.lng));
        setSelectedRoutePoints(pts);
      }
      const mediaList = (mediaData.media || []).filter(
        (m) => m.coordinate_lat != null && m.coordinate_lng != null
      );
      setSelectedTripMedia(mediaList);
    } catch {
      setSelectedRoutePoints([]);
      setSelectedTripMedia([]);
    }
  }

  const userLat = user?.home_lat ?? null;
  const userLng = user?.home_lng ?? null;
  const hasUserPos = typeof userLat === "number" && typeof userLng === "number" && !Number.isNaN(userLat) && !Number.isNaN(userLng);
  const mapCenter: [number, number] = hasUserPos ? [userLat, userLng] : [55.751244, 37.618423];
  const mapZoom = hasUserPos ? 10 : 4;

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

  const fitPoints: Array<[number, number]> = [
    ...selectedRoutePoints.map((p) => [p.lat, p.lng] as [number, number]),
    ...selectedTripMedia
      .map((m) => [Number(m.coordinate_lat), Number(m.coordinate_lng)] as [number, number])
      .filter((p) => Number.isFinite(p[0]) && Number.isFinite(p[1])),
  ];

  let userIcon: L.DivIcon | undefined;
  if (hasUserPos) {
    const avatarUrl = user?.avatar_url;
    const token = getAuthToken();
    const fullAvatarUrl = avatarUrl ? getApiBase() + avatarUrl + (token ? `&token=${encodeURIComponent(token)}` : "") : null;
    const label = (user?.display_name || user?.username || "?").slice(0, 1).toUpperCase();
    const html = fullAvatarUrl
      ? `<div style="width:40px;height:40px;border-radius:50%;overflow:hidden;border:3px solid #6a1b9a;box-shadow:0 2px 6px rgba(0,0,0,0.35);background:#fff;"><img src="${fullAvatarUrl.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`
      : `<div style="width:40px;height:40px;border-radius:50%;border:3px solid #6a1b9a;box-shadow:0 2px 6px rgba(0,0,0,0.35);background:#6a1b9a;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:16px;">${label}</div>`;
    userIcon = L.divIcon({ className: "", html, iconSize: [40, 40], iconAnchor: [20, 20] });
  }

  return (
    <Box sx={{ display: "flex", gap: 2, height: "calc(100vh - 140px)", minHeight: 400 }}>
      <Paper
        elevation={1}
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
            <Button type="submit" variant="contained" size="small" disabled={creating} startIcon={<AddIcon />}>
              Добавить
            </Button>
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
      </Paper>
      <Box sx={{ flex: 1, minWidth: 0, borderRadius: 1, overflow: "hidden", border: "1px solid", borderColor: "divider" }}>
        <MapContainer center={mapCenter} zoom={mapZoom} style={{ height: "100%", width: "100%" }}>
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
          <FitBounds points={fitPoints} fitKey={selectedTripId ?? "none"} />
          {selectedRoutePoints.length > 1 && (
            <Polyline positions={selectedRoutePoints.map((p) => [p.lat, p.lng])} pathOptions={{ color: "blue" }} />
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
      </Box>
    </Box>
  );
}
