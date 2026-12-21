import { Box, Typography } from "@mui/material";
import { AppButton } from "../ui";
import { Link as RouterLink } from "react-router-dom";

type Rating = { avg_rating: number | null; ratings_count: number };

export function WallTripCardView(props: {
  tripId: string;
  name: string;
  description: string;
  cover: string | null;
  rating?: Rating | null;
  unlocked: boolean;
  width: number;
  height: number;
  opacity: number;
  bgStyle: React.CSSProperties;
  titleFontSize: (name: string, w: number, h: number) => number;
  bodyFontSize: (w: number, h: number) => number;
  renderDescription: (text: string) => React.ReactNode;
  shortDescription: (text: string, maxLen: number) => string;
  onOpenEdit: () => void;
  wallView?: "board" | "list" | "grid";
}) {
  const { tripId, name, description, cover, rating, unlocked, width, height, bgStyle, opacity, titleFontSize, bodyFontSize, renderDescription, shortDescription, onOpenEdit, wallView } = props;
  return (
    <>
      <Box sx={{ position: "absolute", inset: 0, zIndex: 0, pointerEvents: "none", opacity, ...bgStyle }} />
      {rating && rating.ratings_count > 0 && (
        <Box sx={{ position: "absolute", top: 8, right: 10, zIndex: 6, fontSize: 11, color: "#6a5a2a", bgcolor: "rgba(255,248,225,0.92)", border: "1px solid #eadca8", borderRadius: 10, px: 0.9, py: 0.35, lineHeight: 1.2, pointerEvents: "none", textAlign: "right" }}>
          <Box>{"★".repeat(Math.round(rating.avg_rating || 0))}<Box component="span" sx={{ ml: 0.5, color: "#7a6a45" }}>{(rating.avg_rating || 0).toFixed(1)}</Box></Box>
          <Box sx={{ fontSize: 9, color: "#7a6a45", mt: 0.15 }}>голосов: {rating.ratings_count}</Box>
        </Box>
      )}
      <Box sx={{ position: "relative", zIndex: 2, height: "100%", display: "flex", flexDirection: "column", pointerEvents: unlocked ? "none" : "auto" }}>
        <Box sx={{ display: "flow-root", minHeight: 0, overflow: "hidden", flex: 1 }}>
          <Box sx={{ float: "left", width: Math.max(72, Math.min(120, width * 0.32)), height: Math.max(72, Math.min(120, width * 0.32)), mr: 1.25, mb: 0.75, borderRadius: 3, overflow: "hidden", bgcolor: "rgba(210,225,235,0.55)", border: "1px solid rgba(120,145,165,0.25)" }}>
            {cover ? <img src={cover} alt={name} style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} /> : <Box sx={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", color: "#6e7f8b", fontStyle: "italic", fontSize: 12 }}>фото</Box>}
          </Box>
          <Typography variant="overline" sx={{ color: "#7a8792", letterSpacing: 1.2, lineHeight: 1.2, fontSize: 9 }}>Путешествие</Typography>
          <Typography sx={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: titleFontSize(name, width, height), lineHeight: 1.1, fontWeight: 700, mb: 0.6, color: "#1f2a33", wordBreak: "break-word", overflowWrap: "break-word" }}>
            {unlocked ? (
              <span style={{ color: "inherit" }}>{name || "Без названия"}</span>
            ) : (
              <RouterLink to={`/trips/${tripId}`} state={{ from: "/wall", wallView }} style={{ color: "inherit", textDecoration: "none", pointerEvents: "auto" }}>{name || "Без названия"}</RouterLink>
            )}
          </Typography>
          <Typography sx={{ whiteSpace: "pre-wrap", wordBreak: "break-word", overflowWrap: "break-word", color: "#44545f", fontSize: bodyFontSize(width, height), lineHeight: 1.45 }}>
            {description ? renderDescription(shortDescription(description, 120)) : <Box component="span" sx={{ color: "#7b8a95", fontStyle: "italic" }}>Добавьте заметку о поездке...</Box>}
          </Typography>
        </Box>
        {unlocked && <Box sx={{ pt: 1, pointerEvents: "auto" }}><AppButton size="small" variant="contained" onClick={onOpenEdit} sx={{ fontWeight: 700 }}>Редактировать</AppButton></Box>}
      </Box>
    </>
  );
}
