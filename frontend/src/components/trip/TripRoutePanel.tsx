import { useEffect, useRef, useState, type MouseEvent } from "react";
import { Checkbox } from "@mui/material";
import { MapContainer } from "react-leaflet";
import L from "leaflet";
import { BaseMapLayers } from "../map/BaseMapLayers";
import { CompassOverlay } from "../map/CompassOverlay";
import { InvalidateSizeOnChange } from "./TripMapHelpers";
import { TripRouteMapView } from "./TripRouteMapView";
import { searchPlaces, type PlaceResult } from "../../utils/geoSearch";
import { haversineKm } from "../../utils/geo";
import { Box, IconButton, Tooltip } from "@mui/material";
import CalculateOutlinedIcon from "@mui/icons-material/CalculateOutlined";
import PhotoCameraOutlinedIcon from "@mui/icons-material/PhotoCameraOutlined";
import PhotoLibraryOutlinedIcon from "@mui/icons-material/PhotoLibraryOutlined";
import MenuBookOutlinedIcon from "@mui/icons-material/MenuBookOutlined";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { AppButton, MAP_OVERLAY_BUTTON_SX } from "../ui";
import { RouteInfoMenu, type SegmentInfo } from "./RouteInfoMenu";

type RoutePoint = { lat: number; lng: number; elevation?: number | null; time?: string | null; label?: string | null; manual?: boolean };
type MediaItem = any;

type Props = {
  mapBox: { w: number; h: number };
  center: [number, number];
  mapZoom: number;
  id?: string;
  isOwner: boolean;
  isDrawingRoute: boolean;
  routePoints: RoutePoint[];
  drawnPoints: RoutePoint[];
  showRoutePoints: boolean;
  downsampledRoutePoints: RoutePoint[];
  mediaWithCoords: MediaItem[];
  base: string;
  bindMediaId: string | null;
  drawnDistanceKm: number;
  useRoadRouting: boolean;
  routingBusy: boolean;
  onPickMap: (lat: number, lng: number) => void;
  onAddDrawPoint: (lat: number, lng: number, label?: string | null) => void;
  onUpdateDrawPoint: (idx: number, lat: number, lng: number) => void;
  onDeleteDrawPoint: (idx: number) => void;
  onMoveDrawPoint: (idx: number, dir: -1 | 1) => void;
  onUnbind: (id: string) => Promise<void>;
  setActionError: (v: string | null) => void;
  loadData: (opts?: { silent?: boolean }) => Promise<void>;
  startDrawingRoute: () => void;
  finishDrawingRoute: () => void | Promise<void>;
  clearDrawnRoute: () => void;
  undoLastDrawnPoint: () => void;
  setMapExpanded: (v: boolean) => void;
  startResize: (e: MouseEvent) => void;
  setUseRoadRouting: (v: boolean) => void;
  selectedMainIdxs?: number[];
  routeSegments?: {id:string;color:string;pointIdxs:number[];comment?:string}[];
  onToggleMainPoint?: (idx: number) => void;
  onCreateRouteSegment?: () => void;
  onDeleteRouteSegment?: (id: string) => void;
  onSegmentClick?: (id: string) => void;
  focusedSegmentId?: string | null;
  onFocusSegment?: (id: string | null) => void;
  routeDistanceKm?: number;
  segmentInfos?: SegmentInfo[];
  onOpenExpenses?: () => void;
  onOpenAlbum?: () => void;
  onOpenDescription?: () => void;
  onOpenPhoto?: () => void;
  onOpenNotes?: () => void;
  onToolDrop?: (tool: "calculator" | "photo" | "album" | "note", lat: number, lng: number) => void;
  toolMarkers?: { id: string; lat: number; lng: number; kind: "note" | "calculator" | "photo" | "album"; text?: string; mediaId?: string | null; mediaUrl?: string | null; mediaThumbUrl?: string | null; mediaName?: string | null; mediaItems?: Array<{ id: string; url: string | null; thumbUrl: string | null; name: string | null }>; expensesPreview?: Array<{ id: string; title: string; amount: number; currency: string }>; expensesCount?: number; totalAmount?: number; currency?: string }[];
  onToolMarkerClick?: (marker: { id: string; kind: "note" | "calculator" | "photo" | "album" }) => void;
  onDeleteToolMarker?: (marker: { id: string; kind: "note" | "calculator" | "photo" | "album" }) => void;
  onAddPhotoToMarker?: (markerId: string) => void;
  onOpenPhotoMarker?: (marker: { id: string; mediaUrl?: string | null; mediaName?: string | null }) => void;
  onOpenAlbumMarker?: (markerId: string) => void;
  focusedToolMarkerId?: string | null;
  focusedToolMarkerNonce?: number;
};

export function TripRoutePanel(p: Props) {
  const [placeQuery, setPlaceQuery] = useState("");
  const [placeResults, setPlaceResults] = useState<PlaceResult[]>([]);
  const [placeBusy, setPlaceBusy] = useState(false);
  const [placeError, setPlaceError] = useState<string | null>(null);
  const [toolsOpen, setToolsOpen] = useState(true);
  const mapRef = useRef<L.Map | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [panelFitsLeft, setPanelFitsLeft] = useState(false);

  useEffect(() => {
    function check() {
      const el = containerRef.current;
      if (!el) return;
      const left = el.getBoundingClientRect().left;
      // Show panel outside container only when there is real viewport space on the left.
      setPanelFitsLeft(left >= 400);
    }
    check();
    window.addEventListener("resize", check);
    return () => window.removeEventListener("resize", check);
  }, [p.isDrawingRoute, p.drawnPoints.length]);

  async function doSearchPlace() {
    const q = placeQuery.trim();
    if (!q) return;
    setPlaceBusy(true); setPlaceError(null);
    try {
      const res = await searchPlaces(q, 6);
      setPlaceResults(res);
      if (res.length === 0) setPlaceError("Ничего не найдено");
    } catch (e: any) {
      setPlaceError(e?.message || "Ошибка поиска");
    } finally {
      setPlaceBusy(false);
    }
  }

  function addPlace(pt: PlaceResult) {
    p.onAddDrawPoint(pt.lat, pt.lng, pt.displayName);
    setPlaceResults([]);
    setPlaceQuery("");
  }

  return (
    <div ref={containerRef} data-ui-module="Trip: блок маршрута/карты" data-ui-note="Контейнер редактора маршрута и карты" style={{ marginBottom: 8, display: "flex", gap: 12, alignItems: "flex-start", flexWrap: "nowrap", width: "100%", position: "relative" }}>
      <div style={{ flex: panelFitsLeft ? `0 0 ${Math.round(p.mapBox.w)}px` : `0 1 ${Math.round(p.mapBox.w)}px`, order: 2, minWidth: 320, maxWidth: "100%", marginLeft: 0 }}>
      <div data-ui-module="Trip: карта маршрута" data-ui-note="Leaflet-карта: маршрут, маркеры, инструменты, fullscreen"
        style={{ position: "relative", height: Math.max(360, p.mapBox.h), width: "100%", minWidth: 320, minHeight: 360, border: "1px solid #9bbad1", borderRadius: 8 }}
        onDragOver={(e) => {
          if (e.dataTransfer.types.includes("application/x-trip-tool")) {
            e.preventDefault();
            e.dataTransfer.dropEffect = "copy";
          }
        }}
        onDrop={(e) => {
          const tool = e.dataTransfer.getData("application/x-trip-tool") as "calculator" | "photo" | "album" | "note" | "";
          if (!tool || !mapRef.current) return;
          e.preventDefault();
          const rect = mapRef.current.getContainer().getBoundingClientRect();
          const point = L.point(e.clientX - rect.left, e.clientY - rect.top);
          const latlng = mapRef.current.containerPointToLatLng(point);
          p.onToolDrop?.(tool, latlng.lat, latlng.lng);
        }}
      >
        <div style={{ position: "absolute", top: 8, right: 8, zIndex: 1000, display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
          {p.isOwner && (!p.isDrawingRoute ? (
            <AppButton size="small" variant="outlined" onClick={p.startDrawingRoute} sx={MAP_OVERLAY_BUTTON_SX}>
              {p.routePoints.length > 0 ? "Изменить маршрут" : "Нарисовать маршрут"}
            </AppButton>
          ) : (
            <>
              <AppButton size="small" variant="outlined" onClick={p.finishDrawingRoute} sx={MAP_OVERLAY_BUTTON_SX}>
                Закончить
              </AppButton>
              {p.drawnPoints.length > 0 && (
                <AppButton size="small" variant="outlined" onClick={p.undoLastDrawnPoint} sx={MAP_OVERLAY_BUTTON_SX}>
                  Отменить шаг
                </AppButton>
              )}
              <AppButton size="small" variant="outlined" onClick={p.clearDrawnRoute} sx={{ ...MAP_OVERLAY_BUTTON_SX, color: "#8b1e1e", borderColor: "rgba(139,30,30,0.35)" }}>
                Очистить
              </AppButton>
            </>
          ))}
          <AppButton size="small" variant="outlined" onClick={() => p.setMapExpanded(true)} sx={MAP_OVERLAY_BUTTON_SX}>
            Развернуть
          </AppButton>
        </div>
        <Box
          sx={{
            position: "absolute",
            left: 8,
            top: 96,
            zIndex: 1000,
            display: "flex",
            alignItems: "flex-start",
            gap: 0.5,
            pointerEvents: "none",
          }}
        >
          <Box
            sx={{
              pointerEvents: toolsOpen ? "auto" : "none",
              display: "flex",
              flexDirection: "column",
              gap: 0.75,
              p: 0,
              maxWidth: toolsOpen ? 72 : 0,
              overflow: "hidden",
              opacity: toolsOpen ? 1 : 0,
              transform: toolsOpen ? "translateX(0)" : "translateX(-12px)",
              transition: "all 180ms ease",
            }}
          >
            <Tooltip title="Калькулятор расходов (можно перетащить на карту)" placement="right">
              <span>
                <IconButton
                  size="small"
                  draggable
                  onDragStart={(e) => { e.dataTransfer.setData("application/x-trip-tool", "calculator"); e.dataTransfer.effectAllowed = "copy"; }}
                  onClick={p.onOpenExpenses}
                  aria-label="Калькулятор расходов"
                  sx={{ width: 44, height: 44, ...MAP_OVERLAY_BUTTON_SX, cursor: "grab" }}
                >
                  <CalculateOutlinedIcon sx={{ fontSize: 28 }} />
                </IconButton>
              </span>
            </Tooltip>
            <Tooltip title="Фото (можно перетащить на карту)" placement="right">
              <span>
                <IconButton
                  size="small"
                  draggable
                  onDragStart={(e) => { e.dataTransfer.setData("application/x-trip-tool", "photo"); e.dataTransfer.effectAllowed = "copy"; }}
                  onClick={p.onOpenPhoto ?? p.onOpenAlbum}
                  aria-label="Фото"
                  sx={{ width: 40, height: 40, ...MAP_OVERLAY_BUTTON_SX, cursor: "grab" }}
                >
                  <PhotoCameraOutlinedIcon fontSize="small" />
                </IconButton>
              </span>
            </Tooltip>
            <Tooltip title="Альбом (можно перетащить на карту)" placement="right">
              <span>
                <IconButton
                  size="small"
                  draggable
                  onDragStart={(e) => { e.dataTransfer.setData("application/x-trip-tool", "album"); e.dataTransfer.effectAllowed = "copy"; }}
                  onClick={p.onOpenAlbum}
                  aria-label="Альбом"
                  sx={{ width: 40, height: 40, ...MAP_OVERLAY_BUTTON_SX, cursor: "grab" }}
                >
                  <PhotoLibraryOutlinedIcon fontSize="small" />
                </IconButton>
              </span>
            </Tooltip>
            <Tooltip title="Заметка (можно перетащить на карту)" placement="right">
              <span>
                <IconButton
                  size="small"
                  draggable
                  onDragStart={(e) => { e.dataTransfer.setData("application/x-trip-tool", "note"); e.dataTransfer.effectAllowed = "copy"; }}
                  onClick={p.onOpenNotes ?? p.onOpenDescription}
                  aria-label="Заметка"
                  sx={{ width: 40, height: 40, ...MAP_OVERLAY_BUTTON_SX, cursor: "grab" }}
                >
                  <MenuBookOutlinedIcon fontSize="small" />
                </IconButton>
              </span>
            </Tooltip>
          </Box>
          <Box sx={{ pointerEvents: "auto" }}>
            <Tooltip title={toolsOpen ? "Скрыть меню" : "Показать меню"} placement="right">
              <IconButton
                size="small"
                onClick={() => setToolsOpen((v) => !v)}
                aria-label={toolsOpen ? "Скрыть меню" : "Показать меню"}
                sx={{ width: 28, height: 28, mt: 0.5, ...MAP_OVERLAY_BUTTON_SX }}
              >
                {toolsOpen ? <ChevronLeftIcon fontSize="small" /> : <ChevronRightIcon fontSize="small" />}
              </IconButton>
            </Tooltip>
          </Box>
        </Box>
        <MapContainer className="trip-map" center={p.center} zoom={p.mapZoom} style={{ height: "100%", width: "100%", borderRadius: 8 }}>
          <BaseMapLayers />
          <InvalidateSizeOnChange w={p.mapBox.w} h={p.mapBox.h} />
          <TripRouteMapView
            onMapReady={(m) => { mapRef.current = m; }}
            toolMarkers={p.toolMarkers}
            onToolMarkerClick={p.onToolMarkerClick}
            onDeleteToolMarker={p.onDeleteToolMarker}
            onAddPhotoToMarker={p.onAddPhotoToMarker}
            onOpenPhotoMarker={p.onOpenPhotoMarker}
            onOpenAlbumMarker={p.onOpenAlbumMarker}
            focusedToolMarkerId={p.focusedToolMarkerId}
            focusedToolMarkerNonce={p.focusedToolMarkerNonce}
            center={p.center}
            zoom={p.mapZoom}
            fitKey={String(p.id ?? "")}
            bindMediaId={p.bindMediaId}
            onPickMap={p.onPickMap}
            isDrawingRoute={p.isDrawingRoute}
            onAddDrawPoint={p.onAddDrawPoint}
            onUpdateDrawPoint={p.onUpdateDrawPoint}
            drawnPoints={p.drawnPoints}
            routePoints={p.routePoints}
            showRoutePoints={p.showRoutePoints}
            downsampledRoutePoints={p.downsampledRoutePoints}
            mediaWithCoords={p.mediaWithCoords}
            base={p.base}
            onUnbind={p.onUnbind}
            setActionError={p.setActionError}
            loadData={p.loadData}
            canEdit={p.isOwner}
            routeSegments={p.routeSegments}
            selectedMainIdxs={p.selectedMainIdxs}
            onSegmentClick={p.onSegmentClick}
            focusedSegmentId={p.focusedSegmentId}
          />
        </MapContainer>
        <CompassOverlay position="bottom-left" />
        <RouteInfoMenu
          distanceKm={p.routeDistanceKm ?? 0}
          segments={p.segmentInfos ?? []}
          focusedSegmentId={p.focusedSegmentId ?? null}
          onFocusSegment={(id) => p.onFocusSegment?.(id)}
        />
        <div
          style={{ position: "absolute", right: 4, bottom: 4, width: 16, height: 16, cursor: "nwse-resize", background: "linear-gradient(135deg, transparent 50%, #666 50%)", borderRadius: 2, zIndex: 1000 }}
          onMouseDown={p.startResize}
          title="Изменить размер карты"
        />
      </div>
      {p.isOwner && p.isDrawingRoute && (
        <div style={{ marginTop: 10, padding: 12, border: "1px solid #9bbad1", borderRadius: 10, background: "#E5F0FA" }}>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", marginBottom: 10 }}>
            <label style={{ display: "flex", gap: 6, alignItems: "center", fontSize: 13, color: "#1a2b3c" }}>
              <Checkbox size="small" checked={p.useRoadRouting} onChange={(e) => p.setUseRoadRouting(e.target.checked)} />
              Прокладывать по дорогам (OSRM, опционально)
            </label>
            {p.routingBusy && <span style={{ color: "#5b6a75" }}>Прокладываю маршрут по дорогам...</span>}
          </div>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            <input
              value={placeQuery}
              onChange={(e) => setPlaceQuery(e.target.value)}
              placeholder="Населённый пункт / место (например: Рязань)"
              style={{ flex: "1 1 260px", padding: "8px 10px", borderRadius: 8, border: "1px solid #9bbad1", background: "#F7FBFF", color: "#1a2b3c" }}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void doSearchPlace(); } }}
            />
            <AppButton size="small" variant="outlined" onClick={() => void doSearchPlace()} disabled={placeBusy}>
              {placeBusy ? "Поиск..." : "Найти"}
            </AppButton>
          </div>
          {placeError && <div style={{ color: "#b00020", marginTop: 6, fontSize: 13 }}>{placeError}</div>}
          {placeResults.length > 0 && (
            <div style={{ marginTop: 6, background: "#F7FBFF", border: "1px solid #9bbad1", borderRadius: 6, maxHeight: 180, overflowY: "auto" }}>
              {placeResults.map((r, i) => (
                <button
                  key={`${r.lat}-${r.lng}-${i}`}
                  type="button"
                  onClick={() => addPlace(r)}
                  style={{ display: "block", width: "100%", textAlign: "left", padding: "8px 10px", border: "none", borderBottom: "1px solid #d7e4ee", background: "transparent", cursor: "pointer", color: "#1a2b3c" }}
                  title="Добавить точку маршрута"
                >
                  {r.displayName}
                </button>
              ))}
            </div>
          )}
          <div style={{ fontSize: 12, color: "#5b6a75", marginTop: 8, lineHeight: 1.35 }}>
            Можно добавить точку кликом по карте или поиском населённого пункта. Режим «по дорогам» выключен по умолчанию.
          </div>
        </div>
      )}
      </div>

      {p.isOwner && p.isDrawingRoute && (
        <div style={{ padding: 12, border: "1px solid #9bbad1", borderRadius: 10, background: "#E5F0FA", width: 340, minWidth: 300, maxWidth: 380, boxSizing: "border-box", ...(panelFitsLeft
          ? { position: "absolute" as const, right: "calc(100% + 12px)", top: 0, zIndex: 1200, boxShadow: "0 8px 24px rgba(0,0,0,0.12)", maxHeight: "calc(100vh - 160px)", overflowY: "auto" as const }
          : { position: "relative" as const, flex: "0 0 340px", order: 1, alignSelf: "flex-start" as const, maxHeight: "calc(100vh - 160px)", overflowY: "auto" as const }) }}>

          {(p.isDrawingRoute || p.drawnPoints.length > 0) && (
            <div>
              <div style={{ fontSize: 14, fontWeight: 600, color: "#1a2b3c", lineHeight: 1.3 }}>Нарисовано точек: {p.drawnPoints.length}</div>
              <div style={{ fontSize: 12, color: "#5b6a75", marginTop: 2 }}>Длина: ~{p.drawnDistanceKm.toFixed(2)} км</div>
              {p.isDrawingRoute && <div style={{ fontSize: 12, color: "#5b6a75", marginTop: 6, lineHeight: 1.35 }}>Кликайте по карте, чтобы добавить точки. Нажмите «Закончить», когда готово.</div>}

              {(() => {
                const mainPoints = p.drawnPoints.map((pt, idx) => ({ pt, idx })).filter(x => x.pt.manual);
                const selected = new Set(p.selectedMainIdxs || []);
                if (mainPoints.length === 0) {
                  return (
                    <div style={{ marginTop: 10 }}>
                      {(p.routeSegments?.length || 0) > 0 && (
                        <div style={{ marginTop: 6, display: "flex", gap: 6, flexWrap: "wrap" }}>
                          {p.routeSegments!.map((seg, i) => (
                            <span key={seg.id} style={{ display: "inline-flex", alignItems: "center", gap: 6, padding: "2px 8px", border: "1px solid #9bbad1", borderRadius: 12, background: "#F7FBFF", fontSize: 12 }}>
                              <span style={{ width: 10, height: 10, borderRadius: 2, background: seg.color, display: "inline-block" }} />
                              <button type="button" onClick={() => p.onSegmentClick?.(seg.id)} style={{ padding: 0, border: 'none', background: 'transparent', cursor: 'pointer', color: '#1a2b3c' }}>
                                Отрезок {i + 1} ({seg.pointIdxs.length} точ.){seg.comment ? " 💬" : ""}
                              </button>
                              <AppButton size="small" variant="text" color="error" aria-label={`Удалить отрезок ${i + 1}`} onClick={() => p.onDeleteRouteSegment?.(seg.id)} sx={{ minWidth: 24, px: 0.5, py: 0 }}>x</AppButton>
                            </span>
                          ))}
                        </div>
                      )}
                      <div style={{ fontSize: 12, color: "#5b6a75", marginTop: 4 }}>Основных точек с меткой нет. Добавьте точки через поиск/карту — они появятся в списке.</div>
                    </div>
                  );
                }
                return (
                  <div style={{ marginTop: 8 }}>
                    <div style={{ marginTop: 12, marginBottom: 8, fontSize: 14, fontWeight: 600, color: "#1a2b3c" }}>Основные точки маршрута ({mainPoints.length})</div>
                    <div style={{ maxHeight: 280, overflowY: "auto", background: "#F7FBFF", border: "1px solid #9bbad1", borderRadius: 8, padding: 6 }}>
                      {mainPoints.map((item, i) => {
                        const next = mainPoints[i + 1];
                        const dist = next ? haversineKm(item.pt, next.pt) : null;
                        const checked = selected.has(item.idx);
                        const segs = (p.routeSegments || []).map((seg:any) => {
                          const idxs = (seg.point_idxs || seg.pointIdxs || []).map((n:any)=>Number(n)).filter((n:number)=>Number.isFinite(n)).sort((a:number,b:number)=>a-b);
                          return { color: seg.color as string, idxs, isStart: idxs[0] === item.idx, isEnd: idxs[idxs.length-1] === item.idx, includes: idxs.includes(item.idx) };
                        }).filter((s:any) => s.includes);
                        const startSegs = segs.filter((s:any)=>s.isStart);
                        const endSegs = segs.filter((s:any)=>s.isEnd);
                        const roleSegs = segs.filter((s:any) => s.isStart || s.isEnd);
                        let bg: string | undefined = undefined;
                        if (checked) {
                          bg = "rgba(183,215,239,0.35)";
                        } else if (roleSegs.length >= 2) {
                          // split: top = end-segment color, bottom = start-segment color (per spec)
                          const topSeg = endSegs[0] || roleSegs[0];
                          const bottomSeg = startSegs[0] || roleSegs.find((s:any)=>s !== topSeg) || roleSegs[0];
                          const topColor = topSeg.color + "88";
                          const bottomColor = bottomSeg.color + "88";
                          bg = `linear-gradient(to bottom, ${topColor} 0%, ${topColor} 50%, ${bottomColor} 50%, ${bottomColor} 100%)`;
                        } else if (segs.length > 0) {
                          const c = (endSegs[0] || startSegs[0] || segs[0]).color;
                          bg = `${c}33`;
                        }
                        const borderColor = (startSegs[0] || endSegs[0] || segs[0])?.color || "#c5d9ea";
                        return (
                          <div key={`${item.idx}-${item.pt.lat}-${item.pt.lng}`} style={{ padding: "6px 8px", marginBottom: 6, border: "1px solid #9bbad1", borderRadius: 8, background: bg || "#fff", borderLeft: `5px solid ${borderColor}`, boxShadow: "0 1px 2px rgba(0,0,0,0.04)" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0 }}>
                              <Checkbox size="small" checked={checked} onChange={() => p.onToggleMainPoint?.(item.idx)} sx={{ p: 0.5 }} />
                              <div style={{ fontSize: 12, lineHeight: 1.3, minWidth: 0, flex: 1, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", color: "#1a2b3c" }}>
                                <b>{i + 1}.</b> {item.pt.label || `Точка ${item.idx + 1}`} <span style={{ color: "#5b6a75" }}>({item.pt.lat.toFixed(4)}, {item.pt.lng.toFixed(4)})</span>
                              </div>
                            </div>
                            <div style={{ display: "flex", alignItems: "center", gap: 8, marginLeft: 32, marginTop: 4 }}>
                              <div style={{ fontSize: 11, color: "#5b6a75", flex: 1, minWidth: 0, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                                {dist !== null ? `↓ ~${dist.toFixed(2)} км до следующей` : "Конечная точка"}
                              </div>
                              <div style={{ display: "flex", gap: 2, flexShrink: 0 }}>
                                <AppButton size="small" variant="text" sx={{ minWidth: 28, minHeight: 28, px: 0.25, py: 0, fontSize: 13, lineHeight: 1.2 }} onClick={() => p.onMoveDrawPoint(item.idx, -1)} title="Переместить вверх">↑</AppButton>
                                <AppButton size="small" variant="text" sx={{ minWidth: 28, minHeight: 28, px: 0.25, py: 0, fontSize: 13, lineHeight: 1.2 }} onClick={() => p.onMoveDrawPoint(item.idx, 1)} title="Переместить вниз">↓</AppButton>
                                <AppButton size="small" variant="text" color="error" sx={{ minWidth: 0, minHeight: 28, px: 0.75, py: 0, fontSize: 11, lineHeight: 1.2 }} onClick={() => p.onDeleteDrawPoint(item.idx)} title="Удалить точку">Удалить</AppButton>
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                    <div style={{ marginTop: 10, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                      <AppButton size="small" variant="outlined" onClick={() => p.onCreateRouteSegment?.()} disabled={(p.selectedMainIdxs?.length || 0) < 2}>Создать отрезок</AppButton>
                      <span style={{ fontSize: 12, color: "#5b6a75", lineHeight: 1.35 }}>Выберите 2+ точки и создайте цветной отрезок.</span>
                    </div>
                    {(p.routeSegments?.length || 0) > 0 && (
                      <div style={{ marginTop: 6, display: "flex", gap: 6, flexWrap: "wrap" }}>
                        {p.routeSegments!.map((seg, i) => (
                          <span key={seg.id} style={{ display: "inline-flex", alignItems: "center", gap: 6, padding: "2px 8px", border: "1px solid #9bbad1", borderRadius: 12, background: "#F7FBFF", fontSize: 12 }}>
                            <span style={{ width: 10, height: 10, borderRadius: 2, background: seg.color, display: "inline-block" }} />
                            <button type="button" onClick={() => p.onSegmentClick?.(seg.id)} style={{ padding: 0, border: 'none', background: 'transparent', cursor: 'pointer', color: '#1a2b3c' }}>
                              Отрезок {i + 1} ({seg.pointIdxs.length} точ.){seg.comment ? " 💬" : ""}
                            </button>
                            <AppButton size="small" variant="text" color="error" aria-label={`Удалить отрезок ${i + 1}`} onClick={() => p.onDeleteRouteSegment?.(seg.id)} sx={{ minWidth: 24, px: 0.5, py: 0 }}>x</AppButton>
                          </span>
                        ))}
                      </div>
                    )}
                    <div style={{ fontSize: 12, color: "#5b6a75", marginTop: 8, lineHeight: 1.35 }}>Перенести точку можно стрелками (порядок) или перетаскиванием маркера на карте.</div>
                  </div>
                );
              })()}

              {!p.isDrawingRoute && p.drawnPoints.length === 1 && (
                <div style={{ marginTop: 8, fontSize: 12, color: "#5b6a75" }}>Добавьте минимум 2 точки для сохранения маршрута.</div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
