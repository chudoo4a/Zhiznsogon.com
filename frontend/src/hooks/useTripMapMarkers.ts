import { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch } from "../api/client";
import { appLog } from "../utils/logger";
import { buildMigrationPayload, normalizeServerMarker as normalizeServerMarkerUtil, shouldSkipMigration, type MapMarkerItem } from "../utils/tripMapMarkers";

export type { MapMarkerItem } from "../utils/tripMapMarkers";

export function useTripMapMarkers(opts: {
  tripId: string | undefined;
  isOwner: boolean;
  setActionError: (msg: string | null) => void;
  loadTripData: () => Promise<void>;
}) {
  const { tripId, isOwner, setActionError, loadTripData } = opts;
  const [notes, setNotes] = useState<MapMarkerItem[]>([]);
  const notesRef = useRef(notes);
  useEffect(() => { notesRef.current = notes; }, [notes]);

  const notesStorageKey = tripId ? `trip-notes:${tripId}` : null;
  const normalizeServerMarker = normalizeServerMarkerUtil;

  const loadMapMarkers = useCallback(async (): Promise<MapMarkerItem[]> => {
    if (!tripId) return [];
    try {
      const r = await apiFetch<{ markers: any[] }>(`/trips/${tripId}/map-markers`);
      const items = (r.markers || []).map(normalizeServerMarker);
      notesRef.current = items;
      setNotes(items);
      return items;
    } catch (_err) {
      if (notesStorageKey) {
        try {
          const raw = localStorage.getItem(notesStorageKey);
          const parsed = raw ? JSON.parse(raw) : [];
          notesRef.current = parsed;
          setNotes(parsed);
          return parsed;
        } catch { /* ignore */ }
      }
      return [];
    }
  }, [tripId, notesStorageKey]);

  const markersMigrationRef = useRef<string | null>(null);

  const migrateLocalNotesIfNeeded = useCallback(async (_serverMarkers: MapMarkerItem[]) => {
    if (!tripId || !notesStorageKey || !isOwner) return;
    const doneKey = `trip-notes-migrated:${tripId}`;
    const mapKey = `trip-notes-migration-map:${tripId}`;
    if (markersMigrationRef.current === tripId) return;
    markersMigrationRef.current = tripId;

    let local: any[] = [];
    try {
      const raw = localStorage.getItem(notesStorageKey);
      local = raw ? JSON.parse(raw) : [];
    } catch { local = []; }
    if (shouldSkipMigration({ doneFlag: localStorage.getItem(doneKey), hasLocal: Array.isArray(local) && local.length > 0 })) {
      if (!Array.isArray(local) || local.length === 0) {
        try { localStorage.setItem(doneKey, "1"); } catch { /* ignore */ }
      }
      return;
    }

    let idMap: Record<string, string> = {};
    try { idMap = JSON.parse(localStorage.getItem(mapKey) || "{}") || {}; } catch { idMap = {}; }

    const remaining: any[] = [];
    let hadError = false;
    for (const n of local) {
      const localId = String(n?.id || "");
      try {
        let markerId = localId && idMap[localId] ? idMap[localId] : null;
        const plan = buildMigrationPayload(n);
        if (!markerId) {
          const created = await apiFetch<{ marker: any }>(`/trips/${tripId}/map-markers`, {
            method: "POST",
            body: JSON.stringify(plan.payload),
          });
          markerId = String(created.marker.id);
          if (localId) {
            idMap[localId] = markerId;
            try { localStorage.setItem(mapKey, JSON.stringify(idMap)); } catch { /* ignore */ }
          }
        }
        if (plan.mediaIds.length > 0) {
          await apiFetch(`/trips/${tripId}/map-markers/${encodeURIComponent(markerId)}/media`, {
            method: "POST",
            body: JSON.stringify({ media_ids: plan.mediaIds }),
          });
        }
      } catch (e) {
        hadError = true;
        remaining.push(n);
        appLog.warn("map_markers.migration_item_failed", { message: e instanceof Error ? e.message : String(e), localId });
      }
    }

    if (hadError) {
      try { localStorage.setItem(notesStorageKey, JSON.stringify(remaining)); } catch { /* ignore */ }
      setActionError("Часть локальных заметок/маркеров не удалось перенести в БД. Остальные сохранены локально и будут повторно перенесены при следующей загрузке.");
    } else {
      try { localStorage.removeItem(notesStorageKey); } catch { /* ignore */ }
      try { localStorage.removeItem(mapKey); } catch { /* ignore */ }
      try { localStorage.setItem(doneKey, "1"); } catch { /* ignore */ }
    }

    await loadMapMarkers();
    await loadTripData();
  }, [tripId, notesStorageKey, isOwner, setActionError, loadMapMarkers, loadTripData]);

  function persistNotes(next: MapMarkerItem[]) {
    notesRef.current = next as any;
    setNotes(next);
  }

  const createMarker = useCallback(async (payload: { type: "note" | "photo" | "album"; lat: number; lng: number; text?: string | null }) => {
    if (!tripId) return null;
    const r = await apiFetch<{ marker: any }>(`/trips/${tripId}/map-markers`, { method: "POST", body: JSON.stringify(payload) });
    const marker = normalizeServerMarker(r.marker);
    persistNotes([marker, ...(notesRef.current || [])]);
    return marker;
  }, [tripId]);

  const deleteMarker = useCallback(async (markerId: string) => {
    if (!tripId) return;
    await apiFetch(`/trips/${tripId}/map-markers/${encodeURIComponent(markerId)}`, { method: "DELETE" });
    persistNotes((notesRef.current || []).filter((x: any) => x.id !== markerId));
  }, [tripId]);

  const updateMarker = useCallback(async (markerId: string, body: any) => {
    if (!tripId) return null;
    const r = await apiFetch<{ marker: any }>(`/trips/${tripId}/map-markers/${encodeURIComponent(markerId)}`, { method: "PATCH", body: JSON.stringify(body) });
    const updated = normalizeServerMarker(r.marker);
    persistNotes((notesRef.current || []).map((n: any) => n.id === markerId ? { ...n, ...updated } : n));
    return updated;
  }, [tripId]);

  const attachMedia = useCallback(async (markerId: string, mediaIds: string[]) => {
    if (!tripId) return null;
    const r = await apiFetch<{ marker: any }>(`/trips/${tripId}/map-markers/${encodeURIComponent(markerId)}/media`, { method: "POST", body: JSON.stringify({ media_ids: mediaIds }) });
    const updated = normalizeServerMarker(r.marker);
    persistNotes((notesRef.current || []).map((n: any) => n.id === markerId ? { ...n, ...updated } : n));
    return updated;
  }, [tripId]);

  const reorderMarkers = useCallback(async (orderedIds: string[]) => {
    if (!tripId) return;
    await apiFetch(`/trips/${tripId}/map-markers/reorder`, { method: "POST", body: JSON.stringify({ ordered_ids: orderedIds }) });
  }, [tripId]);

  return { notes, setNotes, notesRef, loadMapMarkers, migrateLocalNotesIfNeeded, persistNotes, createMarker, deleteMarker, updateMarker, attachMedia, reorderMarkers };
}
