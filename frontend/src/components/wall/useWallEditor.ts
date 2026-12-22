import { useRef, useState } from "react";
import { apiFetch, getApiBase, getAuthToken } from "../../api/client";

type Trip = { id: string; name: string; description?: string | null; cover_media_id?: string | null; wall_opacity?: number | null; wall_bg?: string | null; wall_order?: number | null; updated_at?: string | null };
type MediaItem = { id: string; thumb_url?: string | null; file_url?: string | null; media_type: string; file_name: string };
type Rect = { x: number; y: number; w: number; h: number };

export function useWallEditor(opts: {
  trips: Trip[];
  setTrips: React.Dispatch<React.SetStateAction<Trip[]>>;
  load: () => Promise<void>;
  layoutRef: React.MutableRefObject<Record<string, Rect>>;
  canvasRef: React.RefObject<HTMLDivElement | null>;
  setLayout: React.Dispatch<React.SetStateAction<Record<string, Rect>>>;
  setError: (v: string | null) => void;
}) {
  const { trips, setTrips, load, layoutRef, canvasRef, setLayout, setError } = opts;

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

  const rectsOverlap = (a: Rect, b: Rect) => !(a.x + a.w + 8 <= b.x || b.x + b.w + 8 <= a.x || a.y + a.h + 8 <= b.y || b.y + b.h + 8 <= a.y);

  const findBottomPlacement = (w: number, h: number) => {
    const rects = Object.values(layoutRef.current);
    const y = rects.length ? Math.max(...rects.map(r => r.y + r.h)) + 24 : 24;
    let x = 24;
    const candidate = { x, y, w, h };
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

  const saveEdit = async (tripId: string) => {
    const original = trips.find((x) => x.id === tripId);
    setBusyId(tripId);
    try {
      // Split writes: trip content -> /trips, wall presentation -> /wall/items (canonical wall path)
      const tripBody: any = { name: draftName.trim() || undefined, description: draftDesc };
      if (draftRoutePoints) { tripBody.route_points = draftRoutePoints; tripBody.route_format = draftRouteFormat || "gpx"; }
      if (original?.updated_at) tripBody.expected_updated_at = original.updated_at;

      const wallBody: any = { wall_opacity: draftOpacity, wall_bg: draftBg };
      if (original?.updated_at) wallBody.expected_updated_at = original.updated_at;
      const origCover = original?.cover_media_id || null;
      if (draftCover !== origCover) { if (draftCover) wallBody.cover_media_id = draftCover; else wallBody.clear_cover = true; }

      const hasTripChanges = (tripBody.name !== undefined && tripBody.name !== original?.name)
        || (tripBody.description !== (original?.description || ""))
        || !!draftRoutePoints;
      const hasWallChanges = (wallBody.wall_opacity !== (original?.wall_opacity ?? 1))
        || ((wallBody.wall_bg || "page") !== (original?.wall_bg || "page"))
        || (draftCover !== origCover);

      if (hasTripChanges) {
        await apiFetch(`/trips/${tripId}`, { method: "PUT", body: JSON.stringify(tripBody) });
      }
      if (hasWallChanges) {
        // If trip update happened, version changed; reload-safe by omitting stale expected_updated_at on second call.
        const wallPayload = { ...wallBody };
        if (hasTripChanges) delete wallPayload.expected_updated_at;
        await apiFetch(`/wall/items/${tripId}`, { method: "PUT", body: JSON.stringify(wallPayload) });
      }

      setTrips(prev => prev.map(t => t.id === tripId ? { ...t, name: tripBody.name || t.name, description: tripBody.description, wall_opacity: wallBody.wall_opacity, wall_bg: wallBody.wall_bg, cover_media_id: wallBody.clear_cover ? null : (wallBody.cover_media_id ?? t.cover_media_id) } : t));
      setEditId(null);
      setDraftRoutePoints(null); setDraftRouteName(""); setDraftRouteFormat("gpx");
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Ошибка сохранения"); }
    finally { setBusyId(null); }
  };

  const createTrip = async () => {
    if (!newName.trim()) return; setCreating(true);
    try {
      const created = await apiFetch<{ trip: Trip }>("/trips", { method: "POST", body: JSON.stringify({ name: newName.trim(), description: newDesc, route_points: newRoutePoints || [], route_format: newRouteFormat || "gpx" }) });
      const trip = (created as any).trip as Trip;
      const target = findBottomPlacement(360, 320);
      const patch: any = { wall_x: target.x, wall_y: target.y, wall_w: target.w, wall_h: target.h, wall_order: (trips.length + 1), wall_opacity: newOpacity, wall_bg: newBg };
      if (newCover) patch.cover_media_id = newCover;
      try { await apiFetch(`/wall/items/${trip.id}`, { method: "PUT", body: JSON.stringify(patch) }); }
      catch (e) { setError(e instanceof Error ? `Поездка создана, но часть настроек стены не сохранилась: ${e.message}` : "Поездка создана, но часть настроек стены не сохранилась"); }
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

  const openEdit = (t: any) => {
    setEditId(t.id); setDraftName(t.name); setDraftDesc(t.description || ""); setDraftOpacity(typeof t.wall_opacity === 'number' ? t.wall_opacity : 1); setDraftCover(t.cover_media_id || null); setDraftBg(t.wall_bg || "page");
    setDraftRoutePoints(null); setDraftRouteName(""); setDraftRouteFormat("gpx");
    setAlbumFor(null); setAlbum([]);
  };

  return {
    busyId, setBusyId, creating, createOpen, setCreateOpen,
    newName, setNewName, newDesc, setNewDesc, newOpacity, setNewOpacity, newBg, setNewBg, newCover, setNewCover,
    newRoutePoints, setNewRoutePoints, newRouteName, setNewRouteName, newRouteFormat,
    droppingId, setDroppingId,
    editId, setEditId, draftName, setDraftName, draftDesc, setDraftDesc, draftOpacity, setDraftOpacity, draftCover, setDraftCover, draftBg, setDraftBg,
    draftRoutePoints, setDraftRoutePoints, draftRouteName, setDraftRouteName, draftRouteFormat,
    descInputRef, newDescInputRef, album, albumLoading, albumFor,
    insertEmoji, saveEdit, createTrip, loadAlbum, uploadCover, uploadCoverForNew, parseRouteFile, openEdit,
  };
}
