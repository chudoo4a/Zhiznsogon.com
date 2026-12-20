import { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch } from "../../api/client";

export type TripDetail = {
  id: string; name: string; description?: string | null; route_format?: string; route_json?: string;
  original_route_json?: string | null; visibility?: "private" | "public"; is_owner?: boolean; owner_name?: string | null;
};
export type MediaItem = {
  id: string; file_name: string; media_type: string; thumb_url?: string | null; file_url?: string | null;
  coordinate_lat?: number | null; coordinate_lng?: number | null;
};

export function useTripDetailData(id: string | undefined) {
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
  const [bindMediaId, setBindMediaId] = useState<string | null>(null);
  const [bindBusy, setBindBusy] = useState(false);
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null);
  const [selectedMediaId, setSelectedMediaId] = useState<string | null>(null);
  const [editingName, setEditingName] = useState(false);
  const [nameDraft, setNameDraft] = useState("");
  const currentIdRef = useRef(id);
  useEffect(() => { currentIdRef.current = id; }, [id]);

  const loadData = useCallback(async (opts?: { silent?: boolean }) => {
    if (!id) return;
    const loadId = id;
    const silent = !!opts?.silent;
    if (!silent) { setLoading(true); setError(null); setLastRouteInfo(null); }
    try {
      const [t, m] = await Promise.all([
        apiFetch<{ trip: TripDetail }>(`/trips/${loadId}`),
        apiFetch<{ media: MediaItem[] }>(`/trips/${loadId}/media`),
      ]);
      if (currentIdRef.current !== loadId) return;
      setTrip(t.trip); setMedia(m.media || []);
    } catch (e) {
      if (currentIdRef.current !== loadId) return;
      const msg = e instanceof Error ? e.message : "Ошибка загрузки";
      if (!silent) setError(msg); else setActionError(msg);
    } finally {
      if (!silent && currentIdRef.current === loadId) setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadData();
    const onFocus = () => { void loadData({ silent: true }); };
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [loadData]);

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files || []);
    if (files.length === 0 || !id) return;
    setUploadError(null); setActionError(null);
    const maxSize = 25 * 1024 * 1024;
    const allowed = files.filter((f) => f.size <= maxSize && (f.type.startsWith("image/") || f.type.startsWith("video/")));
    const skipped = files.length - allowed.length;
    if (allowed.length === 0) { setUploadError("Нет подходящих файлов (проверка: тип image/video, максимум 25 МБ каждый)"); e.target.value = ""; return; }
    setUploading(true);
    const errors: string[] = [];
    try {
      for (const file of allowed) {
        try {
          const form = new FormData(); form.append("file", file); form.append("trip_id", id);
          await apiFetch("/media/upload", { method: "POST", body: form });
        } catch (err) { errors.push(`${file.name}: ${err instanceof Error ? err.message : "ошибка загрузки"}`); }
      }
      await loadData({ silent: true });
      if (errors.length > 0) setUploadError(`Загружено ${allowed.length - errors.length} из ${allowed.length}${skipped > 0 ? `, пропущено ${skipped}` : ""}. Ошибки: ${errors.slice(0, 3).join("; ")}${errors.length > 3 ? "…" : ""}`);
      else if (skipped > 0) setUploadError(`Загружено ${allowed.length}. Пропущено ${skipped} файл(ов) (тип/размер).`);
    } finally { setUploading(false); e.target.value = ""; }
  }

  async function onUploadRoute(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !id) return;
    setRouteError(null); setActionError(null); setUploadingRoute(true);
    try {
      const form = new FormData(); form.append("file", file);
      const parsed = await apiFetch<{ format: string; points: Array<{ lat: number; lng: number }>; count: number; total_distance_km?: number; }>("/routes/parse", { method: "POST", body: form });
      await apiFetch(`/trips/${id}`, { method: "PUT", body: JSON.stringify({ route_points: parsed.points, route_format: parsed.format }) });
      setLastRouteInfo({ count: parsed.count, distanceKm: typeof parsed.total_distance_km === "number" ? parsed.total_distance_km : 0, format: parsed.format });
      await loadData({ silent: true });
    } catch (err) { setRouteError(err instanceof Error ? err.message : "Ошибка загрузки маршрута"); }
    finally { setUploadingRoute(false); e.target.value = ""; }
  }

  async function onPickMap(lat: number, lng: number) {
    if (!bindMediaId) return;
    setBindBusy(true); setActionError(null);
    try {
      await apiFetch(`/media/${bindMediaId}`, { method: "PATCH", body: JSON.stringify({ lat, lng }) });
      setBindMediaId(null); await loadData({ silent: true });
    } catch (err) { setActionError(err instanceof Error ? err.message : "Не удалось привязать координаты"); }
    finally { setBindBusy(false); }
  }

  async function onUnbind(mediaId: string) {
    setActionError(null);
    try {
      await apiFetch(`/media/${mediaId}`, { method: "PATCH", body: JSON.stringify({ clear_coordinates: true }) });
      await loadData({ silent: true });
    } catch (err) { setActionError(err instanceof Error ? err.message : "Не удалось отвязать"); }
  }

  async function onDeleteMedia(mediaId: string) {
    setActionError(null);
    try {
      await apiFetch(`/media/${mediaId}`, { method: "DELETE" });
      if (bindMediaId === mediaId) setBindMediaId(null);
      setPendingDeleteId(null);
      await loadData({ silent: true });
    } catch (err) { setActionError(err instanceof Error ? err.message : "Не удалось удалить фото"); }
  }

  async function saveTripName() {
    if (!id || !trip) return;
    const newName = nameDraft.trim();
    if (!newName) { setEditingName(false); setNameDraft(trip.name); return; }
    if (newName === trip.name) { setEditingName(false); return; }
    try {
      const res = await apiFetch<{ trip: TripDetail }>(`/trips/${id}`, { method: "PUT", body: JSON.stringify({ name: newName }) });
      setTrip(res.trip); setEditingName(false);
    } catch (err) { setActionError(err instanceof Error ? err.message : "Ошибка сохранения названия"); setEditingName(false); setNameDraft(trip.name); }
  }

  async function toggleVisibility() {
    if (!id || !trip) return;
    const next = trip.visibility === "public" ? "private" : "public";
    try {
      await apiFetch(`/trips/${id}`, { method: "PUT", body: JSON.stringify({ visibility: next }) });
      await loadData({ silent: true });
    } catch (err) { setActionError(err instanceof Error ? err.message : "Не удалось изменить доступ"); }
  }

  return {
    trip, setTrip, media, error, actionError, setActionError, loading,
    uploading, uploadError, uploadingRoute, routeError, lastRouteInfo, setLastRouteInfo,
    bindMediaId, setBindMediaId, bindBusy, pendingDeleteId, setPendingDeleteId, selectedMediaId, setSelectedMediaId,
    editingName, setEditingName, nameDraft, setNameDraft,
    loadData, onUpload, onUploadRoute, onPickMap, onUnbind, onDeleteMedia, saveTripName, toggleVisibility,
  };
}
