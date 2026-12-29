import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link as RouterLink, useNavigate, useLocation } from "react-router-dom";
import { Alert, Box, Checkbox, CircularProgress, FormControlLabel, IconButton, Paper, Typography } from "@mui/material";
import { AppButton } from "../components/ui";
import LockIcon from "@mui/icons-material/Lock";
import LockOpenIcon from "@mui/icons-material/LockOpen";
import AddIcon from "@mui/icons-material/Add";
import DashboardIcon from "@mui/icons-material/Dashboard";
import ViewListIcon from "@mui/icons-material/ViewList";
import GridViewIcon from "@mui/icons-material/GridView";
import { apiFetch, getApiBase } from "../api/client";
import { appLog } from "../utils/logger";
import { authedImgUrl } from "../utils/mediaUrl";
import type { CSSProperties } from "react";
import { resolveEmojiToken } from "../components/wall/emojiPacks";
import { computeWallLayout, useWallLayout } from "../components/wall/useWallLayout";
import { useWallEditor } from "../components/wall/useWallEditor";
import journalBgUrl from "../assets/ui/journal-bg.jpg";
import compassUrl from "../assets/ui/compass.png";
import { WallTripCardView } from "../components/wall/WallTripCardView";
import { WallTripCardEditor } from "../components/wall/WallTripCardEditor";
import { WallCreateTripForm } from "../components/wall/WallCreateTripForm";

type Trip = {
  id: string; name: string; description?: string | null; cover_media_id?: string | null;
  wall_size?: "s" | "m" | "l" | null; wall_opacity?: number | null; wall_order?: number | null;
  wall_w?: number | null; wall_h?: number | null; wall_x?: number | null; wall_y?: number | null; wall_bg?: string | null;
  updated_at?: string | null;
};
type TripRating = { avg_rating: number | null; ratings_count: number };
type MediaItem = { id: string; thumb_url?: string | null; file_url?: string | null; media_type: string; file_name: string };

const BACKGROUNDS: Array<{ id: string; name: string; style: CSSProperties }> = [
  { id: "page", name: "Как страница", style: { background: "#E5F0FA" } },
  { id: "paper", name: "Бумага", style: { background: "linear-gradient(180deg,#fffdf9 0%,#f7f2ea 100%)" } },
  { id: "sand", name: "Песок", style: { background: "linear-gradient(135deg,#f6efe4 0%,#efe2c8 100%)" } },
  { id: "sea", name: "Море", style: { background: "linear-gradient(180deg,#eef8ff 0%,#d8ecfb 100%)" } },
  { id: "forest", name: "Лес", style: { background: "linear-gradient(180deg,#f2f8f1 0%,#dfeee0 100%)" } },
  { id: "sunset", name: "Закат", style: { background: "linear-gradient(135deg,#fff3e8 0%,#f7d9c9 50%,#f2e6d8 100%)" } },
  { id: "photo-map", name: "Карта (фото)", style: { backgroundImage: "linear-gradient(rgba(255,252,246,0.82),rgba(255,252,246,0.82)), url('https://images.unsplash.com/photo-1524661135-423995f22d0b?auto=format&fit=crop&w=1200&q=60')", backgroundSize: "cover", backgroundPosition: "center" } },
  { id: "photo-sea", name: "Море (фото)", style: { backgroundImage: "linear-gradient(rgba(255,255,255,0.78),rgba(255,255,255,0.78)), url('https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1200&q=60')", backgroundSize: "cover", backgroundPosition: "center" } },
];

function mediaThumbUrl(mediaId: string | null | undefined): string | null {
  if (!mediaId) return null;
  return authedImgUrl(getApiBase(), `/media/${encodeURIComponent(mediaId)}/thumb`);
}

function defaultSize(t: Trip) {
  const w = typeof t.wall_w === "number" ? t.wall_w : (t.wall_size === "s" ? 220 : t.wall_size === "l" ? 400 : 290);
  const h = typeof t.wall_h === "number" ? t.wall_h : (t.wall_size === "s" ? 170 : t.wall_size === "l" ? 320 : 235);
  const ww = w <= 8 ? (w <= 1 ? 220 : w <= 2 ? 290 : w <= 3 ? 400 : 520) : w;
  const hh = h <= 6 ? (h <= 1 ? 170 : h <= 2 ? 235 : h <= 3 ? 320 : 400) : h;
  return { w: Math.max(210, Math.min(900, Math.round(ww))), h: Math.max(160, Math.min(800, Math.round(hh))) };
}

function rectsOverlap(a: {x:number;y:number;w:number;h:number}, b:{x:number;y:number;w:number;h:number}) {
  return !(a.x + a.w + 8 <= b.x || b.x + b.w + 8 <= a.x || a.y + a.h + 8 <= b.y || b.y + b.h + 8 <= a.y);
}

function titleFontSize(name: string, w: number, h: number) {
  const base = Math.max(15, Math.min(30, Math.min(w / 11.5, h / 7.8)));
  const len = (name || "").trim().length;
  const factor = len > 40 ? 0.72 : len > 28 ? 0.82 : len > 18 ? 0.92 : 1;
  return Math.round(base * factor);
}
function bodyFontSize(w: number, h: number) {
  return Math.round(Math.max(10, Math.min(14, Math.min(w / 26, h / 19))));
}
function shortDescription(text: string, max = 120) {
  const clean = (text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= max) return clean;
  let cut = clean.slice(0, max).trimEnd();
  // avoid broken emoji marker at the end
  const open = cut.lastIndexOf("![");
  const close = cut.lastIndexOf("]");
  if (open > close) cut = cut.slice(0, open).trimEnd();
  return cut + "…";
}

function renderDescription(text: string) {
  const parts: Array<string | { url: string }> = [];
  const re = /!\[emoji:([^\]]+)\]/g;
  let last = 0; let m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    if (m.index > last) parts.push(text.slice(last, m.index));
    const url = resolveEmojiToken(m[1]);
    if (url) parts.push({ url });
    else parts.push(m[0]); // unknown token -> keep as text
    last = m.index + m[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts.map((p, i) => typeof p === 'string'
    ? <span key={i}>{p}</span>
    : <img key={i} src={p.url} alt="" loading="lazy" style={{ width: 28, height: 28, verticalAlign: "text-bottom", display: "inline-block", margin: "0 2px" }} />);
}

export default function WallPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const [trips, setTrips] = useState<Trip[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [unlocked, setUnlocked] = useState(false);
  const [ratings, setRatings] = useState<Record<string, TripRating>>({});
  const [viewMode, setViewMode] = useState<"board" | "list" | "grid">(() => {
    const fromState = (location.state as any)?.wallView;
    if (fromState === "board" || fromState === "list" || fromState === "grid") return fromState;
    try {
      const saved = localStorage.getItem("wall_view_mode_v1");
      if (saved === "board" || saved === "list" || saved === "grid") return saved;
    } catch { /* ignore */ }
    return "board";
  });
  useEffect(() => {
    try { localStorage.setItem("wall_view_mode_v1", viewMode); } catch { /* ignore */ }
  }, [viewMode]);
  const [showWallBackground, setShowWallBackground] = useState(() => {
    try {
      const saved = localStorage.getItem("wall_show_bg_v1");
      if (saved === "0") return false;
      if (saved === "1") return true;
    } catch { /* ignore */ }
    return true;
  });
  useEffect(() => {
    try { localStorage.setItem("wall_show_bg_v1", showWallBackground ? "1" : "0"); } catch { /* ignore */ }
  }, [showWallBackground]);
  const [meId, setMeId] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const me = await apiFetch<any>("/auth/me");
        const id = me?.id || me?.user?.id || null;
        if (!cancelled) setMeId(typeof id === "string" ? id : null);
      } catch { /* ignore */ }
    })();
    return () => { cancelled = true; };
  }, []);
  const canvasRef = useRef<HTMLDivElement | null>(null);
  const loadRef = useRef<() => Promise<void>>(async () => {});
  const tripsRef = useRef(trips);
  useEffect(() => { tripsRef.current = trips; }, [trips]);
  const { layout, setLayout, layoutRef, startDrag, bringToFrontZ, maxZ, dragRef, saveStatus, clearSaveStatus } = useWallLayout(
    trips,
    (tripId) => tripsRef.current.find((t) => t.id === tripId)?.updated_at ?? null,
    { scopeKey: meId, onSaved: async () => { await loadRef.current(); } },
  );
  const lastConflictReloadRef = useRef(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<{ trips: Trip[] }>("/trips");
      const list = (data.trips || []).slice().sort((a, b) => {
        const ao = typeof a.wall_order === "number" ? a.wall_order : Number.MAX_SAFE_INTEGER;
        const bo = typeof b.wall_order === "number" ? b.wall_order : Number.MAX_SAFE_INTEGER;
        if (ao !== bo) return ao - bo;
        return String(a.id).localeCompare(String(b.id));
      });
      setTrips(list);
      try {
        const ids = list.map(t => t.id).join(",");
        if (ids) {
          const rr = await apiFetch<{ratings: Record<string, TripRating>}>(`/trips/ratings/batch?ids=${encodeURIComponent(ids)}`);
          setRatings(rr.ratings || {});
        } else {
          setRatings({});
        }
      } catch {
        setRatings({});
      }
      setLayout(computeWallLayout(list as any, Math.max(600, (canvasRef.current?.clientWidth || 1200) - 40)));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Не удалось загрузить поездки");
    } finally {
      setLoading(false);
    }
  }, [setLayout]);

  useEffect(() => {
    if (saveStatus === 'conflict') {
      const now = Date.now();
      if (now - lastConflictReloadRef.current > 1500) {
        lastConflictReloadRef.current = now;
        setError('Стена была изменена в другой сессии. Данные обновлены.');
        void load().finally(() => clearSaveStatus());
      }
    }
  }, [saveStatus, load, clearSaveStatus]);

  loadRef.current = load;
  useEffect(() => { void load(); }, [load]);

  const editor = useWallEditor({ trips, setTrips, load, layoutRef, canvasRef, setLayout, setError });
  const {
    busyId, creating, createOpen, setCreateOpen,
    newName, setNewName, newDesc, setNewDesc, newOpacity, setNewOpacity, newBg, setNewBg, newCover, setNewCover,
    newRoutePoints, setNewRoutePoints, newRouteName, setNewRouteName,
    droppingId,
    editId, setEditId, draftName, setDraftName, draftDesc, setDraftDesc, draftOpacity, setDraftOpacity, draftCover, setDraftCover, draftBg, setDraftBg,
    draftRoutePoints, setDraftRoutePoints, draftRouteName, setDraftRouteName,
    descInputRef, newDescInputRef, album, albumLoading, albumFor,
    insertEmoji, saveEdit, createTrip, loadAlbum, uploadCover, uploadCoverForNew, parseRouteFile, openEdit,
  } = editor;

  const bringToFront = async (tripId: string) => {
    const maxOrder = Math.max(0, ...tripsRef.current.map(t => typeof t.wall_order === 'number' ? t.wall_order : 0));
    const nextOrder = maxOrder + 1;
    bringToFrontZ(tripId);
    setTrips(prev => prev.map(t => t.id === tripId ? { ...t, wall_order: nextOrder } : t));
    try { await apiFetch(`/trips/${tripId}`, { method:'PUT', body: JSON.stringify({ wall_order: nextOrder }) }); } catch (e) { appLog.warn('wall.bring_to_front_failed', { tripId, message: e instanceof Error ? e.message : String(e) }); }
  };

  const canvasHeight = useMemo(() => {
    let max = 620;
    for (const r of Object.values(layout)) max = Math.max(max, r.y + r.h + 140);
    return max;
  }, [layout]);


  return (
    <Box sx={{ width: "100%", boxSizing: "border-box", px: 0 }}>
      <Box sx={{ display: "flex", alignItems: "flex-start", gap: 0 }}>
        {/* Left sidebar */}
        <Box sx={{ width: { xs: 54, md: 200 }, flexShrink: 0, minHeight: "calc(100vh - 90px)", borderRight: "1px solid #9bbad1", bgcolor: "#dceaf4", pt: 2, px: 1, position: "sticky", top: 0 }}>
          <Typography sx={{ fontSize: 11, fontWeight: 700, letterSpacing: 1, color: "#567", px: 1, mb: 1, display: { xs: "none", md: "block" } }}>ЖУРНАЛ</Typography>
          {[
            { label: "Аккаунты", hint: "скоро" },
            { label: "Поиск", hint: "скоро" },
            { label: "Страницы пользователей", hint: "скоро" },
          ].map((item) => (
            <Box key={item.label} sx={{ px: 1, py: 1, mb: 0.5, borderRadius: 2, color: "#445a6b", cursor: "default", '&:hover': { bgcolor: '#cedeea' } }}>
              <Typography sx={{ fontSize: 14, fontWeight: 600, display: { xs: "none", md: "block" } }}>{item.label}</Typography>
              <Typography sx={{ fontSize: 11, color: "#6a7f90", display: { xs: "none", md: "block" } }}>{item.hint}</Typography>
            </Box>
          ))}
        </Box>

        {/* Main */}
        <Box sx={{ flex: 1, minWidth: 0, position: "relative", pr: { xs: 1, md: 1.5 }, pl: { xs: 1, md: 1.5 }, pt: 1 }}>
          <Box sx={{ display: "flex", gap: 0.5, alignItems: "center", mb: 1, flexWrap: "wrap" }}>
            {([
              { id: "board", label: "Доска", icon: <DashboardIcon fontSize="small" /> },
              { id: "list", label: "Список", icon: <ViewListIcon fontSize="small" /> },
              { id: "grid", label: "Сетка", icon: <GridViewIcon fontSize="small" /> },
            ] as const).map((m) => (
              <AppButton key={m.id} size="small" variant={viewMode === m.id ? "contained" : "outlined"} onClick={() => setViewMode(m.id)} title={m.label} aria-label={m.label} sx={{ minWidth: 40, px: 1 }}>
                {m.icon}
              </AppButton>
            ))}
          </Box>
          {/* Controls under Oleg/Выход */}
          <Box sx={{ position: "fixed", top: 87, right: 16, zIndex: 2000, display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 0.5 }}>
            <Box sx={{ display: "flex", gap: 0.75, alignItems: "center" }}>
              <AppButton onClick={() => { setCreateOpen(v => { const next = !v; if (next) { setNewName(""); setNewDesc(""); setNewOpacity(1); setNewBg("page"); setNewCover(null); setNewRoutePoints(null); setNewRouteName(""); } return next; }); }} variant="contained" startIcon={<AddIcon sx={{ fontSize: 16 }} />} size="small"
                sx={{ borderRadius: 2, fontWeight: 600, whiteSpace: 'nowrap', px: 1.25, py: 0.4, fontSize: 13, minHeight: 30 }}>
                Новая поездка
              </AppButton>
              <IconButton onClick={() => { setUnlocked(v => !v); setEditId(null); }} title={unlocked ? "Закрыть редактирование" : "Открыть редактирование"} size="small"
                sx={{ bgcolor: "primary.main", color: "primary.contrastText", border: "1px solid", borderColor: "primary.dark", boxShadow: "none", '&:hover': { bgcolor: 'primary.dark' }, width: 32, height: 32 }}>
                {unlocked ? <LockOpenIcon sx={{ fontSize: 18 }} /> : <LockIcon sx={{ fontSize: 18 }} />}
              </IconButton>
            </Box>
            <FormControlLabel
              control={<Checkbox size="small" checked={showWallBackground} onChange={(e) => setShowWallBackground(e.target.checked)} />}
              label={<Typography sx={{ fontSize: 12, color: "text.secondary" }}>Отображение фона</Typography>}
              sx={{ mr: 0, ml: 0, bgcolor: "rgba(229,240,250,0.92)", border: "1px solid #9bbad1", borderRadius: 2, pr: 1 }}
            />
          </Box>

          {error && <Alert severity="error" sx={{ mb: 2, maxWidth: 1200, mr: 16 }} onClose={() => setError(null)}>{error}</Alert>}

          {createOpen && (
            <WallCreateTripForm
              newName={newName} setNewName={setNewName}
              newDesc={newDesc} setNewDesc={setNewDesc}
              newOpacity={newOpacity} setNewOpacity={setNewOpacity}
              newBg={newBg} setNewBg={setNewBg}
              newCover={newCover} setNewCover={setNewCover}
              newRouteName={newRouteName} newRoutePoints={newRoutePoints}
              creating={creating} busyId={busyId}
              backgrounds={BACKGROUNDS}
              mediaThumbUrl={mediaThumbUrl}
              onClose={() => setCreateOpen(false)}
              onCreate={() => { void createTrip(); }}
              onUploadCover={(file) => { void uploadCoverForNew(file); }}
              onParseRouteFile={(file) => { void parseRouteFile(file, 'new'); }}
              onClearRoute={() => { setNewRoutePoints(null); setNewRouteName(""); }}
              onInsertEmoji={(token) => insertEmoji('new', token)}
              newDescInputRef={newDescInputRef}
            />
          )}

          {loading ? (
            <Box sx={{ display: "flex", justifyContent: "center", p: 6 }}><CircularProgress /></Box>
          ) : viewMode === "list" ? (
            <Box sx={{ maxWidth: "100%", mr: 0, ml: 0, position: "relative", pt: 1.5, pr: 1.5 }}>
              <Box data-ui-module="Wall: журнал/область карточек" data-ui-note="Светлая область журнала с карточками (доска/список/сетка)" sx={{ position: "relative", border: "3px solid #556a7a", borderRadius: "8px", bgcolor: "#f7fbfe", boxShadow: "0 14px 34px rgba(25,35,45,0.16)", overflow: "hidden", backgroundImage: showWallBackground ? `linear-gradient(rgba(247,251,254,0.45), rgba(247,251,254,0.45)), url(${journalBgUrl})` : "none", backgroundSize: "100% auto", backgroundPosition: "center top", backgroundRepeat: "repeat-y" }}>
                <Box sx={{ position: "relative", minHeight: "calc(100vh - 40px)", p: 2.5, display: "flex", flexDirection: "column", gap: 1.25, maxWidth: 1100 }}>
              {trips.map((t) => {
                const isEditing = unlocked && editId === t.id;
                const cover = mediaThumbUrl(isEditing ? draftCover : t.cover_media_id);
                const rating = ratings[t.id];
                const bgId = isEditing ? draftBg : (t.wall_bg || "page");
                const bg = (BACKGROUNDS.find(b => b.id === bgId) || BACKGROUNDS[0]).style;
                const opacity = isEditing ? draftOpacity : (typeof t.wall_opacity === "number" ? t.wall_opacity : 1);
                const name = isEditing ? draftName : (t.name || "Без названия");
                const desc = isEditing ? draftDesc : (t.description || "");
                return (
                  <Paper key={t.id} elevation={0} onClick={() => { if (!unlocked && !isEditing) navigate(`/trips/${t.id}`, { state: { from: "/wall", wallView: viewMode } }); }} sx={{ position: "relative", p: 1.25, borderRadius: 3, border: "1px solid #9bbad1", bgcolor: "transparent", overflow: "hidden", cursor: !unlocked && !isEditing ? "pointer" : "default" }}>
                    <Box sx={{ position: "absolute", inset: 0, zIndex: 0, pointerEvents: "none", opacity, ...bg }} />
                    <Box sx={{ position: "relative", zIndex: 1, display: "flex", gap: 1.5, alignItems: "flex-start" }}>
                    <Box sx={{ width: 96, height: 96, flexShrink: 0, borderRadius: 2, overflow: "hidden", bgcolor: "rgba(210,225,235,0.55)", border: "1px solid rgba(120,145,165,0.25)" }}>
                      {cover ? <img src={cover} alt={name} style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} /> : <Box sx={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", color: "#6e7f8b", fontStyle: "italic", fontSize: 12 }}>фото</Box>}
                    </Box>
                    <Box sx={{ minWidth: 0, flex: 1 }}>
                      {!isEditing ? (
                        <>
                          <Box sx={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 1 }}>
                            <Typography sx={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: 22, lineHeight: 1.15, fontWeight: 700, color: "#1f2a33", wordBreak: "break-word" }}>
                              {name}
                            </Typography>
                            {rating && rating.ratings_count > 0 && (
                              <Box sx={{ fontSize: 11, color: "#6a5a2a", bgcolor: "rgba(255,248,225,0.92)", border: "1px solid #eadca8", borderRadius: 10, px: 0.9, py: 0.35, lineHeight: 1.2, textAlign: "right", flexShrink: 0 }}>
                                <Box>{"★".repeat(Math.round(rating.avg_rating || 0))}<Box component="span" sx={{ ml: 0.5, color: "#7a6a45" }}>{(rating.avg_rating || 0).toFixed(1)}</Box></Box>
                                <Box sx={{ fontSize: 9, color: "#7a6a45", mt: 0.15 }}>голосов: {rating.ratings_count}</Box>
                              </Box>
                            )}
                          </Box>
                          <Typography sx={{ mt: 0.5, whiteSpace: "pre-wrap", wordBreak: "break-word", color: "text.secondary", fontSize: 13, lineHeight: 1.45 }}>
                            {desc ? renderDescription(shortDescription(desc, 260)) : <Box component="span" sx={{ color: "#7b8a95", fontStyle: "italic" }}>Добавьте заметку о поездке...</Box>}
                          </Typography>
                          {unlocked && <Box sx={{ pt: 1 }} onClick={(e) => e.stopPropagation()}><AppButton size="small" variant="contained" onClick={() => openEdit(t)}>Редактировать</AppButton></Box>}
                        </>
                      ) : (
                        <Box onClick={(e) => e.stopPropagation()}>
                          <WallTripCardEditor
                            tripId={t.id}
                            draftName={draftName} setDraftName={setDraftName}
                            draftDesc={draftDesc} setDraftDesc={setDraftDesc}
                            draftOpacity={draftOpacity} setDraftOpacity={setDraftOpacity}
                            draftBg={draftBg} setDraftBg={setDraftBg}
                            draftCover={draftCover} setDraftCover={setDraftCover}
                            draftRouteName={draftRouteName} draftRoutePoints={draftRoutePoints}
                            busyId={busyId} albumLoading={albumLoading} albumFor={albumFor}
                            album={album}
                            backgrounds={BACKGROUNDS}
                            bodyFontSize={13}
                            mediaThumbUrl={mediaThumbUrl}
                            onUploadCover={(tripId, file) => { void uploadCover(tripId, file); }}
                            onLoadAlbum={(tripId) => { void loadAlbum(tripId); }}
                            onParseRouteFile={(file) => { void parseRouteFile(file, 'edit'); }}
                            onClearRoute={() => { setDraftRoutePoints(null); setDraftRouteName(""); }}
                            onInsertEmoji={(token) => insertEmoji('edit', token)}
                            onSave={() => { void saveEdit(t.id); }}
                            onCancel={() => setEditId(null)}
                            descInputRef={descInputRef}
                          />
                        </Box>
                      )}
                    </Box>
                    </Box>
                  </Paper>
                );
              })}
                </Box>
              </Box>
            </Box>
          ) : viewMode === "grid" ? (
            <Box sx={{ maxWidth: "100%", mr: 0, ml: 0, position: "relative", pt: 1.5, pr: 1.5 }}>
              <Box data-ui-module="Wall: журнал/область карточек" data-ui-note="Светлая область журнала с карточками (доска/список/сетка)" sx={{ position: "relative", border: "3px solid #556a7a", borderRadius: "8px", bgcolor: "#f7fbfe", boxShadow: "0 14px 34px rgba(25,35,45,0.16)", overflow: "hidden" }}>
                <Box sx={{ position: "relative", minHeight: "calc(100vh - 40px)", p: 2.5, backgroundImage: showWallBackground ? `linear-gradient(rgba(247,251,254,0.45), rgba(247,251,254,0.45)), url(${journalBgUrl})` : "none", backgroundSize: "100% auto", backgroundPosition: "center top", backgroundRepeat: "repeat-y", display: "grid", gridTemplateColumns: { xs: "repeat(2, minmax(0, 1fr))", sm: "repeat(3, minmax(0, 1fr))", md: "repeat(5, minmax(0, 1fr))", lg: "repeat(7, minmax(0, 1fr))" }, gap: 2, alignItems: "start", alignContent: "start" }}>
              {trips.map((t) => {
                const isEditing = unlocked && editId === t.id;
                const cover = mediaThumbUrl(isEditing ? draftCover : t.cover_media_id);
                const rating = ratings[t.id];
                const bgId = isEditing ? draftBg : (t.wall_bg || "page");
                const bg = (BACKGROUNDS.find(b => b.id === bgId) || BACKGROUNDS[0]).style;
                const opacity = isEditing ? draftOpacity : (typeof t.wall_opacity === "number" ? t.wall_opacity : 1);
                const name = isEditing ? draftName : (t.name || "Без названия");
                const desc = isEditing ? draftDesc : (t.description || "");
                return (
                  <Paper key={t.id} elevation={0} onClick={() => { if (!unlocked && !isEditing) navigate(`/trips/${t.id}`, { state: { from: "/wall", wallView: viewMode } }); }} sx={{ position: "relative", width: "100%", minWidth: 0, height: "calc((100vh - 280px) / 3)", minHeight: 220, p: 1.25, overflow: "hidden", borderRadius: 4, border: "1px solid #d8e2ea", boxShadow: "0 8px 20px rgba(25,35,45,0.10)", bgcolor: "transparent", cursor: !unlocked && !isEditing ? "pointer" : "default" }}>
                    <Box sx={{ position: "absolute", inset: 0, zIndex: 0, pointerEvents: "none", opacity, ...bg }} />
                    {rating && rating.ratings_count > 0 && !isEditing && (
                      <Box sx={{ position: "absolute", top: 8, right: 10, zIndex: 6, fontSize: 11, color: "#6a5a2a", bgcolor: "rgba(255,248,225,0.92)", border: "1px solid #eadca8", borderRadius: 10, px: 0.9, py: 0.35, lineHeight: 1.2, pointerEvents: "none", textAlign: "right" }}>
                        <Box>{"★".repeat(Math.round(rating.avg_rating || 0))}<Box component="span" sx={{ ml: 0.5, color: "#7a6a45" }}>{(rating.avg_rating || 0).toFixed(1)}</Box></Box>
                        <Box sx={{ fontSize: 9, color: "#7a6a45", mt: 0.15 }}>голосов: {rating.ratings_count}</Box>
                      </Box>
                    )}
                    <Box sx={{ position: "relative", zIndex: 2, height: "100%", display: "flex", flexDirection: "column" }}>
                      {!isEditing ? (
                        <>
                          <Box sx={{ display: "flow-root", minHeight: 0, overflow: "hidden", flex: 1 }}>
                            <Box sx={{ float: "left", width: 84, height: 84, mr: 1.25, mb: 0.75, borderRadius: 3, overflow: "hidden", bgcolor: "rgba(210,225,235,0.55)", border: "1px solid rgba(120,145,165,0.25)" }}>
                              {cover ? <img src={cover} alt={name} style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} /> : <Box sx={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", color: "#6e7f8b", fontStyle: "italic", fontSize: 12 }}>фото</Box>}
                            </Box>
                            <Typography variant="overline" sx={{ color: "#7a8792", letterSpacing: 1.2, lineHeight: 1.2, fontSize: 9 }}>Путешествие</Typography>
                            <Typography sx={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: 20, lineHeight: 1.1, fontWeight: 700, mb: 0.6, color: "#1f2a33", wordBreak: "break-word", overflowWrap: "break-word" }}>
                              {name}
                            </Typography>
                            <Typography sx={{ whiteSpace: "pre-wrap", wordBreak: "break-word", overflowWrap: "break-word", color: "#44545f", fontSize: 12, lineHeight: 1.45 }}>
                              {desc ? renderDescription(shortDescription(desc, 120)) : <Box component="span" sx={{ color: "#7b8a95", fontStyle: "italic" }}>Добавьте заметку о поездке...</Box>}
                            </Typography>
                          </Box>
                          {unlocked && <Box sx={{ pt: 1 }} onClick={(e) => e.stopPropagation()}><AppButton size="small" variant="contained" onClick={() => openEdit(t)}>Редактировать</AppButton></Box>}
                        </>
                      ) : (
                        <Box onClick={(e) => e.stopPropagation()}>
                          <WallTripCardEditor
                            tripId={t.id}
                            draftName={draftName} setDraftName={setDraftName}
                            draftDesc={draftDesc} setDraftDesc={setDraftDesc}
                            draftOpacity={draftOpacity} setDraftOpacity={setDraftOpacity}
                            draftBg={draftBg} setDraftBg={setDraftBg}
                            draftCover={draftCover} setDraftCover={setDraftCover}
                            draftRouteName={draftRouteName} draftRoutePoints={draftRoutePoints}
                            busyId={busyId} albumLoading={albumLoading} albumFor={albumFor}
                            album={album}
                            backgrounds={BACKGROUNDS}
                            bodyFontSize={13}
                            mediaThumbUrl={mediaThumbUrl}
                            onUploadCover={(tripId, file) => { void uploadCover(tripId, file); }}
                            onLoadAlbum={(tripId) => { void loadAlbum(tripId); }}
                            onParseRouteFile={(file) => { void parseRouteFile(file, 'edit'); }}
                            onClearRoute={() => { setDraftRoutePoints(null); setDraftRouteName(""); }}
                            onInsertEmoji={(token) => insertEmoji('edit', token)}
                            onSave={() => { void saveEdit(t.id); }}
                            onCancel={() => setEditId(null)}
                            descInputRef={descInputRef}
                          />
                        </Box>
                      )}
                    </Box>
                  </Paper>
                );
              })}
                </Box>
              </Box>
            </Box>
          ) : (
            <Box sx={{ maxWidth: "100%", mr: 0, ml: 0, position: "relative", pt: 1.5, pr: 1.5 }}>
              <Box sx={{ position: "absolute", inset: "10px 8px 0 0", border: "2px solid #8fa3b3", borderRadius: "10px", bgcolor: "#eef4f8", boxShadow: "0 8px 24px rgba(30,45,60,0.10)", pointerEvents: "none" }} />
              <Box data-ui-module="Wall: журнал/область карточек" data-ui-note="Светлая область журнала с карточками (доска/список/сетка)" sx={{ position: "relative", border: "3px solid #556a7a", borderRadius: "8px", bgcolor: "#f7fbfe", boxShadow: "0 14px 34px rgba(25,35,45,0.16)", overflow: "visible" }}>
                <Box sx={{ position: "absolute", top: -2, right: -2, width: 54, height: 54, zIndex: 20, pointerEvents: "none" }}>
                  <Box sx={{ position: "absolute", top: 0, right: 0, width: 0, height: 0, borderStyle: "solid", borderWidth: "0 54px 54px 0", borderColor: "transparent #d7e3ec transparent transparent", filter: "drop-shadow(-2px 2px 2px rgba(0,0,0,0.18))" }} />
                  <Box sx={{ position: "absolute", top: 0, right: 0, width: 0, height: 0, borderStyle: "solid", borderWidth: "0 48px 48px 0", borderColor: "transparent #f9fcff transparent transparent" }} />
                </Box>
                <Box sx={{ position: "absolute", inset: 8, border: "1px solid #b7c8d6", borderRadius: "4px", pointerEvents: "none", zIndex: 1 }} />
                <Box ref={canvasRef} sx={{ position: "relative", minHeight: `max(${canvasHeight}px, calc(100vh - 40px))`, maxWidth: "100%", mx: "auto", pb: 10, pt: 3, px: 2.5, backgroundImage: showWallBackground ? `linear-gradient(rgba(247,251,254,0.45), rgba(247,251,254,0.45)), url(${journalBgUrl})` : "none", backgroundSize: "100% auto", backgroundPosition: "center top", backgroundRepeat: "repeat-y" }}>
                  <Box component="img" src={compassUrl} alt="" aria-hidden
                    sx={{ position: "fixed", right: 28, bottom: 28, width: { xs: 110, md: 160 }, height: "auto", zIndex: 0, pointerEvents: "none", userSelect: "none", filter: "drop-shadow(0 6px 10px rgba(0,0,0,0.22))", opacity: 0.9 }} />
                  {saveStatus !== 'idle' && (
                    <Box sx={{ position: 'sticky', top: 8, left: 8, zIndex: 50, display: 'inline-flex', mb: 1, px: 1, py: 0.25, borderRadius: 1, fontSize: 12, bgcolor: 'rgba(255,255,255,0.8)', color: (saveStatus==='error' || saveStatus==='conflict') ? '#b71c1c' : '#4f6a57', border: '1px solid rgba(0,0,0,0.08)' }}>
                      {saveStatus==='saving' ? 'Сохранение макета…' : saveStatus==='saved' ? 'Макет сохранён' : saveStatus==='conflict' ? 'Конфликт: обновите страницу' : 'Ошибка сохранения макета'}
                    </Box>
                  )}
                  {trips.map((t) => {
                    const r = layout[t.id] || { x: 20, y: 20, ...defaultSize(t) };
                    const isEditing = unlocked && editId === t.id;
                    const opacity = isEditing ? draftOpacity : (typeof t.wall_opacity === "number" ? t.wall_opacity : 1);
                    const bgId = isEditing ? draftBg : (t.wall_bg || "page");
                    const bg = (BACKGROUNDS.find(b => b.id === bgId) || BACKGROUNDS[0]).style;
                    const cover = mediaThumbUrl(isEditing ? draftCover : t.cover_media_id);
                    const name = isEditing ? draftName : t.name;
                    const desc = isEditing ? draftDesc : (t.description || "");
                    const z = 10 + (typeof t.wall_order === 'number' ? t.wall_order : 0);
                    const dropping = droppingId === t.id;
                    const rating = ratings[t.id];
                    return (
                      <Paper key={t.id} elevation={0}
                        onMouseDown={() => { if (unlocked) void bringToFront(t.id); }}
                        onClick={() => { if (!unlocked && !isEditing) navigate(`/trips/${t.id}`, { state: { from: "/wall", wallView: viewMode } }); }}
                        sx={{ position: "absolute", left: r.x, top: r.y, width: r.w, height: r.h, p: 1.25, overflow: "hidden", borderRadius: 4, border: "1px solid #d8e2ea", boxShadow: "0 8px 20px rgba(25,35,45,0.10)", zIndex: z, bgcolor: "transparent", cursor: !unlocked && !isEditing ? "pointer" : "default",
                          animation: dropping ? "dropIn 0.65s cubic-bezier(.2,.8,.2,1)" : "none",
                          '@keyframes dropIn': { '0%': { transform: 'translateY(-260px) scale(0.96)', opacity: 0.2 }, '70%': { transform: 'translateY(12px) scale(1.01)', opacity: 1 }, '100%': { transform: 'translateY(0) scale(1)', opacity: 1 } },
                          transition: "box-shadow .2s ease" }}>
                        {unlocked && !isEditing && (
                          <Box onMouseDown={(e) => { e.preventDefault(); e.stopPropagation(); void bringToFront(t.id); startDrag(t.id, 'move', e, r, (typeof t.wall_order === 'number' ? t.wall_order : 0)); }}
                            sx={{ position: "absolute", inset: 0, cursor: "grab", zIndex: 1 }} />
                        )}
                        <Box sx={{ position: "relative", zIndex: 2, height: "100%", display: "flex", flexDirection: "column", pointerEvents: unlocked && !isEditing ? "none" : "auto" }}>
                          {!isEditing ? (
                            <WallTripCardView
                              tripId={t.id}
                              name={name}
                              description={desc}
                              cover={cover}
                              rating={rating}
                              unlocked={unlocked}
                              width={r.w}
                              height={r.h}
                              opacity={opacity}
                              bgStyle={bg as React.CSSProperties}
                              titleFontSize={titleFontSize}
                              bodyFontSize={bodyFontSize}
                              renderDescription={renderDescription}
                              shortDescription={shortDescription}
                              onOpenEdit={() => openEdit(t)}
                              wallView={viewMode}
                            />
                          ) : (
                            <WallTripCardEditor
                              tripId={t.id}
                              draftName={draftName} setDraftName={setDraftName}
                              draftDesc={draftDesc} setDraftDesc={setDraftDesc}
                              draftOpacity={draftOpacity} setDraftOpacity={setDraftOpacity}
                              draftBg={draftBg} setDraftBg={setDraftBg}
                              draftCover={draftCover} setDraftCover={setDraftCover}
                              draftRouteName={draftRouteName} draftRoutePoints={draftRoutePoints}
                              busyId={busyId} albumLoading={albumLoading} albumFor={albumFor}
                              album={album}
                              backgrounds={BACKGROUNDS}
                              bodyFontSize={bodyFontSize(r.w, r.h)}
                              mediaThumbUrl={mediaThumbUrl}
                              onUploadCover={(tripId, file) => { void uploadCover(tripId, file); }}
                              onLoadAlbum={(tripId) => { void loadAlbum(tripId); }}
                              onParseRouteFile={(file) => { void parseRouteFile(file, 'edit'); }}
                              onClearRoute={() => { setDraftRoutePoints(null); setDraftRouteName(""); }}
                              onInsertEmoji={(token) => insertEmoji('edit', token)}
                              onSave={() => { void saveEdit(t.id); }}
                              onCancel={() => setEditId(null)}
                              descInputRef={descInputRef}
                            />
                          )}
                        </Box>
                        {unlocked && (
                          <Box onMouseDown={(e) => { e.preventDefault(); e.stopPropagation(); void bringToFront(t.id); startDrag(t.id, 'resize', e, r, (typeof t.wall_order === 'number' ? t.wall_order : 0)); }}
                            title="Изменить размер"
                            sx={{ position: "absolute", right: 6, bottom: 6, width: 18, height: 18, cursor: "nwse-resize", zIndex: 5, borderRight: "3px solid rgba(70,90,110,0.55)", borderBottom: "3px solid rgba(70,90,110,0.55)", borderRadius: "0 0 4px 0" }} />
                        )}
                      </Paper>
                    );
                  })}
                </Box>
              </Box>
            </Box>
          )}
        </Box>
      </Box>
    </Box>
  );
}
