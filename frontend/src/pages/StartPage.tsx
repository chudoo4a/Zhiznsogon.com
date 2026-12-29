import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { Box, Typography, CircularProgress, TextField, List, ListItemButton, ListItemText, Divider } from "@mui/material";
import { AppButton, AppCard, MAP_OVERLAY_BUTTON_SX } from "../components/ui";
import AccountCircleIcon from "@mui/icons-material/AccountCircle";
import { MapContainer, Marker, Popup, Polyline, CircleMarker, useMap } from "react-leaflet";
import L from "leaflet";
import { apiFetch, getApiBase } from "../api/client";
import { formatServerDateTime } from "../utils/date";
import { assignRouteColors, getRouteColor, offsetRoutePoints } from "../utils/routeColors";
import { BaseMapLayers } from "../components/map/BaseMapLayers";
import { CompassOverlay } from "../components/map/CompassOverlay";
import { useAuth } from "../contexts/AuthContext";
import { authedImgUrl } from "../utils/mediaUrl";

import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";
delete (L.Icon.Default.prototype as unknown as { _getIconUrl?: unknown })._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});

function FitToTrip({ points }: { points: Array<[number, number]> }) {
  const map = useMap();
  const key = points.map((p) => `${p[0].toFixed(4)},${p[1].toFixed(4)}`).join("|");
  useEffect(() => {
    if (points.length === 0) return;
    if (points.length === 1) {
      map.setView(points[0], Math.max(map.getZoom(), 10));
      return;
    }
    const bounds = L.latLngBounds(points.map((p) => L.latLng(p[0], p[1])));
    map.fitBounds(bounds, { padding: [30, 30], maxZoom: 12 });
  }, [key, map]);
  return null;
}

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

type MapTrip = {
  id: string;
  name: string;
  user_id: string;
  owner_name: string;
  is_owner: boolean;
  route_points: Array<{lat:number; lng:number}>;
};

export default function StartPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [locations, setLocations] = useState<UserLocation[]>([]);
  const [loading, setLoading] = useState(true);
  const [events, setEvents] = useState<TripEventItem[]>([]);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [eventQuery, setEventQuery] = useState("");
  const [chatMessages, setChatMessages] = useState<Array<{id:string;user_id:string;text:string;created_at?:string;author_name?:string}>>([]);
  const [chatText, setChatText] = useState("");
  const [chatSending, setChatSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const chatBoxRef = useRef<HTMLDivElement | null>(null);
  const [mapTrips, setMapTrips] = useState<MapTrip[]>([]);
  const [showTripsLayer, setShowTripsLayer] = useState(true);
  const [topTrips, setTopTrips] = useState<Array<{id:string;name:string;owner_name:string;avg_rating:number|null;ratings_count:number}>>([]);
  const [mapExpanded, setMapExpanded] = useState(false);
  const [selectedTopTripId, setSelectedTopTripId] = useState<string | null>(null);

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

  const loadGeneralChat = useCallback(async () => {
    try {
      const data = await apiFetch<{ messages: Array<{id:string;user_id:string;text:string;created_at?:string;author_name?:string}> }>("/chat/general");
      setChatMessages(data.messages || []);
    } catch (e) {
      setChatError(e instanceof Error ? e.message : "Ошибка загрузки чата");
    }
  }, []);

  const loadMapTrips = useCallback(async () => {
    try {
      const data = await apiFetch<{ trips: MapTrip[] }>("/map/trips");
      setMapTrips(data.trips || []);
    } catch {
      setMapTrips([]);
    }
  }, []);

  const loadTopTrips = useCallback(async () => {
    try {
      const data = await apiFetch<{ trips: Array<{id:string;name:string;owner_name:string;avg_rating:number|null;ratings_count:number}> }>("/trips/top?limit=20");
      setTopTrips(data.trips || []);
    } catch {
      setTopTrips([]);
    }
  }, []);

  async function onSendGeneralChat() {
    if (!chatText.trim() || chatSending) return;
    setChatSending(true);
    setChatError(null);
    try {
      const data = await apiFetch<{ messages: Array<{id:string;user_id:string;text:string;created_at?:string;author_name?:string}> }>("/chat/general", {
        method: "POST",
        body: JSON.stringify({ text: chatText.trim() }),
      });
      setChatMessages(data.messages || []);
      setChatText("");
    } catch (e) {
      setChatError(e instanceof Error ? e.message : "Ошибка отправки");
    } finally {
      setChatSending(false);
    }
  }

  useEffect(() => {
    void loadLocations();
  }, [loadLocations]);

  useEffect(() => {
    void loadGeneralChat();
  }, [loadGeneralChat]);

  useEffect(() => {
    void loadMapTrips();
  }, [loadMapTrips]);

  useEffect(() => {
    void loadTopTrips();
  }, [loadTopTrips]);

  useEffect(() => {
    const t = window.setTimeout(() => { void loadEvents(eventQuery); }, 250);
    return () => window.clearTimeout(t);
  }, [eventQuery, loadEvents]);

  useEffect(() => {
    if (!mapExpanded) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setMapExpanded(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mapExpanded]);

  useEffect(() => {
    const el = chatBoxRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [chatMessages.length]);

  const base = getApiBase();
  const userLat = typeof user?.home_lat === "number" ? user.home_lat : null;
  const userLng = typeof user?.home_lng === "number" ? user.home_lng : null;
  const hasUserPos = userLat != null && userLng != null;
  const center: [number, number] = hasUserPos ? [userLat, userLng] : [55.751244, 37.618423];
  const eventsBoxRef = useRef<HTMLDivElement | null>(null);
  const shownEvents = [...events].reverse(); // newest at bottom
  useEffect(() => {
    const el = eventsBoxRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [shownEvents.length, eventQuery]);

  useEffect(() => {
    if (selectedTopTripId && !topTrips.some((t) => t.id === selectedTopTripId)) {
      setSelectedTopTripId(null);
    }
  }, [selectedTopTripId, topTrips]);

  const visibleTrips = selectedTopTripId ? mapTrips.filter((t) => t.id === selectedTopTripId) : mapTrips;
  const selectedTripPoints = selectedTopTripId
    ? (mapTrips.find((t) => t.id === selectedTopTripId)?.route_points || []).map((p) => [p.lat, p.lng] as [number, number])
    : [];
  const routeColors = useMemo(() => assignRouteColors(mapTrips), [mapTrips]);

  const tripsLayer = (showTripsLayer || !!selectedTopTripId) ? visibleTrips.map((t) => {
    if (!t.route_points || t.route_points.length === 0) return null;
    const basePts = t.route_points.map((p) => ({ lat: Number(p.lat), lng: Number(p.lng) }));
    const drawBase = selectedTopTripId ? basePts : offsetRoutePoints(basePts, t.id);
    const pts = drawBase.map((p) => [p.lat, p.lng] as [number, number]);
    const start = pts[0];
    const color = getRouteColor(routeColors, t.id);
    return (
      <Fragment key={t.id}>
        {pts.length > 1 && (
          <Polyline positions={pts} pathOptions={{ color, weight: 5, opacity: 0.9 }} eventHandlers={{ click: () => navigate(`/trips/${t.id}`, { state: { from: '/' } }) }} />
        )}
        <CircleMarker center={start} radius={6} pathOptions={{ color, fillColor: color, fillOpacity: 0.9 }} eventHandlers={{ click: () => navigate(`/trips/${t.id}`, { state: { from: '/' } }) }}>
          <Popup><div><strong>{t.name}</strong><div style={{ fontSize: 12, color: "#666" }}>{t.owner_name}</div><div style={{ fontSize: 12, marginTop: 4, color: "#1976d2" }}>Нажмите, чтобы открыть</div></div></Popup>
        </CircleMarker>
      </Fragment>
    );
  }) : null;

  const userMarkers = locations.map((u) => {
    const avatarSrc = u.avatar_url ? authedImgUrl(base, u.avatar_url) : null;
    const label = (u.display_name || u.username || "?").slice(0, 1).toUpperCase();
    const html = avatarSrc
      ? `<div style="width:36px;height:36px;border-radius:50%;overflow:hidden;border:2px solid ${u.is_me ? "#2e7d32" : "#6a1b9a"};box-shadow:0 2px 4px rgba(0,0,0,0.3);background:#fff;"><img src="${avatarSrc.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`
      : `<div style="width:36px;height:36px;border-radius:50%;border:2px solid ${u.is_me ? "#2e7d32" : "#6a1b9a"};background:${u.is_me ? "#2e7d32" : "#6a1b9a"};color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;">${label}</div>`;
    const icon = L.divIcon({ className: "", html, iconSize: [36, 36], iconAnchor: [18, 18] });
    return (
      <Marker key={u.id} position={[u.home_lat, u.home_lng]} icon={icon} eventHandlers={{ click: () => { if (u.is_me) navigate("/my"); } }}>
        <Popup><div><strong>{u.display_name || u.username}</strong>{u.is_me && <div style={{ fontSize: 12, color: "#2e7d32" }}>Это вы (клик → профиль)</div>}{!u.is_me && <div style={{ fontSize: 12, color: "#666" }}>Пользователь</div>}</div></Popup>
      </Marker>
    );
  });

  const renderMapLayers = () => (
    <>
      {selectedTopTripId && <FitToTrip points={selectedTripPoints} />}
      <BaseMapLayers />
      {tripsLayer}
      {userMarkers}
    </>
  );

  return (
    <Box sx={{ width: "100vw", ml: "calc(50% - 50vw)", pl: 1, pr: 2, boxSizing: "border-box" }}>
      <Box data-ui-module="Start: layout" data-ui-note="Основная раскладка стартовой: левая колонка + карта" sx={{ display: "flex", gap: 2, alignItems: "stretch", flexDirection: { xs: "column", md: "row" }, height: { xs: "auto", md: "calc(100vh - 140px)" }, minHeight: { xs: "auto", md: 520 }, mt: 1 }}>
        <AppCard data-ui-module="Start: Лучшие поездки" data-ui-note="Список top-поездок, выбор/фокус на карте, переход к поездке" sx={{ p: 2, width: { xs: "100%", md: 320 }, flexShrink: 0, display: "flex", flexDirection: "column", minHeight: { xs: 280, md: 0 }, maxHeight: { xs: "45vh", md: "100%" }, overflow: "hidden" }}>
          <Typography variant="h6" gutterBottom>Лучшие поездки</Typography>
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", border: "1px solid", borderColor: "divider", borderRadius: 1 }}>
            {topTrips.length === 0 ? (
              <Box sx={{ p: 2, color: "text.secondary" }}>Пока нет оценок</Box>
            ) : (
              <List dense disablePadding>
                {topTrips.map((t, idx) => (
                  <Box key={t.id}>
                    <ListItemButton selected={selectedTopTripId === t.id} onClick={async () => {
                      if (selectedTopTripId === t.id) {
                        setSelectedTopTripId(null);
                        return;
                      }
                      setSelectedTopTripId(t.id);
                      // Ensure selected top trip has route geometry (it may be outside /map/trips first page).
                      if (!mapTrips.some((mt) => mt.id === t.id)) {
                        try {
                          const data = await apiFetch<{ trip?: MapTrip }>(`/map/trips/${encodeURIComponent(t.id)}`);
                          if (data?.trip) {
                            setMapTrips((prev) => (prev.some((x) => x.id === t.id) ? prev : [...prev, data.trip as MapTrip]));
                          }
                        } catch {
                          // ignore: selection still works, map just may not show route
                        }
                      }
                    }}>
                      <ListItemText
                        primary={t.name}
                        secondary={`${t.owner_name} • ★ ${Number(t.avg_rating || 0).toFixed(1)} (${t.ratings_count})`}
                      />
                    </ListItemButton>
                    {selectedTopTripId === t.id && (
                      <Box sx={{ display: "flex", gap: 1, px: 2, pb: 1, pt: 0.5 }}>
                        <AppButton size="small" variant="contained" onClick={(e) => { e.stopPropagation(); navigate(`/trips/${t.id}`, { state: { from: "/" } }); }}>Открыть</AppButton>
                        <AppButton size="small" variant="outlined" onClick={(e) => { e.stopPropagation(); setSelectedTopTripId(null); }}>Назад</AppButton>
                      </Box>
                    )}
                    {idx < topTrips.length - 1 && <Divider component="li" />}
                  </Box>
                ))}
              </List>
            )}
          </Box>
        </AppCard>

        <AppCard data-ui-module="Start: Карта" data-ui-note="Общая карта публичных поездок/пользователей, слои, выбор поездки" sx={{ p: 2, flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>
          <Box data-ui-module="Start: действия карты" data-ui-note="Кнопки перехода в профиль/стену и управление слоем поездок" sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 2, mb: 1, flexWrap: "wrap" }}>
            <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
              <AppButton component={RouterLink as any} to="/my" variant="contained" startIcon={<AccountCircleIcon />}>
                Мой профиль (поездки и карта)
              </AppButton>
              <AppButton component={RouterLink as any} to="/wall" variant="contained">
                Стена
              </AppButton>
            </Box>
            <Typography variant="h6" sx={{ flex: 1, textAlign: "center" }}>Карта профилей</Typography>
            <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 14, cursor: "pointer" }}>
              <input type="checkbox" checked={showTripsLayer} onChange={(e) => setShowTripsLayer(e.target.checked)} />
              Показывать прогулки
            </label>
          </Box>
          {loading ? (
            <Box sx={{ display: "flex", justifyContent: "center", p: 4 }}><CircularProgress /></Box>
          ) : (
            <Box sx={{ position: "relative", flex: 1, minHeight: { xs: 420, md: 0 }, borderRadius: 1, overflow: "hidden" }}>
              <AppButton
                size="small"
                variant="outlined"
                onClick={() => setMapExpanded(true)}
                sx={{ position: "absolute", top: 8, right: 8, zIndex: 1000, ...MAP_OVERLAY_BUTTON_SX }}
              >
                Развернуть
              </AppButton>
              {!mapExpanded ? (
                <>
                  <MapContainer className="trip-map" center={center} zoom={7} style={{ height: "100%", width: "100%" }}>
                    {renderMapLayers()}
                  </MapContainer>
                  <CompassOverlay position="bottom-left" />
                </>
              ) : (
                <Box sx={{ height: "100%", display: "flex", alignItems: "center", justifyContent: "center", color: "text.secondary", border: "1px dashed #9bbad1", borderRadius: 1 }}>
                  Карта открыта в полноэкранном режиме
                </Box>
              )}
            </Box>
          )}
        </AppCard>
        <AppCard data-ui-module="Start: Обновления поездок" data-ui-note="Лента событий поездок (ссылки на поездки)" sx={{ p: 2, width: { xs: "100%", md: 320 }, flexShrink: 0, display: "flex", flexDirection: "column", minHeight: { xs: 280, md: 0 }, maxHeight: { xs: "45vh", md: "100%" }, overflow: "hidden" }}>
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
                        secondary={`${formatServerDateTime(ev.created_at)}${ev.is_mine ? " • ваша поездка" : ""}`}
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
        </AppCard>

      </Box>

      <AppCard sx={{ p: 2, mt: 2 }}>
        <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 1, mb: 1 }}>
          <Typography variant="h6">Общий чат</Typography>
          <AppButton size="small" variant="text" onClick={() => void loadGeneralChat()} disabled={chatSending}>Обновить</AppButton>
        </Box>
        {chatError && <Typography color="error" variant="body2" sx={{ mb: 1 }}>{chatError}</Typography>}
        <Box ref={chatBoxRef} sx={{ height: 220, overflowY: "auto", border: "1px solid", borderColor: "divider", borderRadius: 1, mb: 1, p: 1, bgcolor: "#E5F0FA" }}>
          {chatMessages.length === 0 ? (
            <Box sx={{ color: "text.secondary", fontSize: 14 }}>Пока тихо. Напишите первым 🙂</Box>
          ) : (
            chatMessages.map((m) => (
              <Box key={m.id} sx={{ mb: 1, pb: 0.5, borderBottom: "1px solid", borderColor: "divider" }}>
                <Box sx={{ fontWeight: 600, fontSize: 12, color: "#6a1b9a" }}>{m.author_name || "Пользователь"}</Box>
                <Box sx={{ fontSize: 13, whiteSpace: "pre-wrap", wordBreak: "break-word" }}>{m.text}</Box>
              </Box>
            ))
          )}
        </Box>
        <Box sx={{ display: "flex", gap: 1 }}>
          <TextField
            size="small"
            fullWidth
            placeholder="Сообщение для всех..."
            value={chatText}
            onChange={(e) => setChatText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") void onSendGeneralChat(); }}
          />
          <AppButton variant="contained" onClick={() => void onSendGeneralChat()} disabled={!chatText.trim() || chatSending}>
            Отправить
          </AppButton>
        </Box>
      </AppCard>

      {mapExpanded && (
        <div role="dialog" aria-modal="true" aria-label="Карта во весь экран" style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.75)", zIndex: 2000, display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "8px 12px", color: "#fff" }}>
            <div style={{ fontWeight: 600 }}>Карта профилей и прогулок</div>
            <AppButton size="small" variant="contained" onClick={() => setMapExpanded(false)}>
              Свернуть
            </AppButton>
          </div>
          <div style={{ flex: 1, minHeight: 0, margin: "0 12px 12px 12px", borderRadius: 8, overflow: "hidden", background: "#E5F0FA", position: "relative" }}>
            <MapContainer className="trip-map" center={center} zoom={7} style={{ height: "100%", width: "100%" }}>
              {renderMapLayers()}
            </MapContainer>
            <CompassOverlay position="bottom-left" />
          </div>
        </div>
      )}
    </Box>
  );
}
