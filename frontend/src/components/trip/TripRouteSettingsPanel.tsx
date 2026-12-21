type RoutePoint = { lat: number; lng: number };
type TripLike = { route_format?: string | null } | null;
type Info = { count: number; distanceKm: number; format: string } | null;

export function TripRouteSettingsPanel(props: {
  trip: TripLike;
  isOwner: boolean;
  uploadingRoute: boolean;
  routeError: string | null;
  routeInfoDisplay: Info;
  routePoints: RoutePoint[];
  showRoutePoints: boolean;
  downsampledRoutePoints: RoutePoint[];
  onUploadRoute: (e: React.ChangeEvent<HTMLInputElement>) => void;
  setShowRoutePoints: (v: boolean) => void;
  actionError: string | null;
  isDrawingRoute?: boolean;
}) {
  const { trip, isOwner, uploadingRoute, routeError, routeInfoDisplay, routePoints, showRoutePoints, downsampledRoutePoints, onUploadRoute, setShowRoutePoints, actionError } = props;
  return (
    <details style={{ marginBottom: 16 }}>
      <summary style={{ cursor: "pointer", fontWeight: 600 }}>Настройки маршрута</summary>
      <div style={{ marginTop: 8 }}>
        <p>Формат маршрута: {trip?.route_format || "—"}</p>
        <div style={{ marginBottom: 12 }}>
          {isOwner && (
            <label>
              Добавить данные маршрута (.gpx/.kml/.tcx):{" "}
              <input type="file" accept=".gpx,.kml,.tcx,application/gpx+xml,application/vnd.google-earth.kml+xml,application/xml,text/xml" onChange={onUploadRoute} disabled={uploadingRoute} />
            </label>
          )}
          {uploadingRoute && <span style={{ marginLeft: 8 }}>Загрузка маршрута...</span>}
          {routeError && <p style={{ color: "crimson" }}>{routeError}</p>}
          {routeInfoDisplay && (
            <p style={{ marginTop: 4 }}>
              Точек маршрута: {routeInfoDisplay.count}, ~{routeInfoDisplay.distanceKm.toFixed(2)} км (формат {routeInfoDisplay.format})
            </p>
          )}
          {routePoints.length > 0 && !props.isDrawingRoute && (
            <label style={{ display: "block", marginTop: 4 }}>
              <input
                type="checkbox"
                checked={showRoutePoints}
                onChange={(e) => setShowRoutePoints(e.target.checked)}
              />{" "}
              Показывать точки маршрута (не чаще 1 на км, показано {downsampledRoutePoints.length})
            </label>
          )}
        </div>
        {actionError && <p style={{ color: "crimson" }}>{actionError}</p>}
      </div>
    </details>
  );
}
