import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { Box, Typography } from "@mui/material";
import { AppButton, AppModal } from "../components/ui";
import { DEFAULT_SEGMENT_COLOR, SEGMENT_COLORS } from "../utils/routeColors";
import L from "leaflet";
import { apiFetch, getApiBase } from "../api/client";
import { appLog } from "../utils/logger";
import { snapToRoute, haversineKm } from "../utils/geo";
import { BaseMapLayers } from "../components/map/BaseMapLayers";
import { CompassOverlay } from "../components/map/CompassOverlay";
import { TripRating } from "../components/trip/TripRating";
import { TripChatPanel } from "../components/trip/TripChatPanel";
import { TripMediaSection } from "../components/trip/TripMediaSection";
import { TripExpensesLauncher } from "../components/trip/TripExpensesLauncher";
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
  const [activeSegmentId, setActiveSegmentId] = useState<string | null>(null);
  const [focusedSegmentId, setFocusedSegmentId] = useState<string | null>(null);
  const [routeInfoOpen, setRouteInfoOpen] = useState(false);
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
  const { drawnPoints, isDrawingRoute, setIsDrawingRoute, drawnDistanceKm, useRoadRouting, setUseRoadRouting, routingBusy, addPoint, updateDrawPoint, deleteDrawPoint, moveDrawPoint, startDrawingRoute: startDrawingRouteHook, finishDrawingRoute: finishDrawingRouteHook, clearDrawnRoute: clearDrawnRouteHook, undoLastPoint, hasUnsavedChanges, rollbackToBaseline, saveDrawnRoute } = useTripRouteEditor({ trip, id, loadData, setActionError, setLastRouteInfo });
  const [mapBox, setMapBox] = useState({ x: 24, y: 260, w: Math.min(1500, Math.floor(window.innerWidth - 460)), h: 680 });
  const dragRef = useRef<{mode:'move'|'resize'; sx:number; sy:number; start:{x:number;y:number;w:number;h:number}} | null>(null);

  useEffect(() => {
    function onMove(e: MouseEvent) {
      const d = dragRef.current;
      if (!d || d.mode !== "resize") return;
      const dx = e.clientX - d.sx;
      const dy = e.clientY - d.sy;
      setMapBox((b) => ({
        ...b,
        w: Math.max(420, Math.min(d.start.w + dx, Math.max(420, window.innerWidth - 120))),
        h: Math.max(320, Math.min(d.start.h + dy, 1200)),
      }));
    }
    function onUp() { dragRef.current = null; }
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
  }, []);

  const isOwner = trip?.is_owner === true;

  function startDrawingRoute() {
    const basePoints = routePoints.length > 0 ? routePoints.map(p => ({...p})) : [];
    startDrawingRouteHook(basePoints);
    setBindMediaId(null);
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
      return;
    }
    finishDrawingRouteHook();
    setSelectedMainIdxs([]);
  }
  function clearDrawnRoute() { clearDrawnRouteHook(); setSelectedMainIdxs([]); setRouteSegments([]); }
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

  const mediaWithCoords = useMemo(
    () =>
      media.filter(
        (m) =>
          m.coordinate_lat != null &&
          m.coordinate_lng != null &&
          Number.isFinite(Number(m.coordinate_lat)) &&
          Number.isFinite(Number(m.coordinate_lng))
      ),
    [media]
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
    <Box>
      <Box sx={{ mb: 1 }}>
        <AppButton component={Link} to={backTo} state={backState} variant="contained" size="small">{backLabel}</AppButton>
      </Box>
      {id && <TripRating tripId={id} onError={(msg) => setActionError(msg)} />}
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
          sx={{ cursor: isOwner ? "text" : "default", mb: 0.5 }}
          title={isOwner ? "Двойной клик для редактирования" : undefined}
        >
          {trip.name}
        </Typography>
      )}
      {!isOwner && trip.owner_name && <Typography color="text.secondary">Автор: {trip.owner_name}</Typography>}
      <Typography color="text.secondary" sx={{ mt: 0.5 }}>
        Доступ: {trip.visibility === "public" ? "Публичная (по ссылке, для авторизованных)" : "Приватная (только владелец)"}
        {isOwner && (
          <AppButton variant="contained" size="small" sx={{ ml: 1, py: 0.25, px: 1 }} onClick={() => void toggleVisibility()}>
            {trip.visibility === "public" ? "Сделать приватной" : "Сделать публичной"}
          </AppButton>
        )}
      </Typography>
      {trip.description && <Typography sx={{ mt: 1 }}>{trip.description}</Typography>}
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
        onUpdateDrawPoint={(i, lat, lng) => updateDrawPoint(i, lat, lng)}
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
        startResize={(e) => { e.preventDefault(); e.stopPropagation(); dragRef.current = { mode: "resize", sx: e.clientX, sy: e.clientY, start: { ...mapBox } }; }}
        setUseRoadRouting={setUseRoadRouting}
        selectedMainIdxs={selectedMainIdxs}
        routeSegments={routeSegments}
        onToggleMainPoint={toggleMainPointSelection}
        onCreateRouteSegment={createRouteSegment}
        onDeleteRouteSegment={deleteRouteSegment}
        onSegmentClick={setActiveSegmentId}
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
      />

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
        onUpload={onUpload}
        onSelect={setSelectedMediaId}
        onBind={(mid) => setBindMediaId(mid)}
        onUnbind={(mid) => void onUnbind(mid)}
        onOpenDelete={setPendingDeleteId}
        onDelete={(mid) => void onDeleteMedia(mid)}
      />
      {id && <TripChatPanel tripId={id} canPost={isOwner} />}

      {id && <TripExpensesLauncher tripId={id} canEdit={isOwner} />}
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
          onUpdateDrawPoint={(i, lat, lng) => updateDrawPoint(i, lat, lng)}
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
        />
      )}
      <Box sx={{ position: "fixed", top: 76, right: 16, zIndex: 1300, "@media print": { display: "none" } }}>
        <Box sx={{ display: "flex", justifyContent: "flex-end", mb: 0.5 }}>
          <AppButton size="small" variant="contained" onClick={() => setRouteInfoOpen((v) => !v)}>
            {routeInfoOpen ? "Скрыть инфо" : "Инфо маршрута"}
          </AppButton>
        </Box>
        {routeInfoOpen && (
          <Box sx={{ width: { xs: "min(320px, calc(100vw - 32px))", sm: 340 }, maxHeight: "60vh", overflowY: "auto", p: 1.25, borderRadius: 2, bgcolor: "rgba(229,240,250,0.92)", border: "1px solid #9bbad1", boxShadow: "0 8px 24px rgba(0,0,0,0.18)", backdropFilter: "blur(6px)" }}>
            <Typography sx={{ fontWeight: 700, mb: 0.5, color: "#1a2b3c" }}>Маршрут</Typography>
            <Typography variant="body2" sx={{ color: "#1a2b3c" }}>Общая дистанция: <strong>{(routeInfoDisplay?.distanceKm ?? 0).toFixed(2)} км</strong></Typography>
            {segmentInfos.length > 0 && (
              <Box sx={{ mt: 1 }}>
                <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5, color: "#1a2b3c" }}>Отрезки</Typography>
                {segmentInfos.map((seg) => (
                  <Box key={seg.id}>
                    {seg.gapBeforeKm != null && seg.gapBeforeKm > 0.01 && (
                      <Typography variant="caption" sx={{ display: "block", pl: 1, py: 0.25, color: "#5b6a75" }}>↕ между отрезками: {seg.gapBeforeKm.toFixed(2)} км</Typography>
                    )}
                    <Box
                      onClick={() => setFocusedSegmentId((cur) => cur === seg.id ? null : seg.id)}
                      sx={{ display: "flex", alignItems: "center", gap: 1, px: 0.75, py: 0.5, borderRadius: 1, cursor: "pointer", bgcolor: focusedSegmentId === seg.id ? "rgba(120,170,220,0.35)" : "transparent", "&:hover": { bgcolor: "rgba(120,170,220,0.2)" } }}
                    >
                      <Box sx={{ width: 12, height: 12, borderRadius: 0.5, bgcolor: seg.color, border: "1px solid rgba(0,0,0,0.15)", flexShrink: 0 }} />
                      <Box sx={{ minWidth: 0 }}>
                        <Typography variant="body2" sx={{ color: "#1a2b3c", lineHeight: 1.2 }}>Отрезок {seg.idx + 1}: {seg.distanceKm.toFixed(2)} км</Typography>
                        <Typography variant="caption" sx={{ color: "#5b6a75" }}>{seg.pointCount} точек{focusedSegmentId === seg.id ? " • показан на карте" : ""}</Typography>
                      </Box>
                    </Box>
                  </Box>
                ))}
                {focusedSegmentId && (
                  <AppButton size="small" variant="text" sx={{ mt: 0.5 }} onClick={() => setFocusedSegmentId(null)}>Показать весь маршрут</AppButton>
                )}
              </Box>
            )}
            {segmentInfos.length === 0 && (
              <Typography variant="caption" sx={{ display: "block", mt: 0.75, color: "#5b6a75" }}>Отрезков нет</Typography>
            )}
          </Box>
        )}
      </Box>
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