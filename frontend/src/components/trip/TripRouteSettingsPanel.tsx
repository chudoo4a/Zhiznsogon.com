import type { ReactNode } from "react";
import { Box, Checkbox, FormControlLabel, Typography } from "@mui/material";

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
  visibilityControl?: ReactNode;
  mapWidth?: number;
}) {
  const { trip, isOwner, uploadingRoute, routeError, routeInfoDisplay, routePoints, showRoutePoints, downsampledRoutePoints, onUploadRoute, setShowRoutePoints, actionError } = props;
  return (
    <Box component="details" sx={{ mb: 2, width: { xs: "100%", md: props.mapWidth ? `${Math.round(props.mapWidth)}px` : "100%" }, maxWidth: "100%" }}>
      <Box component="summary" sx={{ cursor: "pointer", fontWeight: 600, listStylePosition: "inside" }}>
        <Box component="span" sx={{ display: "inline-flex", alignItems: "center", justifyContent: "space-between", gap: 2, flexWrap: "wrap", verticalAlign: "middle", width: "calc(100% - 24px)" }}>
          <span>Настройки маршрута</span>
          {props.visibilityControl ? <Box component="span" sx={{ fontWeight: 400, ml: "auto" }} onClick={(e) => { e.preventDefault(); e.stopPropagation(); }}>{props.visibilityControl}</Box> : null}
        </Box>
      </Box>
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
          {routeError && <Typography color="error" sx={{ mt: 0.5 }}>{routeError}</Typography>}
          {routeInfoDisplay && (
            <Typography sx={{ mt: 0.5 }}>
              Точек маршрута: {routeInfoDisplay.count}, ~{routeInfoDisplay.distanceKm.toFixed(2)} км (формат {routeInfoDisplay.format})
            </Typography>
          )}
          {routePoints.length > 0 && !props.isDrawingRoute && (
            <FormControlLabel
              sx={{ mt: 0.5, ml: 0 }}
              control={<Checkbox size="small" checked={showRoutePoints} onChange={(e) => setShowRoutePoints(e.target.checked)} />}
              label={<Typography component="span">Показывать точки маршрута (не чаще 1 на км, показано {downsampledRoutePoints.length})</Typography>}
            />
          )}
        </Box>
        {actionError && <Typography color="error">{actionError}</Typography>}
      </Box>
    </Box>
  );
}
