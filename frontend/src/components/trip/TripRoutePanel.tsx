import { MapContainer } from "react-leaflet";
import { BaseMapLayers } from "../map/BaseMapLayers";
import { CompassOverlay } from "../map/CompassOverlay";
import { InvalidateSizeOnChange } from "./TripMapHelpers";
import { TripRouteMapView } from "./TripRouteMapView";

type RoutePoint = { lat: number; lng: number; elevation?: number | null; time?: string | null };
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
  onPickMap: (lat: number, lng: number) => void;
  onAddDrawPoint: (lat: number, lng: number) => void;
  onUpdateDrawPoint: (idx: number, lat: number, lng: number) => void;
  onUnbind: (id: string) => Promise<void>;
  setActionError: (v: string | null) => void;
  loadData: (opts?: { silent?: boolean }) => Promise<void>;
  startDrawingRoute: () => void;
  finishDrawingRoute: () => void;
  clearDrawnRoute: () => void;
  undoLastDrawnPoint: () => void;
  saveDrawnRoute: () => void;
  restoreOriginalRoute: () => void;
  setMapExpanded: (v: boolean) => void;
  startResize: (e: React.MouseEvent) => void;
  hasOriginalRoute: boolean;
};

export function TripRoutePanel(p: Props) {
  return (
    <div style={{ marginBottom: 8 }}>
      <div style={{ position: "relative", height: p.mapBox.h, width: p.mapBox.w, minWidth: 320, minHeight: 260, maxWidth: "calc(100vw - 48px)", border: "1px solid #9bbad1", borderRadius: 8 }}>
        <div style={{ position: "absolute", top: 8, right: 8, zIndex: 1000, display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
          {p.isOwner && (!p.isDrawingRoute ? (
            <>
              <button type="button" onClick={p.startDrawingRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #9bbad1", background: "#E5F0FA", cursor: "pointer" }}>
                {p.routePoints.length > 0 ? "Изменить маршрут" : "Нарисовать маршрут"}
              </button>
              {p.hasOriginalRoute && (
                <button type="button" onClick={() => void p.restoreOriginalRoute()} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #9bbad1", background: "#E5F0FA", cursor: "pointer" }}>
                  Восстановить исходный
                </button>
              )}
            </>
          ) : (
            <>
              <button type="button" onClick={p.finishDrawingRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #6a1b9a", background: "#6a1b9a", color: "#fff", cursor: "pointer" }}>
                Закончить
              </button>
              {p.drawnPoints.length > 0 && (
                <button type="button" onClick={p.undoLastDrawnPoint} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #9bbad1", background: "#E5F0FA", cursor: "pointer" }}>
                  Отменить точку
                </button>
              )}
              <button type="button" onClick={p.clearDrawnRoute} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #9bbad1", background: "#E5F0FA", cursor: "pointer" }}>
                Очистить
              </button>
            </>
          ))}
          <button type="button" onClick={() => p.setMapExpanded(true)} style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #9bbad1", background: "#E5F0FA", cursor: "pointer" }}>
            Развернуть
          </button>
        </div>
        <MapContainer className="trip-map" center={p.center} zoom={p.mapZoom} style={{ height: "100%", width: "100%", borderRadius: 8 }}>
          <BaseMapLayers />
          <InvalidateSizeOnChange w={p.mapBox.w} h={p.mapBox.h} />
          <TripRouteMapView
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
          />
        </MapContainer>
        <CompassOverlay position="bottom-left" />
        <div
          style={{ position: "absolute", right: 4, bottom: 4, width: 16, height: 16, cursor: "nwse-resize", background: "linear-gradient(135deg, transparent 50%, #666 50%)", borderRadius: 2, zIndex: 1000 }}
          onMouseDown={p.startResize}
          title="Изменить размер карты"
        />
      </div>
      {p.isOwner && (p.isDrawingRoute || p.drawnPoints.length > 0) && (
        <div style={{ marginTop: 8, padding: 8, border: "1px solid #9bbad1", borderRadius: 8, background: "#E5F0FA" }}>
          <div>Нарисовано точек: {p.drawnPoints.length}, длина: ~{p.drawnDistanceKm.toFixed(2)} км</div>
          {p.drawnPoints.length >= 2 && !p.isDrawingRoute && (
            <div style={{ marginTop: 6, display: "flex", gap: 8 }}>
              <button type="button" onClick={() => void p.saveDrawnRoute()} style={{ padding: "4px 10px" }}>Сохранить маршрут</button>
              <button type="button" onClick={p.clearDrawnRoute} style={{ padding: "4px 10px" }}>Очистить</button>
            </div>
          )}
          {p.isDrawingRoute && <div style={{ fontSize: 12, color: "#666", marginTop: 4 }}>Кликайте по карте, чтобы добавить точки. Нажмите «Закончить» когда готово.</div>}
        </div>
      )}
    </div>
  );
}
