import { Box, Typography } from "@mui/material";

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
    <Box component="details" sx={{ mb: 2 }}>
      <Box component="summary" sx={{ cursor: "pointer", fontWeight: 600 }}>Настройки маршрута</Box>
      <Box sx={{ mt: 1 }}>
        <Typography sx={{ mb: 1 }}>Формат маршрута: {trip?.route_format || "—"}</Typography>
        <Box sx={{ mb: 1.5 }}>
          {isOwner && (
            <Box component="label" sx={{ display: "inline-flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}>
              <Typography component="span">Добавить данные маршрута (.gpx/.kml/.tcx):</Typography>
              <input type="file" accept=".gpx,.kml,.tcx,application/gpx+xml,application/vnd.google-earth.kml+xml,application/xml,text/xml" onChange={onUploadRoute} disabled={uploadingRoute} />
            </Box>
          )}
          {uploadingRoute && <Typography component="span" sx={{ ml: 1 }}>Загрузка маршрута...</Typography>}
          {routeError && <Typography sx={{ color: "crimson", mt: 0.5 }}>{routeError}</Typography>}
          {routeInfoDisplay && (
            <Typography sx={{ mt: 0.5 }}>
              Точек маршрута: {routeInfoDisplay.count}, ~{routeInfoDisplay.distanceKm.toFixed(2)} км (формат {routeInfoDisplay.format})
            </Typography>
          )}
          {routePoints.length > 0 && !props.isDrawingRoute && (
            <Box component="label" sx={{ display: "flex", alignItems: "center", gap: 1, mt: 0.5 }}>
              <input
                type="checkbox"
                checked={showRoutePoints}
                onChange={(e) => setShowRoutePoints(e.target.checked)}
              />
              <Typography component="span">Показывать точки маршрута (не чаще 1 на км, показано {downsampledRoutePoints.length})</Typography>
            </Box>
          )}
        </Box>
        {actionError && <Typography sx={{ color: "crimson" }}>{actionError}</Typography>}
      </Box>
    </Box>
  );
}
