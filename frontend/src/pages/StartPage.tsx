import { useCallback, useEffect, useRef, useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { Box, Button, Typography, Paper, CircularProgress, TextField, List, ListItemButton, ListItemText, Divider } from "@mui/material";
import AccountCircleIcon from "@mui/icons-material/AccountCircle";
import { MapContainer, TileLayer, Marker, Popup } from "react-leaflet";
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

type UserLocation = {
  id: string;
  display_name: string;
  username: string;
  avatar_url: string | null;
  home_lat: number;
  home_lng: number;
  is_me: boolean;
};

type TripEventItem = {
  id: string;
  trip_id: string;
  user_id: string;
  user_name: string;
  event_type: string;
  trip_name: string;
  message?: string | null;
  created_at?: string | null;
  is_mine: boolean;
};

export default function StartPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [locations, setLocations] = useState<UserLocation[]>([]);
  const [loading, setLoading] = useState(true);
  const [events, setEvents] = useState<TripEventItem[]>([]);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [eventQuery, setEventQuery] = useState("");

  const loadLocations = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<{ users: UserLocation[] }>("/users/locations");
      setLocations(data.users || []);
    } catch {
      setLocations([]);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadEvents = useCallback(async (q: string) => {
    setEventsLoading(true);
    try {
      const params = new URLSearchParams();
      if (q.trim()) params.set("q", q.trim());
      params.set("limit", "50");
      const data = await apiFetch<{ events: TripEventItem[] }>(`/events/trips?${params.toString()}`);
      setEvents(data.events || []);
    } catch {
      setEvents([]);
    } finally {
      setEventsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadLocations();
  }, [loadLocations]);

  useEffect(() => {
    const t = window.setTimeout(() => { void loadEvents(eventQuery); }, 250);
    return () => window.clearTimeout(t);
  }, [eventQuery, loadEvents]);

  const base = getApiBase();
  const center: [number, number] = user?.home_lat && user?.home_lng ? [user.home_lat, user.home_lng] : [55.751244, 37.618423];
  const eventsBoxRef = useRef<HTMLDivElement | null>(null);
  const shownEvents = [...events].reverse(); // newest at bottom
  useEffect(() => {
    const el = eventsBoxRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [shownEvents.length, eventQuery]);

  return (
    <Box>
      <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 2, flexWrap: "wrap", gap: 2 }}>
        <Typography variant="h4">Стартовая</Typography>
        <Button component={RouterLink as any} to="/my" variant="contained" startIcon={<AccountCircleIcon />}>
          Мой профиль (поездки и карта)
        </Button>
      </Box>

      <Box sx={{ display: "flex", gap: 2, alignItems: "stretch", flexDirection: { xs: "column", md: "row" }, height: { xs: "auto", md: "calc(100vh - 200px)" }, minHeight: { xs: "auto", md: 520 } }}>
        <Paper sx={{ p: 2, width: { xs: "100%", md: 360 }, flexShrink: 0, display: "flex", flexDirection: "column", minHeight: { xs: 280, md: 0 }, maxHeight: { xs: "45vh", md: "100%" }, overflow: "hidden" }}>
          <Typography variant="h6" gutterBottom>Обновления поездок</Typography>
          <Box ref={eventsBoxRef} sx={{ flex: 1, minHeight: 0, overflowY: "auto", border: "1px solid", borderColor: "divider", borderRadius: 1, mb: 1 }}>
            {eventsLoading ? (
              <Box sx={{ display: "flex", justifyContent: "center", p: 2 }}><CircularProgress size={24} /></Box>
            ) : shownEvents.length === 0 ? (
              <Box sx={{ p: 2, color: "text.secondary" }}>Пока тихо... но это ненадолго 🌍</Box>
            ) : (
              <List dense disablePadding>
                {shownEvents.map((ev, idx) => (
                  <Box key={ev.id}>
                    <ListItemButton onClick={() => navigate(`/trips/${ev.trip_id}`, { state: { from: "/" } })}>
                      <ListItemText
                        primary={`${ev.user_name} ${ev.message || (ev.event_type === "created" ? `добавил(а) новую поездку «${ev.trip_name}»!` : `обновил(а) поездку «${ev.trip_name}»!`)}`}
                        secondary={`${ev.created_at ? new Date(ev.created_at).toLocaleString() : ""}${ev.is_mine ? " • ваша поездка" : ""}`}
                      />
                    </ListItemButton>
                    {idx < shownEvents.length - 1 && <Divider component="li" />}
                  </Box>
                ))}
              </List>
            )}
          </Box>
          <TextField
            size="small"
            fullWidth
            placeholder="Поиск по обновлениям..."
            value={eventQuery}
            onChange={(e) => setEventQuery(e.target.value)}
          />
        </Paper>

        <Paper sx={{ p: 2, flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>
          <Typography variant="h6" gutterBottom>Карта профилей</Typography>
          {loading ? (
            <Box sx={{ display: "flex", justifyContent: "center", p: 4 }}><CircularProgress /></Box>
          ) : (
            <Box sx={{ flex: 1, minHeight: { xs: 420, md: 0 }, borderRadius: 1, overflow: "hidden" }}>
              <MapContainer center={center} zoom={4} style={{ height: "100%", width: "100%" }}>
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                {locations.map((u) => {
                  const token = getAuthToken();
                  const avatarSrc = u.avatar_url ? base + u.avatar_url + (token ? `&token=${encodeURIComponent(token)}` : "") : null;
                  const label = (u.display_name || u.username || "?").slice(0, 1).toUpperCase();
                  const html = avatarSrc
                    ? `<div style="width:36px;height:36px;border-radius:50%;overflow:hidden;border:2px solid ${u.is_me ? "#2e7d32" : "#6a1b9a"};box-shadow:0 2px 4px rgba(0,0,0,0.3);background:#fff;"><img src="${avatarSrc.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`
                    : `<div style="width:36px;height:36px;border-radius:50%;border:2px solid ${u.is_me ? "#2e7d32" : "#6a1b9a"};background:${u.is_me ? "#2e7d32" : "#6a1b9a"};color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;">${label}</div>`;
                  const icon = L.divIcon({ className: "", html, iconSize: [36, 36], iconAnchor: [18, 18] });
                  return (
                    <Marker key={u.id} position={[u.home_lat, u.home_lng]} icon={icon} eventHandlers={{
                      click: () => { if (u.is_me) navigate("/my"); }
                    }}>
                      <Popup>
                        <div>
                          <strong>{u.display_name || u.username}</strong>
                          {u.is_me && <div style={{ fontSize: 12, color: "#2e7d32" }}>Это вы (клик → профиль)</div>}
                          {!u.is_me && <div style={{ fontSize: 12, color: "#666" }}>Пользователь</div>}
                        </div>
                      </Popup>
                    </Marker>
                  );
                })}
              </MapContainer>
            </Box>
          )}
        </Paper>
      </Box>
    </Box>
  );
}
