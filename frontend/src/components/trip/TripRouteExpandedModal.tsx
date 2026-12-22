import { MapContainer } from "react-leaflet";
import { BaseMapLayers } from "../map/BaseMapLayers";
import { CompassOverlay } from "../map/CompassOverlay";
import { TripRouteMapView } from "./TripRouteMapView";
import { RouteInfoMenu, type SegmentInfo } from "./RouteInfoMenu";
import { AppButton } from "../ui";

type RoutePoint = { lat: number; lng: number; elevation?: number | null; time?: string | null; label?: string | null; manual?: boolean };

type Props = {
  center: [number, number];
  mapZoom: number;
  id?: string;
  isOwner: boolean;
  isDrawingRoute: boolean;
  routePoints: RoutePoint[];
  drawnPoints: RoutePoint[];
  showRoutePoints: boolean;
  downsampledRoutePoints: RoutePoint[];
  mediaWithCoords: any[];
  base: string;
  bindMediaId: string | null;
  drawnDistanceKm: number;
  onPickMap: (lat: number, lng: number) => void;
  onAddDrawPoint: (lat: number, lng: number, label?: string | null) => void;
  onUpdateDrawPoint: (idx: number, lat: number, lng: number) => void;
  onUnbind: (id: string) => Promise<void>;
  setActionError: (v: string | null) => void;
  loadData: (opts?: { silent?: boolean }) => Promise<void>;
  startDrawingRoute: () => void;
  finishDrawingRoute: () => void | Promise<void>;
  clearDrawnRoute: () => void;
  undoLastDrawnPoint: () => void;
  onClose: () => void;
  routeSegments?: {id:string;color:string;pointIdxs:number[];comment?:string}[];
  selectedMainIdxs?: number[];
  onSegmentClick?: (id: string) => void;
  focusedSegmentId?: string | null;
  onFocusSegment?: (id: string | null) => void;
  routeDistanceKm?: number;
  segmentInfos?: SegmentInfo[];
};

export function TripRouteExpandedModal(p: Props) {
  return (
    <div style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.45)", zIndex: 2000, display: "flex", alignItems: "center", justifyContent: "center", padding: 16 }} onClick={p.onClose}>
      <div style={{ position: "relative", width: "95vw", height: "90vh", background: "#E5F0FA", borderRadius: 12, overflow: "hidden", boxShadow: "0 8px 32px rgba(0,0,0,0.3)" }} onClick={(e) => e.stopPropagation()}>
        <div style={{ position: "absolute", top: 8, right: 8, zIndex: 2001, display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
          {p.isOwner && (!p.isDrawingRoute ? (
            <AppButton size="small" variant="outlined" onClick={p.startDrawingRoute} sx={{ bgcolor: "rgba(255,255,255,0.30)", color: "#1a2b3c", border: "1px solid rgba(26,43,60,0.35)", boxShadow: "none", backdropFilter: "blur(2px)", "&:hover": { bgcolor: "rgba(255,255,255,0.55)", borderColor: "rgba(26,43,60,0.5)" } }}>
              {p.routePoints.length > 0 ? "Изменить маршрут" : "Нарисовать маршрут"}
            </AppButton>
          ) : (
            <>
              <AppButton size="small" variant="contained" onClick={p.finishDrawingRoute}>Закончить</AppButton>
              {p.drawnPoints.length > 0 && (
                <AppButton size="small" variant="outlined" onClick={p.undoLastDrawnPoint}>Отменить шаг</AppButton>
              )}
              <AppButton size="small" variant="outlined" color="error" onClick={p.clearDrawnRoute}>Очистить</AppButton>
            </>
          ))}
          <AppButton size="small" variant="outlined" onClick={p.onClose} sx={{ bgcolor: "rgba(255,255,255,0.30)", color: "#1a2b3c", border: "1px solid rgba(26,43,60,0.35)", boxShadow: "none", backdropFilter: "blur(2px)", "&:hover": { bgcolor: "rgba(255,255,255,0.55)", borderColor: "rgba(26,43,60,0.5)" } }}>Свернуть</AppButton>
        </div>
        <MapContainer className="trip-map" center={p.center} zoom={p.mapZoom} style={{ height: "100%", width: "100%" }}>
          <BaseMapLayers />
          <TripRouteMapView
            center={p.center} zoom={p.mapZoom} fitKey={String(p.id ?? "")} bindMediaId={p.bindMediaId}
            onPickMap={p.onPickMap} isDrawingRoute={p.isDrawingRoute} onAddDrawPoint={p.onAddDrawPoint}
            onUpdateDrawPoint={p.onUpdateDrawPoint} drawnPoints={p.drawnPoints} routePoints={p.routePoints}
            showRoutePoints={p.showRoutePoints} downsampledRoutePoints={p.downsampledRoutePoints}
            mediaWithCoords={p.mediaWithCoords} base={p.base} onUnbind={p.onUnbind}
            setActionError={p.setActionError} loadData={p.loadData} canEdit={p.isOwner}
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
        {p.isOwner && (p.isDrawingRoute || p.drawnPoints.length > 0) && (
          <div style={{ position: "absolute", bottom: 8, left: 8, right: 8, background: "rgba(255,255,255,0.95)", borderRadius: 8, padding: 8, fontSize: 13, zIndex: 2001 }}>
            <div>Нарисовано точек: {p.drawnPoints.length}, длина: ~{p.drawnDistanceKm.toFixed(2)} км</div>
            {p.isDrawingRoute && <div style={{ fontSize: 12, color: "#666", marginTop: 4 }}>Кликайте по карте, чтобы добавить точки. Нажмите «Закончить» когда готово.</div>}
          </div>
        )}
      </div>
    </div>
  );
}
