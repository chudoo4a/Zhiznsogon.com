import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { Box, Tab, Tabs, Typography } from "@mui/material";
import { AppButton, AppModal } from "../components/ui";
import { DEFAULT_SEGMENT_COLOR, SEGMENT_COLORS } from "../utils/routeColors";
import L from "leaflet";
import { apiFetch, getApiBase } from "../api/client";
import { appLog } from "../utils/logger";
import { buildMigrationPayload, normalizeServerMarker as normalizeServerMarkerUtil, shouldSkipMigration, type MapMarkerItem } from "../utils/tripMapMarkers";
import { snapToRoute, haversineKm } from "../utils/geo";
import { routeByRoads } from "../utils/geoSearch";
import { BaseMapLayers } from "../components/map/BaseMapLayers";
import { CompassOverlay } from "../components/map/CompassOverlay";
import { TripRating } from "../components/trip/TripRating";
import { TripChatPanel } from "../components/trip/TripChatPanel";
import { TripMediaSection } from "../components/trip/TripMediaSection";
import { TripExpensesModal } from "../components/trip/TripExpensesModal";
import { TripExpensesSection } from "../components/trip/TripExpensesSection";
import { useTripRouteEditor } from "../components/trip/useTripRouteEditor";
import { useTripDetailData } from "../components/trip/useTripDetailData";
import { TripRouteSettingsPanel } from "../components/trip/TripRouteSettingsPanel";
import { TripRoutePanel } from "../components/trip/TripRoutePanel";
import { TripRouteExpandedModal } from "../components/trip/TripRouteExpandedModal";

import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";
delete (L.Icon.Default.prototype as unknown as { _getIconUrl?: unknown })._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});

type TripDetail = {
  id: string;
  name: string;
  description?: string | null;
  route_format?: string;
  route_json?: string;
  original_route_json?: string | null;
  visibility?: "private" | "public";
  is_owner?: boolean;
  owner_name?: string | null;
};

type MediaItem = {
  id: string;
  file_name: string;
  media_type: string;
  thumb_url?: string | null;
  file_url?: string | null;
  coordinate_lat?: number | null;
  coordinate_lng?: number | null;
};

type RoutePoint = { lat: number; lng: number; elevation?: number | null; time?: string | null; label?: string | null; manual?: boolean };



export default function TripDetailPage() {
  const { id } = useParams<{ id: string }>();
  const location = useLocation();
  const navState = (location.state as { from?: string; wallView?: "board" | "list" | "grid" } | null) || null;
  const from = navState?.from;
  const backTo = from === "/" ? "/" : from === "/wall" ? "/wall" : "/my";
  const backLabel = backTo === "/" ? "← На стартовую" : backTo === "/wall" ? "← К стене" : "← К списку";
  const backState = from === "/wall" && navState?.wallView ? { wallView: navState.wallView } : undefined;

  const d = useTripDetailData(id);
  const { trip, media, error, actionError, setActionError, loading, uploading, uploadError, uploadingRoute, routeError, lastRouteInfo, setLastRouteInfo,
    bindMediaId, setBindMediaId, bindBusy, pendingDeleteId, setPendingDeleteId, selectedMediaId, setSelectedMediaId,
    editingName, setEditingName, nameDraft, setNameDraft,
    loadData, onUpload, onUploadRoute, onPickMap, onUnbind, onDeleteMedia, saveTripName, toggleVisibility } = d;

  const [showRoutePoints, setShowRoutePoints] = useState(false);
  const [selectedMainIdxs, setSelectedMainIdxs] = useState<number[]>([]);
  type RouteSegment = {id:string;color:string;pointIdxs:number[];comment?:string};
  const [routeSegments, setRouteSegments] = useState<RouteSegment[]>([]);
  const drawnPointsRef = useRef<any[]>([]);
  const [activeSegmentId, setActiveSegmentId] = useState<string | null>(null);
  const [infoTab, setInfoTab] = useState<"description" | "album" | "notes" | "calculator">("album");
  const [expensesOpen, setExpensesOpen] = useState(false);
  const [expensesRefreshKey, setExpensesRefreshKey] = useState(0);
  const [activeCalculatorPointId, setActiveCalculatorPointId] = useState<string | null>(null);
  const [focusedCalculatorPointId, setFocusedCalculatorPointId] = useState<string | null>(null);
  const [focusedToolMarkerNonce, setFocusedToolMarkerNonce] = useState(0);
  const [calculatorPoints, setCalculatorPoints] = useState<Array<{ id: string; lat: number; lng: number; name?: string | null; expenses_count?: number; total_amount?: number; currency?: string; expenses_preview?: Array<{ id: string; title: string; amount: number; currency: string }> }>>([]);
  const [droppedTool, setDroppedTool] = useState<{ tool: "calculator" | "photo" | "album" | "note"; lat: number; lng: number } | null>(null);
  const [noteDraft, setNoteDraft] = useState("");
  const [notes, setNotes] = useState<MapMarkerItem[]>([]);
  const notesRef = useRef(notes);
  useEffect(() => { notesRef.current = notes; }, [notes]);
  const [savingNote, setSavingNote] = useState(false);
  const [markerBusy, setMarkerBusy] = useState(false);
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [dragNoteId, setDragNoteId] = useState<string | null>(null);
  const [pickerSelectedIds, setPickerSelectedIds] = useState<string[]>([]);
  const [photoMarkerPickId, setPhotoMarkerPickId] = useState<string | null>(null);
  const [photoViewer, setPhotoViewer] = useState<{ url: string; name?: string | null } | null>(null);
  const [photoZoom, setPhotoZoom] = useState(1);
  const [albumPreviewMarkerId, setAlbumPreviewMarkerId] = useState<string | null>(null);

  function openInfoTab(tab: "description" | "album" | "notes" | "calculator") {
    setInfoTab(tab);
    requestAnimationFrame(() => {
      document.getElementById("trip-info-tabs")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  const notesStorageKey = id ? `trip-notes:${id}` : null;

  const normalizeServerMarker = normalizeServerMarkerUtil;

  async function loadMapMarkers(): Promise<MapMarkerItem[]> {
    if (!id) return [];
    try {
      const r = await apiFetch<{ markers: any[] }>(`/trips/${id}/map-markers`);
      const items = (r.markers || []).map(normalizeServerMarker);
      notesRef.current = items;
      setNotes(items);
      return items;
    } catch (err) {
      // fallback to local cache (read-only) if backend unavailable
      if (notesStorageKey) {
        try {
          const raw = localStorage.getItem(notesStorageKey);
          const parsed = raw ? JSON.parse(raw) : [];
          notesRef.current = parsed;
          setNotes(parsed);
          return parsed;
        } catch {}
      }
      return [];
    }
  }

  const markersMigrationRef = useRef<string | null>(null);

  async function migrateLocalNotesIfNeeded(_serverMarkers: MapMarkerItem[]) {
    if (!id || !notesStorageKey || !isOwner) return;
    const doneKey = `trip-notes-migrated:${id}`;
    const mapKey = `trip-notes-migration-map:${id}`;
    if (markersMigrationRef.current === id) return;
    markersMigrationRef.current = id;

    let local: any[] = [];
    try {
      const raw = localStorage.getItem(notesStorageKey);
      local = raw ? JSON.parse(raw) : [];
    } catch { local = []; }
    if (shouldSkipMigration({ doneFlag: localStorage.getItem(doneKey), hasLocal: Array.isArray(local) && local.length > 0 })) {
      if (!Array.isArray(local) || local.length === 0) {
        try { localStorage.setItem(doneKey, "1"); } catch {}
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
          const created = await apiFetch<{ marker: any }>(`/trips/${id}/map-markers`, {
            method: "POST",
            body: JSON.stringify(plan.payload),
          });
          markerId = String(created.marker.id);
          if (localId) {
            idMap[localId] = markerId;
            try { localStorage.setItem(mapKey, JSON.stringify(idMap)); } catch {}
          }
        }

        if (plan.mediaIds.length > 0) {
          await apiFetch(`/trips/${id}/map-markers/${encodeURIComponent(markerId)}/media`, {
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
      try { localStorage.setItem(notesStorageKey, JSON.stringify(remaining)); } catch {}
      setActionError("Часть локальных заметок/маркеров не удалось перенести в БД. Остальные сохранены локально и будут повторно перенесены при следующей загрузке.");
    } else {
      try { localStorage.removeItem(notesStorageKey); } catch {}
      try { localStorage.removeItem(mapKey); } catch {}
      try { localStorage.setItem(doneKey, "1"); } catch {}
    }

    await loadMapMarkers();
    await loadData();
  }

  function persistNotes(next: MapMarkerItem[]) {
    notesRef.current = next as any;
    setNotes(next);
    // localStorage is no longer the source of truth; keep no write.
  }

  async function loadCalculatorPoints(): Promise<Array<any>> {
    if (!id) return [];
    try {
      const r = await apiFetch<{ points: Array<any> }>(`/trips/${id}/expenses/calculator-points`);
      const pts = r.points || [];
      setCalculatorPoints(pts);
      return pts;
    } catch {
      return [];
    }
  }

  async function deleteCalculatorPoint(pointId: string) {
    if (!id) return;
    if (!window.confirm("Удалить калькулятор точки с карты?")) return;
    try {
      await apiFetch(`/trips/${id}/expenses/calculator-points/${encodeURIComponent(pointId)}`, { method: "DELETE" });
      setCalculatorPoints((prev) => prev.filter((p) => p.id !== pointId));
      if (activeCalculatorPointId === pointId) {
        setActiveCalculatorPointId(null);
        setExpensesOpen(false);
      }
      setExpensesRefreshKey((k) => k + 1);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось удалить калькулятор точки");
    }
  }
  useEffect(() => { void loadCalculatorPoints(); }, [id]);


  async function handleToolDrop(tool: "calculator" | "photo" | "album" | "note", lat: number, lng: number) {
    if (tool === "calculator") {
      if (!id) return;
      try {
        const r = await apiFetch<{ point: { id: string; lat: number; lng: number; name?: string | null } }>(`/trips/${id}/expenses/calculator-points`, {
          method: "POST",
          body: JSON.stringify({ lat, lng, name: "Калькулятор точки" }),
        });
        setCalculatorPoints((prev) => [r.point, ...prev.filter((p) => p.id !== r.point.id)]);
      } catch (err) {
        setActionError(err instanceof Error ? err.message : "Не удалось создать калькулятор точки");
      }
      return;
    }
    if (tool === "note") {
      setNoteDraft("");
      setDroppedTool({ tool, lat, lng });
      return;
    }
    if (!id) return;
    try {
      const r = await apiFetch<{ marker: any }>(`/trips/${id}/map-markers`, {
        method: "POST",
        body: JSON.stringify({ type: tool, lat, lng, text: null }),
      });
      const marker = normalizeServerMarker(r.marker);
      persistNotes([marker, ...(notesRef.current || [])]);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось создать маркер");
    }
  }
  const [focusedSegmentId, setFocusedSegmentId] = useState<string | null>(null);
  const segmentColors = SEGMENT_COLORS;
  const commentTimers = useRef<Record<string, any>>({});
  useEffect(() => {
    return () => {
      for (const t of Object.values(commentTimers.current)) clearTimeout(t);
      commentTimers.current = {};
    };
  }, []);
  const [mapExpanded, setMapExpanded] = useState(false);
  const [savingRoute, setSavingRoute] = useState(false);
  const { drawnPoints, isDrawingRoute, setIsDrawingRoute, drawnDistanceKm, useRoadRouting, setUseRoadRouting, routingBusy, addPoint, updateDrawPoint, deleteDrawPoint, moveDrawPoint, replaceDrawnPoints, startDrawingRoute: startDrawingRouteHook, finishDrawingRoute: finishDrawingRouteHook, clearDrawnRoute: clearDrawnRouteHook, undoLastPoint, hasUnsavedChanges, rollbackToBaseline, saveDrawnRoute } = useTripRouteEditor({ trip, id, loadData, setActionError, setLastRouteInfo });
  const mapScreenKey = () => {
    const sw = (window.screen && window.screen.width) || window.innerWidth;
    const sh = (window.screen && window.screen.height) || window.innerHeight;
    const dpr = window.devicePixelRatio || 1;
    return `${sw}x${sh}@${dpr}`;
  };
  const clampMapBox = (box: { w: number; h: number }) => {
    const def = { w: Math.min(1500, Math.floor(window.innerWidth - 460)), h: 680 };
    const w = Number.isFinite(box?.w) ? Math.max(420, Math.min(Math.round(box.w), Math.max(420, window.innerWidth - 120))) : def.w;
    const h = Number.isFinite(box?.h) ? Math.max(360, Math.min(Math.round(box.h), 1200)) : def.h;
    return { w, h };
  };
  const loadMapBox = () => {
    const def = { w: Math.min(1500, Math.floor(window.innerWidth - 460)), h: 680 };
    try {
      const key = mapScreenKey();
      const raw2 = localStorage.getItem("trip_map_box_v2");
      if (raw2) {
        const parsed2 = JSON.parse(raw2);
        const byScreen = parsed2?.byScreen && typeof parsed2.byScreen === "object" ? parsed2.byScreen : null;
        const candidate = byScreen?.[key] || parsed2?.last || null;
        if (candidate) return clampMapBox(candidate);
      }
      const raw = localStorage.getItem("trip_map_box_v1");
      if (!raw) return def;
      return clampMapBox(JSON.parse(raw));
    } catch {
      return def;
    }
  };
  const saveMapBox = (box: { w: number; h: number }) => {
    try {
      const key = mapScreenKey();
      const raw2 = localStorage.getItem("trip_map_box_v2");
      const parsed2 = raw2 ? JSON.parse(raw2) : {};
      const byScreen = parsed2?.byScreen && typeof parsed2.byScreen === "object" ? parsed2.byScreen : {};
      byScreen[key] = box;
      localStorage.setItem("trip_map_box_v2", JSON.stringify({ byScreen, last: box }));
      localStorage.setItem("trip_map_box_v1", JSON.stringify(box));
    } catch { /* ignore */ }
  };
  const [mapBox, setMapBox] = useState(loadMapBox);
  const mapBoxRef = useRef(mapBox);
  useEffect(() => { mapBoxRef.current = mapBox; }, [mapBox]);
  const dragRef = useRef<{ sx:number; sy:number; start:{w:number;h:number} } | null>(null);

  useEffect(() => {
    function onMove(e: MouseEvent) {
      const d = dragRef.current;
      if (!d) return;
      const dx = e.clientX - d.sx;
      const dy = e.clientY - d.sy;
      const next = clampMapBox({
        w: d.start.w + dx,
        h: d.start.h + dy,
      });
      mapBoxRef.current = next;
      setMapBox(next);
    }
    function onUp() {
      if (!dragRef.current) return;
      dragRef.current = null;
      saveMapBox(mapBoxRef.current);
    }
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
  }, []);

  useEffect(() => {
    let lastKey = mapScreenKey();
    const readSavedForScreen = (key: string) => {
      try {
        const raw2 = localStorage.getItem("trip_map_box_v2");
        if (!raw2) return null;
        const parsed2 = JSON.parse(raw2);
        const byScreen = parsed2?.byScreen && typeof parsed2.byScreen === "object" ? parsed2.byScreen : null;
        return byScreen?.[key] || null;
      } catch {
        return null;
      }
    };
    function handleViewportChange() {
      const nextKey = mapScreenKey();
      const screenChanged = nextKey !== lastKey;
      if (screenChanged) lastKey = nextKey;
      // Prefer user-saved layout for this screen profile; clamp only for visibility.
      // Do NOT overwrite saved layout here (clamping on a small monitor would destroy big-monitor layout).
      const saved = readSavedForScreen(nextKey);
      const base = saved || { w: Math.min(1500, Math.floor(window.innerWidth - 460)), h: 680 };
      const next = clampMapBox(base);
      if (next.w !== mapBoxRef.current.w || next.h !== mapBoxRef.current.h) {
        mapBoxRef.current = next;
        setMapBox(next);
      }
    }
    handleViewportChange();
    window.addEventListener("resize", handleViewportChange);
    return () => window.removeEventListener("resize", handleViewportChange);
  }, []);

  const isOwner = trip?.is_owner === true;

  useEffect(() => {
    if (!id) return;
    void (async () => {
      const server = await loadMapMarkers();
      await migrateLocalNotesIfNeeded(server);
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, isOwner]);

  function startDrawingRoute() {
    const basePoints = routePoints.length > 0 ? routePoints.map(p => ({...p})) : [];
    startDrawingRouteHook(basePoints);
    setBindMediaId(null);
  }
  function simplifyRouteByDistance(points: {lat:number;lng:number}[], minKm = 1) {
    if (points.length <= 2) return points;
    const result = [points[0]];
    for (let i = 1; i < points.length - 1; i++) {
      const prev = result[result.length - 1];
      const d = haversineKm(prev as any, points[i] as any);
      if (d >= minKm) result.push(points[i]);
    }
    const last = points[points.length - 1];
    const lastKept = result[result.length - 1];
    if (lastKept.lat !== last.lat || lastKept.lng !== last.lng) result.push(last);
    return result;
  }

  async function handleUpdateDrawPoint(idx: number, lat: number, lng: number) {
    const prev = drawnPointsRef.current;
    if (idx < 0 || idx >= prev.length) return;
    if (!useRoadRouting || !isDrawingRoute) {
      updateDrawPoint(idx, lat, lng);
      return;
    }

    // Road-routing drag: rebuild neighboring segments.
    const moved = { ...prev[idx], lat, lng };
    let prevAnchor = -1;
    for (let i = idx - 1; i >= 0; i--) { if (prev[i].manual) { prevAnchor = i; break; } }
    if (prevAnchor < 0 && idx > 0) prevAnchor = idx - 1;
    let nextAnchor = -1;
    for (let i = idx + 1; i < prev.length; i++) { if (prev[i].manual) { nextAnchor = i; break; } }
    if (nextAnchor < 0 && idx < prev.length - 1) nextAnchor = idx + 1;
    const prevManual = prevAnchor;
    const nextManual = nextAnchor;

    try {
      const leftPtsRaw = prevManual >= 0 ? await routeByRoads(prev[prevManual], moved) : [moved];
      const rightPtsRaw = nextManual >= 0 ? await routeByRoads(moved, prev[nextManual]) : [moved];
      const leftSimplified = (prevManual >= 0 && leftPtsRaw.length > 2) ? simplifyRouteByDistance(leftPtsRaw as any, 1) : leftPtsRaw;
      const rightSimplified = (nextManual >= 0 && rightPtsRaw.length > 2) ? simplifyRouteByDistance(rightPtsRaw as any, 1) : rightPtsRaw;

      const leftSeg = prevManual >= 0
        ? leftSimplified.slice(1).map((p: any, i: number, arr: any[]) => ({ lat: Number(p.lat), lng: Number(p.lng), elevation: p.elevation ?? null, time: p.time ?? null, manual: i === arr.length - 1, label: i === arr.length - 1 ? (prev[idx].label ?? null) : null }))
        : [{ ...moved, label: prev[idx].label ?? null }];
      // ensure moved point keeps its identity
      if (leftSeg.length > 0) { leftSeg[leftSeg.length - 1].manual = !!prev[idx].manual; leftSeg[leftSeg.length - 1].label = prev[idx].label ?? null; leftSeg[leftSeg.length - 1].lat = lat; leftSeg[leftSeg.length - 1].lng = lng; }

      const rightSeg = nextManual >= 0
        ? rightSimplified.slice(1).map((p: any, i: number, arr: any[]) => ({ lat: Number(p.lat), lng: Number(p.lng), elevation: p.elevation ?? null, time: p.time ?? null, manual: i === arr.length - 1, label: i === arr.length - 1 ? (prev[nextManual].label ?? null) : null }))
        : [];

      let rebuilt: any[];
      if (prevManual >= 0 && nextManual >= 0) {
        rebuilt = [...prev.slice(0, prevManual + 1), ...leftSeg, ...rightSeg, ...prev.slice(nextManual + 1)];
      } else if (prevManual >= 0) {
        rebuilt = [...prev.slice(0, prevManual + 1), ...leftSeg];
      } else if (nextManual >= 0) {
        rebuilt = [ { ...moved, label: prev[idx].label ?? null, manual: !!prev[idx].manual }, ...rightSeg, ...prev.slice(nextManual + 1) ];
      } else {
        rebuilt = prev.map((p, i) => i === idx ? ({ ...p, lat, lng }) : p);
      }
      if (rebuilt.length < 1) rebuilt = prev.map((p, i) => i === idx ? ({ ...p, lat, lng }) : p);

      // Remap segment indices by nearest coordinate in rebuilt route.
      const remapIndex = (oldIdx: number) => {
        const src = prev[oldIdx];
        if (!src) return oldIdx;
        let best = 0;
        let bestD = Infinity;
        for (let i = 0; i < rebuilt.length; i++) {
          const d = (rebuilt[i].lat - src.lat) ** 2 + (rebuilt[i].lng - src.lng) ** 2;
          if (d < bestD) { bestD = d; best = i; }
        }
        // for the dragged point itself, force to its new position
        if (oldIdx === idx) return best;
        return best;
      };

      replaceDrawnPoints(rebuilt);
      setRouteSegments((segs) => segs.map((seg) => ({
        ...seg,
        pointIdxs: Array.from(new Set(seg.pointIdxs.map(remapIndex))).sort((a,b)=>a-b),
      })));
    } catch {
      // Fallback: simple move
      updateDrawPoint(idx, lat, lng);
      setActionError("Не удалось проложить по дорогам, точка перенесена по прямой.");
    }
  }

  async function finishDrawingRoute() {
    if (savingRoute) return;
    if (hasUnsavedChanges()) {
      const shouldSave = window.confirm(drawnPoints.length === 0 ? "Маршрут пустой. Сохранить пустой маршрут?" : "Сохранить изменения маршрута?");
      if (shouldSave) {
        setSavingRoute(true);
        try {
          const saved = await saveDrawnRoute();
          if (saved) {
            setSelectedMainIdxs([]);
            finishDrawingRouteHook();
          }
        } finally {
          setSavingRoute(false);
        }
        return;
      }
      rollbackToBaseline();
      setSelectedMainIdxs([]);
      setLastRouteInfo(null);
      finishDrawingRouteHook();
      return;
    }
    finishDrawingRouteHook();
    setSelectedMainIdxs([]);
  }
  function clearDrawnRoute() { clearDrawnRouteHook(); setSelectedMainIdxs([]); }
  function undoLastDrawnPoint() { undoLastPoint(); }
  const segmentsLoadedRef = useRef(false);
  useEffect(() => {
    if (!id) return;
    segmentsLoadedRef.current = false;
    (async () => {
      try {
        const r = await apiFetch<{segments: RouteSegment[]}>(`/trips/${id}/segments`);
        const list = Array.isArray(r.segments) ? r.segments.filter((x:any) => x && Array.isArray(x.point_idxs)) : [];
        setRouteSegments(list.map((x:any) => ({ id: String(x.id), color: x.color || DEFAULT_SEGMENT_COLOR, pointIdxs: (x.point_idxs||[]).map((n:any)=>Number(n)).filter((n:number)=>Number.isFinite(n)), comment: x.comment || '' })));
        // migrate localStorage once if server empty
        if (list.length === 0) {
          try {
            const raw = localStorage.getItem(`trip_route_segments:${id}`);
            if (raw) {
              const parsed = JSON.parse(raw);
              if (Array.isArray(parsed) && parsed.length > 0) {
                for (const seg of parsed.filter((x:any)=>x && Array.isArray(x.pointIdxs))) {
                  try {
                    const created = await apiFetch<{segment: any}>(`/trips/${id}/segments`, { method:'POST', body: JSON.stringify({ point_idxs: seg.pointIdxs, color: seg.color, comment: seg.comment || '' }) });
                    if (created?.segment?.id) {
                      setRouteSegments((prev) => {
                        const exists = prev.some(p => p.id === created.segment.id);
                        const mapped = { id: String(created.segment.id), color: created.segment.color || seg.color || DEFAULT_SEGMENT_COLOR, pointIdxs: (created.segment.point_idxs||seg.pointIdxs||[]).map((n:any)=>Number(n)), comment: created.segment.comment || '' };
                        return exists ? prev : [...prev, mapped];
                      });
                    }
                  } catch {}
                }
                localStorage.removeItem(`trip_route_segments:${id}`);
              }
            }
          } catch {}
        }
      } catch {
        // fallback to localStorage
        try {
          const raw = localStorage.getItem(`trip_route_segments:${id}`);
          if (raw) {
            const parsed = JSON.parse(raw);
            if (Array.isArray(parsed)) setRouteSegments(parsed.filter((x:any) => x && Array.isArray(x.pointIdxs)).map((x:any)=>({id:String(x.id), color:x.color||DEFAULT_SEGMENT_COLOR, pointIdxs:(x.pointIdxs||[]).map((n:any)=>Number(n)), comment:x.comment||''})));
          }
        } catch {}
      } finally {
        segmentsLoadedRef.current = true;
      }
    })();
  }, [id]);

  function toggleMainPointSelection(idx: number) {
    setSelectedMainIdxs((prev) => prev.includes(idx) ? prev.filter(x => x !== idx) : [...prev, idx]);
  }
  async function createRouteSegment() {
    const pts = selectedMainIdxs.slice().sort((a,b)=>a-b);
    if (pts.length < 2 || !id) return;
    const color = segmentColors[routeSegments.length % segmentColors.length];
    try {
      const r = await apiFetch<{segment:any}>(`/trips/${id}/segments`, { method:'POST', body: JSON.stringify({ point_idxs: pts, color, comment: '' }) });
      const seg = r.segment;
      const mapped = { id: String(seg.id), color: seg.color || color, pointIdxs: (seg.point_idxs||pts).map((n:any)=>Number(n)), comment: seg.comment || '' };
      setRouteSegments((prev) => [...prev, mapped]);
      setSelectedMainIdxs([]);
      setActiveSegmentId(mapped.id);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Не удалось создать отрезок');
    }
  }
  async function deleteRouteSegment(segId: string) {
    if (!id) return;
    const prev = routeSegments;
    setRouteSegments((p) => p.filter(s => s.id !== segId));
    setActiveSegmentId((cur) => cur === segId ? null : cur);
    try {
      await apiFetch(`/trips/${id}/segments/${segId}`, { method:'DELETE' });
    } catch (e) {
      setRouteSegments(prev);
      setActionError(e instanceof Error ? e.message : 'Не удалось удалить отрезок');
    }
  }
  function updateRouteSegmentComment(segId: string, comment: string) {
    setRouteSegments((prev) => prev.map(s => s.id === segId ? { ...s, comment } : s));
    if (!id) return;
    const timers = commentTimers.current;
    if (timers[segId]) clearTimeout(timers[segId]);
    timers[segId] = setTimeout(async () => {
      try {
        await apiFetch(`/trips/${id}/segments/${segId}`, { method:'PATCH', body: JSON.stringify({ comment }) });
      } catch (e) {
        appLog.warn('trip.segment.comment_save_failed', { segmentId: segId, message: e instanceof Error ? e.message : String(e) });
      }
    }, 500);
  }

  const routePoints = useMemo<RoutePoint[]>(() => {
    if (!trip?.route_json) return [];
    try {
      const parsed = JSON.parse(trip.route_json);
      if (!Array.isArray(parsed)) return [];
      return parsed
        .map((p: any) => ({
          lat: Number(p.lat),
          lng: Number(p.lng),
          elevation: p.elevation ?? null,
          time: p.time ?? null,
          label: p.label ?? null,
          manual: !!p.manual,
        }))
        .filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lng));
    } catch {
      return [];
    }
  }, [trip?.route_json]);

  const downsampledRoutePoints = useMemo<RoutePoint[]>(() => {
    if (isDrawingRoute || !showRoutePoints || routePoints.length === 0) return [];
    const result: RoutePoint[] = [routePoints[0]];
    for (let i = 1; i < routePoints.length; i++) {
      const d = haversineKm(result[result.length - 1], routePoints[i]);
      if (d >= 1.0) {
        result.push(routePoints[i]);
      }
    }
    const last = routePoints[routePoints.length - 1];
    const lastKept = result[result.length - 1];
    if (lastKept.lat !== last.lat || lastKept.lng !== last.lng) {
      result.push(last);
    }
    return result;
  }, [routePoints, isDrawingRoute, showRoutePoints]);


  useEffect(() => { drawnPointsRef.current = drawnPoints; }, [drawnPoints]);

  const routeInfoDisplay = useMemo(() => {
    if (lastRouteInfo) return lastRouteInfo;
    if (routePoints.length === 0) return null;
    let dist = 0;
    for (let i = 1; i < routePoints.length; i++) {
      dist += haversineKm(routePoints[i - 1], routePoints[i]);
    }
    return { count: routePoints.length, distanceKm: dist, format: trip?.route_format || "—" };
  }, [lastRouteInfo, routePoints, trip?.route_format]);

  const segmentInfos = useMemo(() => {
    const src = drawnPoints.length > 0 ? drawnPoints : routePoints;
    if (routeSegments.length === 0 || src.length < 2) return [] as Array<{id:string; idx:number; color:string; distanceKm:number; gapBeforeKm:number | null; pointCount:number; comment?:string}>;
    const ordered = routeSegments.map((seg, idx) => {
      const valid = seg.pointIdxs.filter((i) => i >= 0 && i < src.length).sort((a,b)=>a-b);
      const start = valid.length ? valid[0] : -1;
      const end = valid.length ? valid[valid.length - 1] : -1;
      return { seg, idx, valid, start, end };
    }).sort((a,b) => a.start - b.start);
    return ordered.map((o, i) => {
      let distanceKm = 0;
      if (o.start >= 0 && o.end > o.start) {
        for (let k = o.start + 1; k <= o.end; k++) distanceKm += haversineKm(src[k - 1], src[k]);
      }
      let gapBeforeKm: number | null = null;
      if (i > 0) {
        const prev = ordered[i - 1];
        if (prev.end >= 0 && o.start > prev.end) {
          let gap = 0;
          for (let k = prev.end + 1; k <= o.start; k++) gap += haversineKm(src[k - 1], src[k]);
          gapBeforeKm = gap;
        } else if (prev.end >= 0 && o.start >= 0) {
          gapBeforeKm = 0;
        }
      }
      return { id: o.seg.id, idx: o.idx, color: o.seg.color, distanceKm, gapBeforeKm, pointCount: o.valid.length, comment: o.seg.comment };
    });
  }, [routeSegments, drawnPoints, routePoints]);

  const photoMarkerMediaIds = useMemo(() => {
    const ids = new Set<string>();
    for (const n of notes as any[]) {
      if (n.kind === "photo" && n.mediaId) ids.add(n.mediaId);
      if (n.kind === "album" && Array.isArray(n.mediaIds)) n.mediaIds.forEach((id: string) => ids.add(id));
    }
    return ids;
  }, [notes]);
  const mediaWithCoords = useMemo(
    () =>
      media.filter(
        (m) =>
          m.coordinate_lat != null &&
          m.coordinate_lng != null &&
          Number.isFinite(Number(m.coordinate_lat)) &&
          Number.isFinite(Number(m.coordinate_lng)) &&
          !photoMarkerMediaIds.has(m.id)
      ),
    [media, photoMarkerMediaIds]
  );

  const center: [number, number] = useMemo(() => {
    if (routePoints.length > 0) return [routePoints[0].lat, routePoints[0].lng];
    if (mediaWithCoords.length > 0)
      return [Number(mediaWithCoords[0].coordinate_lat), Number(mediaWithCoords[0].coordinate_lng)];
    return [55.7558, 37.6173];
  }, [routePoints, mediaWithCoords]);
  const mapZoom = routePoints.length > 0 || mediaWithCoords.length > 0 ? 10 : 5;

  if (loading) {
    return (
      <Box>
        <Box sx={{ mb: 1 }}>
          <AppButton component={Link} to={backTo} state={backState} variant="contained" size="small">{backLabel}</AppButton>
        </Box>
        <Typography>Загрузка...</Typography>
      </Box>
    );
  }
  if (error || !trip) {
    return (
      <Box>
        <Box sx={{ mb: 1 }}>
          <AppButton component={Link} to={backTo} state={backState} variant="contained" size="small">{backLabel}</AppButton>
        </Box>
        <Typography color="error" sx={{ mb: 1 }}>{error || "Поездка не найдена."}</Typography>
        <AppButton variant="outlined" onClick={() => void loadData()}>
          Повторить
        </AppButton>
      </Box>
    );
  }

  const base = getApiBase();

  return (
    <Box data-ui-module="Trip: страница поездки" data-ui-note="Корневой контейнер страницы поездки">
      <Box data-ui-module="Trip: заголовок и рейтинг" data-ui-note="Кнопка назад, название, рейтинг" sx={{ display: "flex", alignItems: "center", gap: 1.5, flexWrap: "wrap", mb: 0.75, width: { xs: "100%", md: `${Math.round(mapBox.w)}px` }, maxWidth: "100%" }}>
        <AppButton component={Link} to={backTo} state={backState} variant="contained" size="small" sx={{ flexShrink: 0 }}>{backLabel}</AppButton>
        {editingName && isOwner ? (
          <input
            autoFocus
            value={nameDraft}
            onChange={(e) => setNameDraft(e.target.value)}
            onBlur={() => void saveTripName()}
            onKeyDown={(e) => {
              if (e.key === "Enter") void saveTripName();
              if (e.key === "Escape") { setEditingName(false); setNameDraft(trip.name); }
            }}
            style={{ fontSize: "1.5em", fontWeight: 600, padding: 4, width: "100%", maxWidth: 500 }}
          />
        ) : (
          <Typography
            variant="h4"
            component="h2"
            onDoubleClick={() => { if (isOwner) { setNameDraft(trip.name); setEditingName(true); } }}
            sx={{ cursor: isOwner ? "text" : "default", mb: 0 }}
            title={isOwner ? "Двойной клик для редактирования" : undefined}
          >
            {trip.name}
          </Typography>
        )}
        {id && <TripRating tripId={id} onError={(msg) => setActionError(msg)} sx={{ mb: 0 }} />}
      </Box>
      {!isOwner && trip.owner_name && <Typography color="text.secondary">Автор: {trip.owner_name}</Typography>}
      {bindMediaId && (
        <Typography sx={{ color: "#6a1b9a", fontWeight: 600, mt: 1 }}>
          Режим привязки: кликните по карте, чтобы поставить точку для выбранного фото.{" "}
          <AppButton variant="text" size="small" onClick={() => setBindMediaId(null)} disabled={bindBusy}>
            Отмена
          </AppButton>
        </Typography>
      )}
      <TripRoutePanel
        mapBox={mapBox}
        center={center}
        mapZoom={mapZoom}
        id={id}
        isOwner={isOwner}
        isDrawingRoute={isDrawingRoute}
        routePoints={routePoints}
        drawnPoints={drawnPoints}
        showRoutePoints={showRoutePoints}
        downsampledRoutePoints={downsampledRoutePoints}
        mediaWithCoords={mediaWithCoords}
        base={base}
        bindMediaId={bindMediaId}
        drawnDistanceKm={drawnDistanceKm}
        useRoadRouting={useRoadRouting}
        routingBusy={routingBusy}
        onPickMap={onPickMap}
        onAddDrawPoint={(lat, lng, label) => { void addPoint(lat, lng, label ?? null); }}
        onUpdateDrawPoint={(i, lat, lng) => { void handleUpdateDrawPoint(i, lat, lng); }}
        onDeleteDrawPoint={(idx) => deleteDrawPoint(idx)}
        onMoveDrawPoint={(idx, dir) => moveDrawPoint(idx, dir)}
        onUnbind={onUnbind}
        setActionError={setActionError}
        loadData={loadData}
        startDrawingRoute={startDrawingRoute}
        finishDrawingRoute={finishDrawingRoute}
        clearDrawnRoute={clearDrawnRoute}
        undoLastDrawnPoint={undoLastDrawnPoint}
        setMapExpanded={setMapExpanded}
        startResize={(e) => { e.preventDefault(); e.stopPropagation(); dragRef.current = { sx: e.clientX, sy: e.clientY, start: { w: mapBox.w, h: mapBox.h } }; }}
        setUseRoadRouting={setUseRoadRouting}
        selectedMainIdxs={selectedMainIdxs}
        routeSegments={routeSegments}
        onToggleMainPoint={toggleMainPointSelection}
        onCreateRouteSegment={createRouteSegment}
        onDeleteRouteSegment={deleteRouteSegment}
        onSegmentClick={setActiveSegmentId}
        focusedSegmentId={focusedSegmentId}
        onFocusSegment={setFocusedSegmentId}
        routeDistanceKm={isDrawingRoute ? drawnDistanceKm : (routeInfoDisplay?.distanceKm ?? 0)}
        segmentInfos={segmentInfos}
        onOpenExpenses={() => { setActiveCalculatorPointId(null); setExpensesOpen(true); }}
        onOpenAlbum={() => openInfoTab("album")}
        onOpenDescription={() => openInfoTab("description")}
        onOpenPhoto={() => openInfoTab("album")}
        onOpenNotes={() => openInfoTab("notes")}
        onToolDrop={(tool, lat, lng) => { void handleToolDrop(tool, lat, lng); }}
        toolMarkers={[
          ...calculatorPoints.map((p: any) => ({ id: p.id, lat: p.lat, lng: p.lng, kind: "calculator" as const, text: p.name || "Калькулятор точки", expensesPreview: p.expenses_preview || [], expensesCount: p.expenses_count || 0, totalAmount: p.total_amount || 0, currency: p.currency || "RUB" })),
          ...notes.filter((n: any) => n.kind === "note").map((n: any) => ({ id: n.id, lat: n.lat, lng: n.lng, kind: "note" as const, text: n.text })),
          ...notes.filter((n: any) => n.kind === "photo").map((n: any) => {
            const markerMedia = Array.isArray(n.mediaItems) && n.mediaItems[0] ? n.mediaItems[0] : null;
            const m = markerMedia || media.find((mm: any) => mm.id === (n.mediaId || (n.mediaIds && n.mediaIds[0])));
            return { id: n.id, lat: n.lat, lng: n.lng, kind: "photo" as const, mediaId: (m as any)?.id || n.mediaId || null, mediaUrl: (m as any)?.file_url || null, mediaThumbUrl: (m as any)?.thumb_url || null, mediaName: (m as any)?.file_name || null };
          }),
          ...notes.filter((n: any) => n.kind === "album").map((n: any) => {
            const srcItems = Array.isArray(n.mediaItems) && n.mediaItems.length ? n.mediaItems : (Array.isArray(n.mediaIds) ? n.mediaIds : []).map((mid: string) => media.find((x: any) => x.id === mid)).filter(Boolean);
            const items = srcItems.map((mm: any) => ({ id: String(mm.id), url: mm?.file_url || null, thumbUrl: mm?.thumb_url || null, name: mm?.file_name || null })).filter((x: any) => !!x.url || !!x.thumbUrl || !!x.id);
            return { id: n.id, lat: n.lat, lng: n.lng, kind: "album" as const, mediaItems: items };
          }),
        ]}
        onToolMarkerClick={(m) => {
          if (m.kind === "calculator") {
            setActiveCalculatorPointId(m.id);
            setExpensesOpen(true);
          } else if (m.kind === "note") {
            const note = notes.find((n: any) => n.id === m.id);
            if (note) {
              setEditingNoteId(note.id);
              setNoteDraft(note.text || "");
            }
          }
        }}
        onDeleteToolMarker={(m) => {
          if (m.kind === "calculator") {
            void deleteCalculatorPoint(m.id);
            return;
          }
          const label = m.kind === "note" ? "Удалить заметку?" : "Удалить метку?";
          if (!window.confirm(label)) return;
          void (async () => {
            try {
              if (id) await apiFetch(`/trips/${id}/map-markers/${encodeURIComponent(m.id)}`, { method: "DELETE" });
              persistNotes((notesRef.current || []).filter((n: any) => n.id !== m.id));
              if (editingNoteId === m.id) { setEditingNoteId(null); setNoteDraft(""); }
              if (photoMarkerPickId === m.id) setPhotoMarkerPickId(null);
              if (albumPreviewMarkerId === m.id) setAlbumPreviewMarkerId(null);
            } catch (err) {
              setActionError(err instanceof Error ? err.message : "Не удалось удалить маркер");
            }
          })();
        }}
        onAddPhotoToMarker={(markerId) => { setPickerSelectedIds([]); setPhotoMarkerPickId(markerId); }}
        onOpenPhotoMarker={(marker) => { if (marker.mediaUrl) { setPhotoZoom(1); setPhotoViewer({ url: marker.mediaUrl, name: marker.mediaName || null }); } }}
        onOpenAlbumMarker={(markerId) => setAlbumPreviewMarkerId(markerId)}
        focusedToolMarkerId={focusedCalculatorPointId}
        focusedToolMarkerNonce={focusedToolMarkerNonce}
      />
      <TripRouteSettingsPanel
        trip={trip}
        isOwner={isOwner}
        uploadingRoute={uploadingRoute}
        routeError={routeError}
        routeInfoDisplay={routeInfoDisplay}
        routePoints={routePoints}
        showRoutePoints={showRoutePoints}
        downsampledRoutePoints={downsampledRoutePoints}
        onUploadRoute={onUploadRoute}
        setShowRoutePoints={setShowRoutePoints}
        actionError={actionError}
        isDrawingRoute={isDrawingRoute}
        mapWidth={mapBox.w}
        visibilityControl={
          <Box sx={{ display: "inline-flex", alignItems: "center", gap: 1, flexWrap: "wrap", color: "#5b6a75", fontSize: 14 }}>
            <span>Доступ: {trip.visibility === "public" ? "Публичная (по ссылке, для авторизованных)" : "Приватная (только владелец)"}</span>
            {isOwner && (
              <AppButton variant="contained" size="small" sx={{ py: 0.25, px: 1 }} onClick={() => void toggleVisibility()}>
                {trip.visibility === "public" ? "Сделать приватной" : "Сделать публичной"}
              </AppButton>
            )}
          </Box>
        }
      />

      <Box id="trip-info-tabs" data-ui-module="Trip: нижние вкладки" data-ui-note="Вкладки Описание/Альбом/Заметки/Калькулятор" sx={{ mt: 2, width: { xs: "100%", md: `${Math.round(mapBox.w)}px` }, maxWidth: "100%", border: "1px solid #9bbad1", borderRadius: 2, bgcolor: "#E5F0FA", overflow: "hidden" }}>
        <Tabs
          value={infoTab}
          onChange={(_, v) => setInfoTab(v)}
          variant="scrollable"
          scrollButtons="auto"
          sx={{
            minHeight: 42,
            px: 1,
            borderBottom: "1px solid #9bbad1",
            bgcolor: "#d7eaf7",
            "& .MuiTab-root": { minHeight: 42, textTransform: "none", color: "#1a2b3c", fontWeight: 500 },
            "& .Mui-selected": { color: "#1a2b3c !important", fontWeight: 700 },
            "& .MuiTabs-indicator": { backgroundColor: "#1a2b3c" },
          }}
        >
          <Tab value="description" label="Описание" />
          <Tab value="album" label={`Альбом (${media.length})`} />
          <Tab value="notes" label="Заметки" />
          <Tab value="calculator" label="Калькулятор" />
        </Tabs>

        <Box data-ui-module="Trip: содержимое вкладки" data-ui-note="Контент выбранной вкладки (описание/альбом/заметки/калькулятор)" sx={{ p: 2, bgcolor: "#F7FBFF" }}>
          {infoTab === "description" && (
            trip.description?.trim() ? (
              <Typography sx={{ whiteSpace: "pre-wrap", color: "#1a2b3c" }}>{trip.description}</Typography>
            ) : (
              <Typography color="text.secondary">Описание пока не добавлено.</Typography>
            )
          )}

          {infoTab === "album" && (
            <TripMediaSection
              media={media}
              base={base}
              token={null}
              isOwner={isOwner}
              uploading={uploading}
              uploadError={uploadError}
              bindBusy={bindBusy}
              selectedMediaId={selectedMediaId}
              pendingDeleteId={pendingDeleteId}
              title={null}
              onUpload={onUpload}
              onSelect={setSelectedMediaId}
              onBind={(mid) => setBindMediaId(mid)}
              onUnbind={(mid) => void onUnbind(mid)}
              onOpenDelete={setPendingDeleteId}
              onDelete={(mid) => void onDeleteMedia(mid)}
            />
          )}

          {infoTab === "notes" && (
            notes.filter((n: any) => n.kind !== "calculator").length === 0 ? (
              <Typography color="text.secondary">Заметок пока нет. Перетащите иконку «Заметка» с бокового меню на карту.</Typography>
            ) : (
              <Box sx={{ display: "grid", gap: 1 }}>
                {notes.filter((n: any) => n.kind !== "calculator").map((n: any) => {
                    const isPhoto = n.kind === "photo";
                    const isAlbum = n.kind === "album";
                    const photoMedia = isPhoto ? media.find((mm: any) => mm.id === n.mediaId) : null;
                    const photoThumb = photoMedia ? (photoMedia.thumb_url || photoMedia.file_url || null) : null;
                    const albumItems = isAlbum ? (Array.isArray(n.mediaIds) ? n.mediaIds : []).map((mid: string) => media.find((mm: any) => mm.id === mid)).filter(Boolean).slice(0, 4) : [];
                    return (
                  <Box
                    key={n.id}
                    draggable
                    onDragStart={() => setDragNoteId(n.id)}
                    onDragOver={(e) => { e.preventDefault(); }}
                    onDrop={(e) => {
                      e.preventDefault();
                      if (!dragNoteId || dragNoteId === n.id) return;
                      const list = notes.filter((x: any) => x.kind !== "calculator");
                      const from = list.findIndex((x: any) => x.id === dragNoteId);
                      const to = list.findIndex((x: any) => x.id === n.id);
                      if (from < 0 || to < 0) return;
                      const reordered = [...list];
                      const [moved] = reordered.splice(from, 1);
                      reordered.splice(to, 0, moved);
                      // preserve calculator markers (if any) at end
                      const calcs = notes.filter((x: any) => x.kind === "calculator");
                      const next = [...reordered, ...calcs];
                      persistNotes(next);
                      setDragNoteId(null);
                      if (id) void apiFetch(`/trips/${id}/map-markers/reorder`, { method: "POST", body: JSON.stringify({ ordered_ids: next.filter((x: any) => x.kind !== "calculator").map((x: any) => x.id) }) }).catch((err) => setActionError(err instanceof Error ? err.message : "Не удалось сохранить порядок заметок"));
                    }}
                    onDragEnd={() => setDragNoteId(null)}
                    onClick={() => {
                      setFocusedCalculatorPointId(n.id);
                      setFocusedToolMarkerNonce((v) => v + 1);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                    sx={{ p: 1.25, border: dragNoteId === n.id ? "1px dashed #1a2b3c" : "1px solid #9bbad1", borderRadius: 1.5, bgcolor: dragNoteId === n.id ? "rgba(183,215,239,0.25)" : "#fff", cursor: "grab" }}
                    title="Клик — показать на карте. Перетащите для изменения порядка."
                  >
                    <Box sx={{ display: "flex", gap: 1, alignItems: "center" }}>
                      <Box sx={{ width: 28, height: 28, flex: "0 0 28px", display: "flex", alignItems: "center", justifyContent: "center", color: "#1a2b3c", border: "1px solid rgba(26,43,60,0.25)", borderRadius: 1, bgcolor: "rgba(255,255,255,0.5)" }} title={isPhoto ? "Фото" : isAlbum ? "Альбом" : "Заметка"}>
                        {isPhoto ? (
                          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M20 4h-3.17L15 2H9L7.17 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 14H4V6h4.05l1.83-2h4.24l1.83 2H20v12zM12 7c-2.76 0-5 2.24-5 5s2.24 5 5 5 5-2.24 5-5-2.24-5-5-5zm0 8c-1.65 0-3-1.35-3-3s1.35-3 3-3 3 1.35 3 3-1.35 3-3 3z"/></svg>
                        ) : isAlbum ? (
                          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M20 4v12H8V4h12m0-2H8c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm-8.5 9.67 1.69 2.26 2.48-3.1L19 15H9zM2 6v14c0 1.1.9 2 2 2h14v-2H4V6H2z"/></svg>
                        ) : (
                          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M21 5c-1.11-.35-2.33-.5-3.5-.5-1.95 0-4.05.4-5.5 1.5-1.45-1.1-3.55-1.5-5.5-1.5S2.45 4.9 1 6v14.65c0 .25.25.5.5.5.1 0 .15-.05.25-.05C3.1 20.45 5.05 20 6.5 20c1.95 0 4.05.4 5.5 1.5 1.35-.85 3.8-1.5 5.5-1.5 1.65 0 3.35.3 4.75 1.05.1.05.15.05.25.05.25 0 .5-.25.5-.5V6c-.6-.45-1.25-.75-2-1zm0 13.5c-1.1-.35-2.3-.5-3.5-.5-1.7 0-4.15.65-5.5 1.5V8c1.35-.85 3.8-1.5 5.5-1.5 1.2 0 2.4.15 3.5.5v11.5z"/><path d="M17.5 10.5c.88 0 1.73.09 2.5.26V9.24c-.79-.15-1.64-.24-2.5-.24-1.7 0-3.24.29-4.5.83v1.66c1.13-.64 2.7-.99 4.5-.99zM13 12.49v1.66c1.13-.64 2.7-.99 4.5-.99.88 0 1.73.09 2.5.26V11.9c-.79-.15-1.64-.24-2.5-.24-1.7 0-3.24.3-4.5.83zm4.5 1.84c-1.7 0-3.24.29-4.5.83v1.66c1.13-.64 2.7-.99 4.5-.99.88 0 1.73.09 2.5.26v-1.52c-.79-.16-1.64-.24-2.5-.24z"/></svg>
                        )}
                      </Box>
                      {(isPhoto || isAlbum) && (
                        <Box sx={{ width: 44, height: 44, flex: "0 0 44px", borderRadius: 1, overflow: "hidden", border: "1px solid #9bbad1", bgcolor: "#F7FBFF", display: "grid", gridTemplateColumns: isAlbum ? "1fr 1fr" : "1fr", gridTemplateRows: isAlbum ? "1fr 1fr" : "1fr", gap: "1px" }}>
                          {isPhoto ? (
                            photoThumb ? <Box component="img" src={(photoThumb.startsWith("http") ? photoThumb : `${base}${photoThumb.startsWith("/") ? "" : "/"}${photoThumb}`)} alt="" sx={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} /> : <Box sx={{ display: "flex", alignItems: "center", justifyContent: "center", fontSize: 10, color: "#5b6a75" }}>Фото</Box>
                          ) : (
                            (albumItems.length ? albumItems : [null, null, null, null]).slice(0, 4).map((it: any, idx: number) => {
                              const src = it ? (it.thumb_url || it.file_url) : null;
                              return src ? <Box key={idx} component="img" src={(src.startsWith("http") ? src : `${base}${src.startsWith("/") ? "" : "/"}${src}`)} alt="" sx={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} /> : <Box key={idx} sx={{ bgcolor: "#eef5fb" }} />;
                            })
                          )}
                        </Box>
                      )}
                      <Box sx={{ minWidth: 0, flex: 1 }}>
                        <Typography sx={{ whiteSpace: "pre-wrap", color: "#1a2b3c", fontSize: 14, overflow: "hidden", textOverflow: "ellipsis" }}>
                          {isPhoto ? (photoMedia?.file_name ? "Фото" : "Фото (без привязки)") : isAlbum ? `Альбом (${(Array.isArray(n.mediaIds) ? n.mediaIds.length : 0)})` : n.text}
                        </Typography>
                      </Box>
                      <Box sx={{ display: "flex", gap: 0.5, flexShrink: 0 }}>
                        {!isPhoto && !isAlbum && <AppButton size="small" variant="text" onClick={(e) => { e.stopPropagation(); setEditingNoteId(n.id); setNoteDraft(n.text || ""); }}>Открыть</AppButton>}
                        <AppButton size="small" variant="text" color="error" disabled={markerBusy} onClick={(e) => { e.stopPropagation(); const label = n.kind === "note" ? "Удалить заметку?" : "Удалить метку?"; if (!window.confirm(label)) return; void (async () => { try { setMarkerBusy(true); if (id) await apiFetch(`/trips/${id}/map-markers/${encodeURIComponent(n.id)}`, { method: "DELETE" }); persistNotes((notesRef.current || []).filter((x: any) => x.id !== n.id)); if (focusedCalculatorPointId === n.id) setFocusedCalculatorPointId(null); if (editingNoteId === n.id) { setEditingNoteId(null); setNoteDraft(""); } if (photoMarkerPickId === n.id) setPhotoMarkerPickId(null); if (albumPreviewMarkerId === n.id) setAlbumPreviewMarkerId(null); } catch (err) { setActionError(err instanceof Error ? err.message : "Не удалось удалить маркер"); } finally { setMarkerBusy(false); } })(); }}>Удалить</AppButton>
                      </Box>
                    </Box>
                  </Box>
                    );
                  })}
              </Box>
            )
          )}

          {infoTab === "calculator" && id && (
            <TripExpensesSection
              key={`exp-tab-${expensesRefreshKey}`}
              tripId={id}
              canEdit={isOwner}
              embedded
              calculatorPoints={calculatorPoints}
              onFocusCalculatorPoint={(pointId) => {
                setFocusedCalculatorPointId(pointId);
                setFocusedToolMarkerNonce((v) => v + 1);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              onChanged={() => { void loadCalculatorPoints(); }}
            />
          )}
        </Box>
      </Box>
      {id && <TripChatPanel tripId={id} canPost={isOwner} />}

      {id && <TripExpensesModal key={`exp-modal-${expensesRefreshKey}-${activeCalculatorPointId || "all"}`} tripId={id} canEdit={isOwner} open={expensesOpen} calculatorPointId={activeCalculatorPointId} onChanged={() => { void (async () => { const pts = await loadCalculatorPoints(); if (activeCalculatorPointId && !pts.some((p) => p.id === activeCalculatorPointId)) { setExpensesOpen(false); setActiveCalculatorPointId(null); } setExpensesRefreshKey((k) => k + 1); })(); }} onClose={() => { setExpensesOpen(false); setActiveCalculatorPointId(null); setExpensesRefreshKey((k) => k + 1); void loadCalculatorPoints(); }} />}

      {mapExpanded && (
        <TripRouteExpandedModal
          center={center}
          mapZoom={mapZoom}
          id={id}
          isOwner={isOwner}
          isDrawingRoute={isDrawingRoute}
          routePoints={routePoints}
          drawnPoints={drawnPoints}
          showRoutePoints={showRoutePoints}
          downsampledRoutePoints={downsampledRoutePoints}
          mediaWithCoords={mediaWithCoords}
          base={base}
          bindMediaId={bindMediaId}
          drawnDistanceKm={drawnDistanceKm}
          onPickMap={onPickMap}
          onAddDrawPoint={(lat, lng, label) => { void addPoint(lat, lng, label ?? null); }}
          onUpdateDrawPoint={(i, lat, lng) => { void handleUpdateDrawPoint(i, lat, lng); }}
          onUnbind={onUnbind}
          setActionError={setActionError}
          loadData={loadData}
          startDrawingRoute={startDrawingRoute}
          finishDrawingRoute={finishDrawingRoute}
          clearDrawnRoute={clearDrawnRoute}
          undoLastDrawnPoint={undoLastDrawnPoint}
            onClose={() => setMapExpanded(false)}
          routeSegments={routeSegments}
          selectedMainIdxs={selectedMainIdxs}
          onSegmentClick={setActiveSegmentId}
          focusedSegmentId={focusedSegmentId}
          onFocusSegment={setFocusedSegmentId}
          routeDistanceKm={isDrawingRoute ? drawnDistanceKm : (routeInfoDisplay?.distanceKm ?? 0)}
          segmentInfos={segmentInfos}
        />
      )}

      {droppedTool && droppedTool.tool === "note" && (
        <AppModal
          open
          onClose={() => { setDroppedTool(null); setNoteDraft(""); }}
          title="Новая заметка на карте"
          ariaLabel="Новая заметка"
          maxWidth={640}
        >
          <Typography sx={{ mb: 1, color: "#5b6a75", fontSize: 14 }}>
            Координаты: {droppedTool.lat.toFixed(5)}, {droppedTool.lng.toFixed(5)}
          </Typography>
          <Box component="textarea"
            value={noteDraft}
            onChange={(e: any) => setNoteDraft(e.target.value)}
            placeholder="Текст заметки..."
            style={{ width: "100%", minHeight: 120, padding: 10, borderRadius: 8, border: "1px solid #9bbad1", font: "inherit", color: "#1a2b3c", background: "#F7FBFF", boxSizing: "border-box" }}
          />
          <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end", mt: 2, flexWrap: "wrap" }}>
            <AppButton variant="outlined" onClick={() => { setDroppedTool(null); setNoteDraft(""); }}>Отмена</AppButton>
            <AppButton
              variant="contained"
              disabled={!noteDraft.trim() || savingNote}
              onClick={async () => {
                if (!droppedTool || !id) return;
                setSavingNote(true);
                try {
                  const r = await apiFetch<{ marker: any }>(`/trips/${id}/map-markers`, {
                    method: "POST",
                    body: JSON.stringify({ type: "note", lat: droppedTool.lat, lng: droppedTool.lng, text: noteDraft.trim() }),
                  });
                  persistNotes([normalizeServerMarker(r.marker), ...(notesRef.current || [])]);
                  setDroppedTool(null);
                  setNoteDraft("");
                  openInfoTab("notes");
                } catch (err) {
                  setActionError(err instanceof Error ? err.message : "Не удалось сохранить заметку");
                } finally {
                  setSavingNote(false);
                }
              }}
            >
              Сохранить заметку
            </AppButton>
          </Box>
        </AppModal>
      )}

      {editingNoteId && (() => {
        const note = notes.find((n: any) => n.id === editingNoteId);
        if (!note) return null;
        return (
          <AppModal
            open
            onClose={() => { setEditingNoteId(null); setNoteDraft(""); }}
            title="Заметка"
            ariaLabel="Заметка"
            maxWidth={640}
          >
            <Box component="textarea"
              value={noteDraft}
              onChange={(e: any) => setNoteDraft(e.target.value)}
              placeholder="Текст заметки..."
              style={{ width: "100%", minHeight: 140, padding: 10, borderRadius: 8, border: "1px solid #9bbad1", font: "inherit", color: "#1a2b3c", background: "#F7FBFF", boxSizing: "border-box" }}
            />
            <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end", mt: 2, flexWrap: "wrap" }}>
              <AppButton
                variant="contained"
                disabled={!noteDraft.trim() || savingNote}
                onClick={async () => {
                  if (!id || !editingNoteId) return;
                  setSavingNote(true);
                  try {
                    const r = await apiFetch<{ marker: any }>(`/trips/${id}/map-markers/${encodeURIComponent(editingNoteId)}`, {
                      method: "PATCH",
                      body: JSON.stringify({ text: noteDraft.trim() }),
                    });
                    const updated = normalizeServerMarker(r.marker);
                    persistNotes((notesRef.current || []).map((n: any) => n.id === editingNoteId ? { ...n, ...updated } : n));
                    setEditingNoteId(null);
                    setNoteDraft("");
                    openInfoTab("notes");
                  } catch (err) {
                    setActionError(err instanceof Error ? err.message : "Не удалось сохранить заметку");
                  } finally {
                    setSavingNote(false);
                  }
                }}
              >
                {savingNote ? "Сохранение..." : "Сохранить"}
              </AppButton>
            </Box>
          </AppModal>
        );
      })()}

      {photoMarkerPickId && (() => {
        const marker = (notes as any[]).find((n) => n.id === photoMarkerPickId && (n.kind === "photo" || n.kind === "album"));
        if (!marker) return null;
        const isAlbum = marker.kind === "album";
        return (
          <AppModal
            open
            onClose={() => { setPhotoMarkerPickId(null); setPickerSelectedIds([]); }}
            title={isAlbum ? "Выберите фото для альбома" : "Выберите фото для маркера"}
            ariaLabel={isAlbum ? "Выбор фото для альбома" : "Выбор фото для маркера"}
            maxWidth={980}
          >
              {media.length === 0 ? (
                <Typography color="text.secondary">В альбоме пока нет фото.</Typography>
              ) : (
                <>
                  <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))", gap: 1 }}>
                    {media.map((m) => {
                      const thumb = m.thumb_url ? (m.thumb_url.startsWith("http") ? m.thumb_url : `${base}${m.thumb_url.startsWith("/") ? "" : "/"}${m.thumb_url}`) : null;
                      const selected = pickerSelectedIds.includes(m.id);
                      return (
                        <Box
                          key={m.id}
                          role="button"
                          tabIndex={0}
                          onClick={async () => {
                            if (markerBusy) return;
                            if (isAlbum) {
                              setPickerSelectedIds((prev) => prev.includes(m.id) ? prev.filter((x) => x !== m.id) : [...prev, m.id]);
                              return;
                            }
                            if (!window.confirm("Привязать это фото к маркеру?")) return;
                            try {
                              setMarkerBusy(true);
                              setActionError(null);
                              await apiFetch(`/trips/${id}/map-markers/${encodeURIComponent(marker.id)}/media`, { method: "POST", body: JSON.stringify({ media_ids: [m.id] }) });
                              await loadMapMarkers();
                              setPhotoMarkerPickId(null);
                              await loadData();
                            } catch (err) {
                              setActionError(err instanceof Error ? err.message : "Не удалось привязать фото");
                            } finally {
                              setMarkerBusy(false);
                            }
                          }}
                          sx={{ border: selected ? "2px solid #1a2b3c" : "1px solid #9bbad1", borderRadius: 1.5, overflow: "hidden", cursor: markerBusy ? "default" : "pointer", opacity: markerBusy ? 0.7 : 1, bgcolor: "#fff" }}
                          title={isAlbum ? "Выбрать фото" : "Привязать фото к маркеру"}
                        >
                          {thumb ? <Box component="img" src={thumb} alt="" sx={{ width: "100%", aspectRatio: "1", objectFit: "cover", display: "block" }} /> : <Box sx={{ width: "100%", aspectRatio: "1", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, color: "#5b6a75" }}>файл</Box>}
                        </Box>
                      );
                    })}
                  </Box>
                  {isAlbum && (
                    <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end", mt: 2, flexWrap: "wrap" }}>
                      <AppButton variant="outlined" onClick={() => { setPhotoMarkerPickId(null); setPickerSelectedIds([]); }}>Отмена</AppButton>
                      <AppButton
                        variant="contained"
                        onClick={async () => {
                          if (!window.confirm(`Привязать выбранные фото (${pickerSelectedIds.length}) к маркеру альбома?`)) return;
                          try {
                            setMarkerBusy(true);
                            setActionError(null);
                            await apiFetch(`/trips/${id}/map-markers/${encodeURIComponent(marker.id)}/media`, { method: "POST", body: JSON.stringify({ media_ids: pickerSelectedIds }) });
                            await loadMapMarkers();
                            setPhotoMarkerPickId(null);
                            setPickerSelectedIds([]);
                            await loadData();
                          } catch (err) {
                            setActionError(err instanceof Error ? err.message : "Не удалось привязать фото");
                          } finally {
                            setMarkerBusy(false);
                          }
                        }}
                        disabled={pickerSelectedIds.length === 0 || markerBusy}
                      >
                        {markerBusy ? "Привязка..." : "Привязать"}
                      </AppButton>
                    </Box>
                  )}
                </>
              )}
          </AppModal>
        );
      })()}

      {albumPreviewMarkerId && (() => {
        const marker = (notes as any[]).find((n) => n.id === albumPreviewMarkerId && n.kind === "album");
        if (!marker) return null;
        const items = (Array.isArray(marker.mediaIds) ? marker.mediaIds : []).map((mid: string) => {
          const mm = media.find((x: any) => x.id === mid);
          const full = mm?.file_url ? (mm.file_url.startsWith("http") ? mm.file_url : `${base}${mm.file_url.startsWith("/") ? "" : "/"}${mm.file_url}`) : null;
          const thumb = mm?.thumb_url ? (mm.thumb_url.startsWith("http") ? mm.thumb_url : `${base}${mm.thumb_url.startsWith("/") ? "" : "/"}${mm.thumb_url}`) : full;
          return { id: mid, full, thumb, name: mm?.file_name || null };
        }).filter((x: any) => x.full || x.thumb);
        return (
          <AppModal
            open
            onClose={() => setAlbumPreviewMarkerId(null)}
            title="Альбом точки"
            ariaLabel="Альбом точки"
            maxWidth={1100}
          >
              {items.length === 0 ? (
                <Typography color="text.secondary">В этом альбоме пока нет фото.</Typography>
              ) : (
                <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: 1 }}>
                  {items.map((it: any) => (
                    <Box key={it.id} role="button" tabIndex={0} onClick={() => { if (it.full) { setPhotoZoom(1); setPhotoViewer({ url: it.full, name: it.name }); } }} sx={{ border: "1px solid #9bbad1", borderRadius: 1.5, overflow: "hidden", cursor: "pointer", bgcolor: "#fff" }} title="Открыть фото">
                      {it.thumb ? <Box component="img" src={it.thumb} alt="" sx={{ width: "100%", aspectRatio: "1", objectFit: "cover", display: "block" }} /> : <Box sx={{ width: "100%", aspectRatio: "1", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, color: "#5b6a75" }}>файл</Box>}
                    </Box>
                  ))}
                </Box>
              )}
          </AppModal>
        );
      })()}

      {photoViewer && (
        <Box role="dialog" aria-modal="true" onClick={() => setPhotoViewer(null)} sx={{ position: "fixed", inset: 0, zIndex: 1600, bgcolor: "rgba(15,20,25,0.82)", display: "flex", alignItems: "center", justifyContent: "center", p: 2 }}>
          <Box onClick={(e) => e.stopPropagation()} sx={{ position: "relative", maxWidth: "96vw", maxHeight: "92vh", overflow: "auto", bgcolor: "rgba(245,250,255,0.08)", borderRadius: 1, minWidth: 320 }}>
            <Box sx={{ position: "sticky", top: 0, zIndex: 2, display: "flex", gap: 1, p: 1, bgcolor: "rgba(20,30,40,0.35)" }}>
              <AppButton size="small" variant="contained" onClick={() => setPhotoZoom((z) => Math.max(0.25, +(z - 0.25).toFixed(2)))}>−</AppButton>
              <AppButton size="small" variant="contained" onClick={() => setPhotoZoom((z) => Math.min(4, +(z + 0.25).toFixed(2)))}>+</AppButton>
              <AppButton size="small" variant="outlined" onClick={() => setPhotoZoom(1)} sx={{ bgcolor: "rgba(255,255,255,0.75)" }}>100%</AppButton>
              <Box sx={{ flex: 1 }} />
              <AppButton size="small" variant="contained" onClick={() => setPhotoViewer(null)}>Закрыть</AppButton>
            </Box>
            <Box sx={{ p: 1, display: "flex", justifyContent: "center" }}>
              <img
                src={photoViewer.url}
                alt={photoViewer.name || "Фото"}
                onWheel={(e) => { e.preventDefault(); setPhotoZoom((z) => Math.max(0.25, Math.min(4, +(z + (e.deltaY < 0 ? 0.1 : -0.1)).toFixed(2)))); }}
                style={{ display: "block", maxWidth: "92vw", maxHeight: "82vh", width: "auto", height: "auto", objectFit: "contain", transform: `scale(${photoZoom})`, transformOrigin: "center center", transition: "transform 80ms linear" }}
              />
            </Box>
          </Box>
        </Box>
      )}

      {activeSegmentId && (() => {
        const seg = routeSegments.find(s => s.id === activeSegmentId);
        if (!seg) return null;
        const idx = routeSegments.findIndex(s => s.id === activeSegmentId);
        return (
          <AppModal
            open
            onClose={() => setActiveSegmentId(null)}
            ariaLabel={`Отрезок ${idx + 1}`}
            maxWidth={520}
            zIndex={3000}
            showCloseButton={false}
            title={
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span style={{ width: 14, height: 14, borderRadius: 3, background: seg.color, display: 'inline-block' }} />
                <strong>Отрезок {idx + 1}</strong>
                <span style={{ color: '#5b6a75', fontSize: 12 }}>({seg.pointIdxs.length} точек)</span>
              </div>
            }
          >
            <label style={{ display: 'block', fontSize: 13, marginBottom: 6, color: '#1a2b3c' }}>Комментарий</label>
            <textarea
              value={seg.comment || ''}
              onChange={(e) => updateRouteSegmentComment(seg.id, e.target.value)}
              rows={5}
              style={{ width: '100%', boxSizing: 'border-box', padding: 8, border: '1px solid #9bbad1', borderRadius: 6, resize: 'vertical', background: '#fff' }}
              placeholder="Комментарий к отрезку..."
            />
            <div style={{ marginTop: 10, display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
              <AppButton size="small" variant="outlined" color="error" onClick={() => { deleteRouteSegment(seg.id); }}>Удалить отрезок</AppButton>
              <AppButton size="small" variant="contained" onClick={() => setActiveSegmentId(null)}>Закрыть</AppButton>
            </div>
          </AppModal>
        );
      })()}
    </Box>
  );
}