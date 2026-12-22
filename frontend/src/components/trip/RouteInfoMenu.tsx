import { useState } from "react";
import { Box, Typography } from "@mui/material";
import { AppButton, MAP_OVERLAY_BUTTON_SX } from "../ui";

export type SegmentInfo = {
  id: string;
  idx: number;
  color: string;
  distanceKm: number;
  gapBeforeKm: number | null;
  pointCount: number;
};

type Props = {
  distanceKm: number;
  segments: SegmentInfo[];
  focusedSegmentId: string | null;
  onFocusSegment: (id: string | null) => void;
};

export function RouteInfoMenu({ distanceKm, segments, focusedSegmentId, onFocusSegment }: Props) {
  const [open, setOpen] = useState(false);
  return (
    <Box sx={{ position: "absolute", right: 10, bottom: 10, zIndex: 1200, "@media print": { display: "none" } }}>
      {open && (
        <Box sx={{ width: { xs: "min(240px, calc(100vw - 40px))", sm: 256 }, maxHeight: "50vh", overflowY: "auto", p: 1.25, mb: 0.75, borderRadius: 2, bgcolor: "rgba(229,240,250,0.78)", border: "1px solid rgba(155,186,209,0.95)", boxShadow: "0 8px 24px rgba(0,0,0,0.18)", backdropFilter: "blur(4px)" }}>
          <Typography sx={{ fontWeight: 700, mb: 0.5, color: "#1a2b3c" }}>Маршрут</Typography>
          <Typography variant="body2" sx={{ color: "#1a2b3c" }}>
            Общая дистанция: <strong>{distanceKm.toFixed(2)} км</strong>
          </Typography>
          {segments.length > 0 ? (
            <Box sx={{ mt: 1 }}>
              <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5, color: "#1a2b3c" }}>Отрезки</Typography>
              {segments.map((seg) => (
                <Box key={seg.id}>
                  {seg.gapBeforeKm != null && seg.gapBeforeKm > 0.01 && (
                    <Typography variant="caption" sx={{ display: "block", pl: 1, py: 0.25, color: "#5b6a75" }}>
                      ↕ между отрезками: {seg.gapBeforeKm.toFixed(2)} км
                    </Typography>
                  )}
                  <Box
                    onClick={() => onFocusSegment(focusedSegmentId === seg.id ? null : seg.id)}
                    sx={{ display: "flex", alignItems: "center", gap: 1, px: 0.75, py: 0.5, borderRadius: 1, cursor: "pointer", bgcolor: focusedSegmentId === seg.id ? "rgba(183,215,239,0.45)" : "transparent", "&:hover": { bgcolor: "rgba(183,215,239,0.25)" } }}
                  >
                    <Box sx={{ width: 12, height: 12, borderRadius: 0.5, bgcolor: seg.color, border: "1px solid rgba(0,0,0,0.15)", flexShrink: 0 }} />
                    <Box sx={{ minWidth: 0 }}>
                      <Typography variant="body2" sx={{ color: "#1a2b3c", lineHeight: 1.2 }}>
                        Отрезок {seg.idx + 1}: {seg.distanceKm.toFixed(2)} км
                      </Typography>
                      <Typography variant="caption" sx={{ color: "#5b6a75" }}>
                        {seg.pointCount} точек{focusedSegmentId === seg.id ? " • показан на карте" : ""}
                      </Typography>
                    </Box>
                  </Box>
                </Box>
              ))}
              {focusedSegmentId && (
                <AppButton size="small" variant="text" sx={{ mt: 0.5 }} onClick={() => onFocusSegment(null)}>
                  Показать весь маршрут
                </AppButton>
              )}
            </Box>
          ) : (
            <Typography variant="caption" sx={{ display: "block", mt: 0.75, color: "#5b6a75" }}>Отрезков нет</Typography>
          )}
        </Box>
      )}
      <Box sx={{ display: "flex", justifyContent: "flex-end" }}>
        <AppButton size="small" variant="outlined" onClick={() => setOpen((v) => !v)} sx={{ ...MAP_OVERLAY_BUTTON_SX, minWidth: 132 }}>
          {open ? "Скрыть инфо" : "Инфо маршрута"}
        </AppButton>
      </Box>
    </Box>
  );
}
