import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import { Alert, Box, Button, CircularProgress, IconButton, Paper, Slider, TextField, Typography } from "@mui/material";
import LockIcon from "@mui/icons-material/Lock";
import LockOpenIcon from "@mui/icons-material/LockOpen";
import AddIcon from "@mui/icons-material/Add";
import { apiFetch, getApiBase, getAuthToken } from "../api/client";
import type { CSSProperties } from "react";
import { resolveEmojiToken } from "../components/wall/emojiPacks";
import { WallEmojiPicker } from "../components/wall/WallEmojiPicker";
import { computeWallLayout, useWallLayout } from "../components/wall/useWallLayout";
import journalBgUrl from "../assets/ui/journal-bg.jpg";
import compassUrl from "../assets/ui/compass.png";

type Trip = {
  id: string; name: string; description?: string | null; cover_media_id?: string | null;
  wall_size?: "s" | "m" | "l" | null; wall_opacity?: number | null; wall_order?: number | null;
  wall_w?: number | null; wall_h?: number | null; wall_x?: number | null; wall_y?: number | null; wall_bg?: string | null;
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
  const base = getApiBase();
  return `${base}/media/${encodeURIComponent(mediaId)}/thumb`;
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
  const [trips, setTrips] = useState<Trip[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [unlocked, setUnlocked] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newOpacity, setNewOpacity] = useState<number>(1);
  const [newBg, setNewBg] = useState<string>("page");
  const [newCover, setNewCover] = useState<string | null>(null);
  const [newRoutePoints, setNewRoutePoints] = useState<Array<{lat:number;lng:number;elevation?:number|null;time?:string|null}> | null>(null);
  const [newRouteName, setNewRouteName] = useState<string>("");
  const [newRouteFormat, setNewRouteFormat] = useState<string>("gpx");
  const [droppingId, setDroppingId] = useState<string | null>(null);
  const [ratings, setRatings] = useState<Record<string, TripRating>>({});

  const [editId, setEditId] = useState<string | null>(null);
  const [draftName, setDraftName] = useState("");
  const [draftDesc, setDraftDesc] = useState("");
  const [draftOpacity, setDraftOpacity] = useState<number>(1);
  const [draftCover, setDraftCover] = useState<string | null>(null);
  const [draftBg, setDraftBg] = useState<string>("page");
  const [draftRoutePoints, setDraftRoutePoints] = useState<Array<{lat:number;lng:number;elevation?:number|null;time?:string|null}> | null>(null);
  const [draftRouteName, setDraftRouteName] = useState<string>("");
  const [draftRouteFormat, setDraftRouteFormat] = useState<string>("gpx");
  const descInputRef = useRef<HTMLTextAreaElement | null>(null);
  const newDescInputRef = useRef<HTMLTextAreaElement | null>(null);
  const [album, setAlbum] = useState<MediaItem[]>([]);
  const [albumLoading, setAlbumLoading] = useState(false);
  const [albumFor, setAlbumFor] = useState<string | null>(null);

  const canvasRef = useRef<HTMLDivElement | null>(null);
  const { layout, setLayout, layoutRef, startDrag, bringToFrontZ, maxZ, dragRef, saveStatus } = useWallLayout(trips);
  const tripsRef = useRef(trips);
  useEffect(() => { tripsRef.current = trips; }, [trips]);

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
      // ratings batch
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
  }, []);

  useEffect(() => { void load(); }, [load]);

  const openEdit = (t: Trip) => {
    setEditId(t.id); setDraftName(t.name); setDraftDesc(t.description || "");
    setDraftOpacity(typeof t.wall_opacity === "number" ? t.wall_opacity : 1);
    setDraftCover(t.cover_media_id || null); setDraftBg(t.wall_bg || "page");
    setDraftRoutePoints(null); setDraftRouteName(""); setDraftRouteFormat("gpx");
    setAlbumFor(null); setAlbum([]);
  };

  const saveEdit = async (tripId: string) => {
    const original = trips.find((x) => x.id === tripId);
    setBusyId(tripId);
    try {
      const body: any = { name: draftName.trim() || undefined, description: draftDesc, wall_opacity: draftOpacity, wall_bg: draftBg };
      const origCover = original?.cover_media_id || null;
      if (draftCover !== origCover) { if (draftCover) body.cover_media_id = draftCover; else body.clear_cover = true; }
      if (draftRoutePoints) { body.route_points = draftRoutePoints; body.route_format = "gpx"; }
      await apiFetch(`/trips/${tripId}`, { method: "PUT", body: JSON.stringify(body) });
      setTrips(prev => prev.map(t => t.id === tripId ? { ...t, name: body.name || t.name, description: body.description, wall_opacity: body.wall_opacity, wall_bg: body.wall_bg, cover_media_id: body.clear_cover ? null : (body.cover_media_id ?? t.cover_media_id) } : t));
      setEditId(null);
      setDraftRoutePoints(null); setDraftRouteName("");
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка сохранения"); }
    finally { setBusyId(null); }
  };

  const findBottomPlacement = (w: number, h: number) => {
    const rects = Object.values(layoutRef.current);
    const y = rects.length ? Math.max(...rects.map(r => r.y + r.h)) + 24 : 24;
    // place at leftmost spot on new bottom row
    let x = 24;
    const candidate = { x, y, w, h };
    // simple nudge right if overlapping
    let guard = 0;
    while (guard < 50 && rects.some(r => rectsOverlap(candidate, r))) {
      candidate.x += 40;
      guard++;
      const maxX = Math.max(400, (canvasRef.current?.clientWidth || 1000) - w - 24);
      if (candidate.x > maxX) { candidate.x = 24; candidate.y += 40; }
    }
    return candidate;
  };

  const insertEmoji = (target: 'edit' | 'new', token: string) => {
    const ref = target === 'edit' ? descInputRef.current : newDescInputRef.current;
    const setter = target === 'edit' ? setDraftDesc : setNewDesc;
    setter((prev) => {
      const el = ref;
      if (!el || typeof el.selectionStart !== 'number' || typeof el.selectionEnd !== 'number') return prev + token;
      const start = el.selectionStart;
      const end = el.selectionEnd;
      const next = prev.slice(0, start) + token + prev.slice(end);
      requestAnimationFrame(() => {
        el.focus();
        const pos = start + token.length;
        el.setSelectionRange(pos, pos);
      });
      return next;
    });
  };

  const createTrip = async () => {
    if (!newName.trim()) return; setCreating(true);
    try {
      const created = await apiFetch<{ trip: Trip }>("/trips", { method: "POST", body: JSON.stringify({ name: newName.trim(), description: newDesc, route_points: newRoutePoints || [], route_format: newRouteFormat || "gpx" }) });
      const trip = (created as any).trip as Trip;
      const target = findBottomPlacement(360, 320);
      const patch: any = { wall_x: target.x, wall_y: target.y, wall_w: target.w, wall_h: target.h, wall_order: (trips.length + 1), wall_opacity: newOpacity, wall_bg: newBg };
      if (newCover) patch.cover_media_id = newCover;
      try {
        await apiFetch(`/trips/${trip.id}`, { method: "PUT", body: JSON.stringify(patch) });
      } catch (e) {
        // trip already created; show warning but continue
        setError(e instanceof Error ? `Поездка создана, но часть настроек стены не сохранилась: ${e.message}` : "Поездка создана, но часть настроек стены не сохранилась");
      }
      setCreateOpen(false);
      setNewName(""); setNewDesc(""); setNewOpacity(1); setNewBg("page"); setNewCover(null); setNewRoutePoints(null); setNewRouteName("");
      await load();
      setLayout(prev => ({ ...prev, [trip.id]: target }));
      setDroppingId(trip.id);
      window.setTimeout(() => setDroppingId(null), 700);
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка создания"); }
    finally { setCreating(false); }
  };

  const loadAlbum = async (tripId: string) => {
    setAlbumFor(tripId); setAlbumLoading(true);
    try { const data = await apiFetch<{ media: MediaItem[] }>(`/trips/${tripId}/media`); setAlbum((data.media || []).filter((m) => m.media_type === "photo")); }
    catch { setAlbum([]); } finally { setAlbumLoading(false); }
  };

  const uploadCover = async (tripId: string, file: File) => {
    setBusyId(tripId);
    try {
      const base = getApiBase(); 
      const form = new FormData(); form.append("file", file);
      const res = await fetch(`${base}/media/upload`, { method: "POST", headers: getAuthToken() ? { Authorization: `Bearer ${getAuthToken()}` } : {}, body: form });
      const data = await res.json(); if (!res.ok || !data?.media?.id) throw new Error(data?.error?.message || "Ошибка загрузки");
      setDraftCover(data.media.id);
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка загрузки аватара"); }
    finally { setBusyId(null); }
  };

  const uploadCoverForNew = async (file: File) => {
    setBusyId("new");
    try {
      const base = getApiBase(); 
      const form = new FormData(); form.append("file", file);
      const res = await fetch(`${base}/media/upload`, { method: "POST", headers: getAuthToken() ? { Authorization: `Bearer ${getAuthToken()}` } : {}, body: form });
      const data = await res.json(); if (!res.ok || !data?.media?.id) throw new Error(data?.error?.message || "Ошибка загрузки");
      setNewCover(data.media.id);
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка загрузки аватара"); }
    finally { setBusyId(null); }
  };

  const parseRouteFile = async (file: File, target: 'new' | 'edit') => {
    try {
      const base = getApiBase(); 
      const form = new FormData(); form.append("file", file);
      const res = await fetch(`${base}/routes/parse`, { method: "POST", headers: getAuthToken() ? { Authorization: `Bearer ${getAuthToken()}` } : {}, body: form });
      const data = await res.json();
      if (!res.ok || !data?.points) throw new Error(data?.error?.message || "Не удалось разобрать маршрут");
      const pts = (data.points as any[]).map((p) => ({ lat: Number(p.lat), lng: Number(p.lng), elevation: p.elevation ?? null, time: p.time ?? null })).filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lng));
      const fmt = (data.format || 'gpx');
      if (target === 'new') { setNewRoutePoints(pts); setNewRouteName(file.name); setNewRouteFormat(fmt); }
      else { setDraftRoutePoints(pts); setDraftRouteName(file.name); setDraftRouteFormat(fmt); }
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка загрузки маршрута"); }
  };

  const bringToFront = async (tripId: string) => {
    const maxOrder = Math.max(0, ...tripsRef.current.map(t => typeof t.wall_order === 'number' ? t.wall_order : 0));
    const nextOrder = maxOrder + 1;
    bringToFrontZ(tripId);
    setTrips(prev => prev.map(t => t.id === tripId ? { ...t, wall_order: nextOrder } : t));
    try { await apiFetch(`/trips/${tripId}`, { method:'PUT', body: JSON.stringify({ wall_order: nextOrder }) }); } catch (e) { console.warn('bringToFront save failed', e); }
  };

  const canvasHeight = useMemo(() => {
    let max = 620;
    for (const r of Object.values(layout)) max = Math.max(max, r.y + r.h + 140);
    return max;
  }, [layout]);


  return (
    <Box sx={{ width: "100vw", ml: "calc(50% - 50vw)", boxSizing: "border-box", pr: 0.5, pl: 0 }}>
      <Box sx={{ display: "flex", alignItems: "flex-start", gap: 0 }}>
        {/* Left sidebar */}
        <Box sx={{ width: { xs: 54, md: 200 }, flexShrink: 0, minHeight: "calc(100vh - 90px)", borderRight: "1px solid #c9d8e4", bgcolor: "#dceaf4", pt: 2, px: 1, position: "sticky", top: 0 }}>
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
          {/* Controls under Oleg/Выход */}
          <Box sx={{ position: "fixed", top: 87, right: 16, zIndex: 2000, display: "flex", gap: 0.75, alignItems: "center" }}>
            <Button onClick={() => { setCreateOpen(v => { const next = !v; if (next) { setNewName(""); setNewDesc(""); setNewOpacity(1); setNewBg("page"); setNewCover(null); setNewRoutePoints(null); setNewRouteName(""); } return next; }); }} variant="contained" startIcon={<AddIcon sx={{ fontSize: 16 }} />} size="small"
              sx={{ bgcolor: "#b7d7ef", color: "#000", borderRadius: 2, textTransform: "none", fontWeight: 600, boxShadow: "none", '&:hover': { bgcolor: '#9cc7e8' }, whiteSpace: 'nowrap', px: 1.25, py: 0.4, fontSize: 13, minHeight: 30 }}>
              Новая поездка
            </Button>
            <IconButton onClick={() => { setUnlocked(v => !v); setEditId(null); }} title={unlocked ? "Закрыть редактирование" : "Открыть редактирование"} size="small"
              sx={{ bgcolor: "#b7d7ef", color: "#000", border: "1px solid #9cc7e8", boxShadow: "none", '&:hover': { bgcolor: '#9cc7e8' }, width: 32, height: 32 }}>
              {unlocked ? <LockOpenIcon sx={{ fontSize: 18 }} /> : <LockIcon sx={{ fontSize: 18 }} />}
            </IconButton>
          </Box>

          {error && <Alert severity="error" sx={{ mb: 2, maxWidth: 1200, mr: 16 }} onClose={() => setError(null)}>{error}</Alert>}

          {createOpen && (
            <Box sx={{ position: "fixed", inset: 0, zIndex: 2500, bgcolor: "rgba(35,50,65,0.28)", display: "flex", alignItems: "center", justifyContent: "center", p: 2 }} onMouseDown={(e) => { if (e.target === e.currentTarget) setCreateOpen(false); }}>
              <Paper elevation={8} sx={{ width: "min(980px, 94vw)", maxHeight: "88vh", overflowY: "auto", p: 4, borderRadius: 4, bgcolor: "#fbfdfd", border: "2px solid #7f97a8", boxShadow: "0 24px 60px rgba(0,0,0,0.25)", position: "relative" }}>
                <Typography sx={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: 34, fontWeight: 700, mb: 1, color: "#1f2a33" }}>Новая страница поездки</Typography>
                <Typography sx={{ color: "#5f7282", mb: 3 }}>Заполните карточку — после сохранения она упадёт на страницу журнала.</Typography>
                <TextField label="Название" fullWidth value={newName} onChange={(e) => setNewName(e.target.value)} sx={{ mb: 2 }} />
                <TextField label="Описание / заметка" fullWidth multiline minRows={6} value={newDesc} onChange={(e) => setNewDesc(e.target.value)} sx={{ mb: 2 }} inputRef={newDescInputRef} />

                <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2, mb: 2 }}>
                  <Box>
                    <Typography variant="caption">Прозрачность: {Math.round(newOpacity * 100)}%</Typography>
                    <Slider min={0.1} max={1} step={0.05} value={newOpacity} onChange={(_, v) => setNewOpacity(Number(v))} />
                  </Box>
                  <Box>
                    <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Фон карточки</Typography>
                    <Box sx={{ display: "flex", gap: 0.75, flexWrap: "wrap" }}>
                      {BACKGROUNDS.map((bgOpt) => (
                        <button key={bgOpt.id} type="button" onClick={() => setNewBg(bgOpt.id)} title={bgOpt.name}
                          style={{ width: 34, height: 34, borderRadius: 10, border: newBg === bgOpt.id ? "2px solid #1976d2" : "1px solid #c8d6e2", padding: 0, cursor: "pointer", ...(bgOpt.style as any) }} />
                      ))}
                    </Box>
                  </Box>
                </Box>

                <Box sx={{ mb: 2 }}>
                  <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Аватар поездки</Typography>
                  <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
                    <Box sx={{ width: 72, height: 72, borderRadius: 3, overflow: "hidden", bgcolor: "rgba(210,225,235,0.6)", border: "1px solid #cfdbe6" }}>
                      {newCover ? <img src={mediaThumbUrl(newCover) || ""} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : null}
                    </Box>
                    <Button size="small" component="label" variant="outlined" disabled={busyId === "new"}>Из файла<input hidden type="file" accept="image/*" onChange={(e) => { const f = e.target.files?.[0]; if (f) void uploadCoverForNew(f); e.currentTarget.value = ""; }} /></Button>
                    {newCover && <Button size="small" color="warning" onClick={() => setNewCover(null)}>Убрать</Button>}
                    <Typography variant="caption" color="text.secondary">Выбор из альбома доступен после создания поездки (в редактировании).</Typography>
                  </Box>
                </Box>

                <Box sx={{ mb: 2 }}>
                  <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>GPS маршрут (GPX/KML/TCX)</Typography>
                  <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
                    <Button size="small" component="label" variant="outlined">Выбрать файл<input hidden type="file" accept=".gpx,.kml,.tcx,application/gpx+xml,application/vnd.google-earth.kml+xml,application/xml,text/xml" onChange={(e) => { const f = e.target.files?.[0]; if (f) void parseRouteFile(f, 'new'); e.currentTarget.value = ""; }} /></Button>
                    <Typography variant="body2" color="text.secondary">{newRouteName ? `Файл: ${newRouteName}${newRoutePoints ? ` (точек: ${newRoutePoints.length})` : ""}` : "Маршрут не выбран"}</Typography>
                    {newRoutePoints && <Button size="small" color="warning" onClick={() => { setNewRoutePoints(null); setNewRouteName(""); }}>Убрать</Button>}
                  </Box>
                </Box>

                <Box sx={{ mb: 2 }}>
                  <WallEmojiPicker onInsert={(token) => insertEmoji('new', token)} />
                </Box>

                <Box sx={{ display: "flex", gap: 1.5, justifyContent: "flex-end" }}>
                  <Button onClick={() => setCreateOpen(false)}>Отмена</Button>
                  <Button variant="contained" onClick={() => void createTrip()} disabled={creating || !newName.trim()} sx={{ bgcolor: "#2f6ea5" }}>Сохранить</Button>
                </Box>
              </Paper>
            </Box>
          )}

          {loading ? (
            <Box sx={{ display: "flex", justifyContent: "center", p: 6 }}><CircularProgress /></Box>
          ) : (
            <Box sx={{ maxWidth: "100%", mr: 0, ml: 0, position: "relative", pt: 1.5, pr: 1.5 }}>
              <Box sx={{ position: "absolute", inset: "10px 8px 0 0", border: "2px solid #8fa3b3", borderRadius: "10px", bgcolor: "#eef4f8", boxShadow: "0 8px 24px rgba(30,45,60,0.10)", pointerEvents: "none" }} />
              <Box sx={{ position: "relative", border: "3px solid #556a7a", borderRadius: "8px", bgcolor: "#f7fbfe", boxShadow: "0 14px 34px rgba(25,35,45,0.16)", overflow: "visible" }}>
                <Box sx={{ position: "absolute", top: -2, right: -2, width: 54, height: 54, zIndex: 20, pointerEvents: "none" }}>
                  <Box sx={{ position: "absolute", top: 0, right: 0, width: 0, height: 0, borderStyle: "solid", borderWidth: "0 54px 54px 0", borderColor: "transparent #d7e3ec transparent transparent", filter: "drop-shadow(-2px 2px 2px rgba(0,0,0,0.18))" }} />
                  <Box sx={{ position: "absolute", top: 0, right: 0, width: 0, height: 0, borderStyle: "solid", borderWidth: "0 48px 48px 0", borderColor: "transparent #f9fcff transparent transparent" }} />
                </Box>
                <Box sx={{ position: "absolute", inset: 8, border: "1px solid #b7c8d6", borderRadius: "4px", pointerEvents: "none", zIndex: 1 }} />
                <Box ref={canvasRef} sx={{ position: "relative", minHeight: `max(${canvasHeight}px, calc(100vh - 40px))`, maxWidth: "100%", mx: "auto", pb: 10, pt: 3, px: 2.5, backgroundImage: `linear-gradient(rgba(247,251,254,0.45), rgba(247,251,254,0.45)), url(${journalBgUrl})`, backgroundSize: "100% auto", backgroundPosition: "center top", backgroundRepeat: "repeat-y" }}>
                  <Box component="img" src={compassUrl} alt="" aria-hidden
                    sx={{ position: "fixed", right: 28, bottom: 28, width: { xs: 110, md: 160 }, height: "auto", zIndex: 0, pointerEvents: "none", userSelect: "none", filter: "drop-shadow(0 6px 10px rgba(0,0,0,0.22))", opacity: 0.9 }} />
                  {saveStatus !== 'idle' && (
                    <Box sx={{ position: 'sticky', top: 8, left: 8, zIndex: 50, display: 'inline-flex', mb: 1, px: 1, py: 0.25, borderRadius: 1, fontSize: 12, bgcolor: 'rgba(255,255,255,0.8)', color: saveStatus==='error' ? '#b71c1c' : '#4f6a57', border: '1px solid rgba(0,0,0,0.08)' }}>
                      {saveStatus==='saving' ? 'Сохранение макета…' : saveStatus==='saved' ? 'Макет сохранён' : 'Ошибка сохранения макета'}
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
                        sx={{ position: "absolute", left: r.x, top: r.y, width: r.w, height: r.h, p: 1.25, overflow: "hidden", borderRadius: 4, border: "1px solid #d8e2ea", boxShadow: "0 8px 20px rgba(25,35,45,0.10)", zIndex: z, bgcolor: "transparent",
                          animation: dropping ? "dropIn 0.65s cubic-bezier(.2,.8,.2,1)" : "none",
                          '@keyframes dropIn': { '0%': { transform: 'translateY(-260px) scale(0.96)', opacity: 0.2 }, '70%': { transform: 'translateY(12px) scale(1.01)', opacity: 1 }, '100%': { transform: 'translateY(0) scale(1)', opacity: 1 } },
                          transition: "box-shadow .2s ease" }}>
                        <Box sx={{ position: "absolute", inset: 0, zIndex: 0, pointerEvents: "none", opacity, ...bg }} />
                        {rating && rating.ratings_count > 0 && (
                          <Box sx={{ position: "absolute", top: 8, right: 10, zIndex: 6, fontSize: 11, color: "#6a5a2a", bgcolor: "rgba(255,248,225,0.92)", border: "1px solid #eadca8", borderRadius: 10, px: 0.9, py: 0.35, lineHeight: 1.2, pointerEvents: "none", textAlign: "right" }}>
                            <Box>{"★".repeat(Math.round(rating.avg_rating || 0))}<Box component="span" sx={{ ml: 0.5, color: "#7a6a45" }}>{(rating.avg_rating || 0).toFixed(1)}</Box></Box>
                            <Box sx={{ fontSize: 9, color: "#7a6a45", mt: 0.15 }}>голосов: {rating.ratings_count}</Box>
                          </Box>
                        )}
                        {unlocked && !isEditing && (
                          <Box onMouseDown={(e) => { e.preventDefault(); e.stopPropagation(); void bringToFront(t.id); startDrag(t.id, 'move', e, r, (typeof t.wall_order === 'number' ? t.wall_order : 0)); }}
                            sx={{ position: "absolute", inset: 0, cursor: "grab", zIndex: 1 }} />
                        )}
                        <Box sx={{ position: "relative", zIndex: 2, height: "100%", display: "flex", flexDirection: "column", pointerEvents: unlocked && !isEditing ? "none" : "auto" }}>
                          {!isEditing ? (
                            <>
                              <Box sx={{ display: "flow-root", minHeight: 0, overflow: "hidden", flex: 1 }}>
                                <Box sx={{ float: "left", width: Math.max(72, Math.min(120, r.w * 0.32)), height: Math.max(72, Math.min(120, r.w * 0.32)), mr: 1.25, mb: 0.75, borderRadius: 3, overflow: "hidden", bgcolor: "rgba(210,225,235,0.55)", border: "1px solid rgba(120,145,165,0.25)" }}>
                                  {cover ? <img src={cover} alt={name} style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} /> : <Box sx={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", color: "#6e7f8b", fontStyle: "italic", fontSize: 12 }}>фото</Box>}
                                </Box>
                                <Typography variant="overline" sx={{ color: "#7a8792", letterSpacing: 1.2, lineHeight: 1.2, fontSize: 9 }}>Путешествие</Typography>
                                <Typography sx={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: titleFontSize(name, r.w, r.h), lineHeight: 1.1, fontWeight: 700, mb: 0.6, color: "#1f2a33", wordBreak: "break-word", overflowWrap: "break-word" }}>
                                  {unlocked ? (
                                    <span style={{ color: "inherit" }}>{name || "Без названия"}</span>
                                  ) : (
                                    <RouterLink to={`/trips/${t.id}`} state={{ from: "/wall" }} style={{ color: "inherit", textDecoration: "none", pointerEvents: "auto" }}>{name || "Без названия"}</RouterLink>
                                  )}
                                </Typography>
                                <Typography sx={{ whiteSpace: "pre-wrap", wordBreak: "break-word", overflowWrap: "break-word", color: "#44545f", fontSize: bodyFontSize(r.w, r.h), lineHeight: 1.45 }}>
                                  {desc ? renderDescription(shortDescription(desc, 120)) : <Box component="span" sx={{ color: "#7b8a95", fontStyle: "italic" }}>Добавьте заметку о поездке...</Box>}
                                </Typography>
                              </Box>
                              {unlocked && <Box sx={{ pt: 1, pointerEvents: "auto" }}><Button size="small" variant="contained" onClick={() => openEdit(t)} sx={{ fontWeight: 700, bgcolor: "#2f6ea5", color: "#fff", '&:hover': { bgcolor: '#255f90' } }}>Редактировать</Button></Box>}
                            </>
                          ) : (
                            <Box sx={{ display: "flex", flexDirection: "column", gap: 1, height: "100%", overflowY: "auto", pr: 0.5, fontSize: bodyFontSize(r.w, r.h), '& .MuiInputBase-root': { fontSize: Math.max(12, bodyFontSize(r.w, r.h) - 1), bgcolor: 'rgba(255,255,255,0.72)' }, '& .MuiInputLabel-root': { fontSize: Math.max(12, bodyFontSize(r.w, r.h) - 1) } }}>
                              <TextField label="Название" size="small" value={draftName} onChange={(e) => setDraftName(e.target.value)} />
                              <TextField label="Описание / заметка" size="small" value={draftDesc} onChange={(e) => setDraftDesc(e.target.value)} multiline minRows={3} inputRef={descInputRef} />
                              <Box>
                                <Typography variant="caption">Прозрачность: {Math.round(draftOpacity * 100)}%</Typography>
                                <Slider min={0.1} max={1} step={0.05} value={draftOpacity} onChange={(_, v) => setDraftOpacity(Number(v))} />
                              </Box>
                              <Box>
                                <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Фон карточки</Typography>
                                <Box sx={{ display: "flex", gap: 0.75, flexWrap: "wrap" }}>
                                  {BACKGROUNDS.map((bgOpt) => (
                                    <button key={bgOpt.id} type="button" onClick={() => setDraftBg(bgOpt.id)} title={bgOpt.name}
                                      style={{ width: 34, height: 34, borderRadius: 10, border: draftBg === bgOpt.id ? "2px solid #1976d2" : "1px solid #c8d6e2", padding: 0, cursor: "pointer", ... (bgOpt.style as any) }} />
                                  ))}
                                </Box>
                              </Box>
                              <Box>
                                <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Аватар поездки</Typography>
                                <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
                                  <Box sx={{ width: 64, height: 64, borderRadius: 3, overflow: "hidden", bgcolor: "rgba(210,225,235,0.6)", border: "1px solid #cfdbe6" }}>
                                    {draftCover ? <img src={mediaThumbUrl(draftCover) || ""} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : null}
                                  </Box>
                                  <Button size="small" component="label" variant="outlined" disabled={busyId === t.id}>Из файла<input hidden type="file" accept="image/*" onChange={(e) => { const f = e.target.files?.[0]; if (f) void uploadCover(t.id, f); e.currentTarget.value = ""; }} /></Button>
                                  <Button size="small" variant="outlined" onClick={() => void loadAlbum(t.id)} disabled={albumLoading}>Из альбома</Button>
                                  {draftCover && <Button size="small" color="warning" onClick={() => setDraftCover(null)}>Убрать</Button>}
                                </Box>
                                {albumFor === t.id && (
                                  <Box sx={{ mt: 1, display: "flex", gap: 0.75, flexWrap: "wrap", maxHeight: 140, overflowY: "auto", p: 0.75, border: "1px solid #d0deea", borderRadius: 3, bgcolor: "rgba(255,255,255,0.7)" }}>
                                    {albumLoading ? <CircularProgress size={20} /> : album.length === 0 ? <Typography variant="caption" color="text.secondary">В альбоме нет фото</Typography> : album.map((m) => {
                                      const src = mediaThumbUrl(m.id);
                                      return <button key={m.id} type="button" onClick={() => setDraftCover(m.id)} style={{ padding: 0, border: draftCover === m.id ? "2px solid #1976d2" : "1px solid #ccd8e2", borderRadius: 8, background: "transparent", cursor: "pointer", overflow: "hidden" }}>{src ? <img src={src} alt="" style={{ width: 52, height: 52, objectFit: "cover", display: "block" }} /> : null}</button>;
                                    })}
                                  </Box>
                                )}
                              </Box>
                              <Box>
                                <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>GPS маршрут (GPX/KML/TCX)</Typography>
                                <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
                                  <Button size="small" component="label" variant="outlined">Загрузить маршрут<input hidden type="file" accept=".gpx,.kml,.tcx,application/gpx+xml,application/vnd.google-earth.kml+xml,application/xml,text/xml" onChange={(e) => { const f = e.target.files?.[0]; if (f) void parseRouteFile(f, 'edit'); e.currentTarget.value = ""; }} /></Button>
                                  <Typography variant="caption" color="text.secondary">{draftRouteName ? `Выбран: ${draftRouteName}${draftRoutePoints ? ` (${draftRoutePoints.length} точек)` : ""} — сохранится по кнопке «Сохранить»` : "Маршрут не выбран"}</Typography>
                                  {draftRoutePoints && <Button size="small" color="warning" onClick={() => { setDraftRoutePoints(null); setDraftRouteName(""); }}>Убрать</Button>}
                                </Box>
                              </Box>
                              <WallEmojiPicker onInsert={(token) => insertEmoji('edit', token)} />
                              <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap", mt: "auto" }}>
                                <Button size="small" variant="contained" onClick={() => void saveEdit(t.id)} disabled={busyId === t.id}>Сохранить</Button>
                                <Button size="small" onClick={() => setEditId(null)}>Отмена</Button>
                              </Box>
                            </Box>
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
