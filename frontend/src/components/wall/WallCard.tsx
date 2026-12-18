import { Box, IconButton, Paper, Typography } from "@mui/material";
import LockIcon from "@mui/icons-material/Lock";
import LockOpenIcon from "@mui/icons-material/LockOpen";
import type { CSSProperties, ReactNode } from "react";

type Props = {
  id: string;
  name: string;
  isEdit: boolean;
  canEditLayout: boolean;
  rect: { x: number; y: number; w: number; h: number };
  bgStyle: CSSProperties;
  opacity: number;
  dropping: boolean;
  avgRating?: number | null;
  ratingsCount?: number;
  coverUrl?: string | null;
  description: ReactNode;
  onOpen: () => void;
  onStartMove: (e: React.MouseEvent) => void;
  onStartResize: (e: React.MouseEvent) => void;
  onToggleEdit: () => void;
  editPanel?: ReactNode;
};

export function WallCard(props: Props) {
  const { id, name, isEdit, canEditLayout, rect, bgStyle, opacity, dropping, avgRating, ratingsCount, coverUrl, description, onOpen, onStartMove, onStartResize, onToggleEdit, editPanel } = props;
  return (
    <Paper key={id} elevation={3}
      onClick={() => { if (!isEdit) onOpen(); }}
      sx={{
        position: "absolute", left: rect.x, top: rect.y, width: rect.w, minHeight: rect.h,
        p: 1.4, pb: 1.8, borderRadius: 4, border: "1px solid rgba(70,90,110,0.22)", overflow: "visible",
        cursor: isEdit ? "default" : "pointer", userSelect: "none", ...bgStyle,
        transition: "box-shadow 0.15s ease, transform 0.15s ease", animation: dropping ? "wallDrop 0.55s ease-out" : undefined,
        "&:hover": { boxShadow: "0 12px 28px rgba(40,50,60,0.16)" },
      }}>
      <Box sx={{ position: "absolute", top: -10, right: 18, width: 58, height: 18, bgcolor: "rgba(255,248,220,0.75)", border: "1px solid rgba(180,160,120,0.35)", transform: "rotate(-4deg)", borderRadius: 0.5, boxShadow: "0 1px 2px rgba(0,0,0,0.08)", zIndex: 3 }} />
      <Box sx={{ position: "absolute", top: 0, right: 0, width: 34, height: 34, background: "linear-gradient(225deg, #d8e7f6 0%, #d8e7f6 45%, rgba(255,255,255,0.95) 46%, #f2f7fb 100%)", borderBottomLeftRadius: 8, boxShadow: "-2px 2px 4px rgba(0,0,0,0.08)", zIndex: 2, pointerEvents: "none" }} />
      <Box sx={{ position: "absolute", top: 8, left: 10, zIndex: 4, display: "flex", gap: 0.5, alignItems: "center" }}
        onMouseDown={(e) => e.stopPropagation()} onClick={(e) => e.stopPropagation()}>
        <IconButton size="small" onClick={onToggleEdit} sx={{ bgcolor: "rgba(255,255,255,0.78)", border: "1px solid #cfdbe6" }}>
          {isEdit ? <LockOpenIcon fontSize="small" color="primary" /> : <LockIcon fontSize="small" />}
        </IconButton>
      </Box>
      {canEditLayout && (
        <Box onMouseDown={onStartMove} title="Перетащить"
          sx={{ position: "absolute", top: 10, left: 0, right: 0, height: 28, cursor: "grab", zIndex: 2 }} />
      )}
      <Box sx={{ mt: 3.2, opacity, transition: "opacity 0.12s ease" }}>
        <Box sx={{ display: "flex", gap: 1.2, alignItems: "flex-start" }}>
          <Box sx={{ width: 96, minWidth: 96, height: 96, borderRadius: 2.5, overflow: "hidden", bgcolor: "#d7e6f5", border: "1px solid #c5d7e8", display: "flex", alignItems: "center", justifyContent: "center" }}>
            {coverUrl ? <img src={coverUrl} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : <Typography variant="caption" color="text.secondary" sx={{ px: 1, textAlign: "center" }}>Фото поездки</Typography>}
          </Box>
          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography sx={{ fontWeight: 800, fontSize: "1.1rem", lineHeight: 1.2, wordBreak: "break-word" }}>{name}</Typography>
            <Box sx={{ mt: 0.75, fontSize: 14, lineHeight: 1.45, color: "#2f3a45", whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
              {description || <Typography component="span" variant="body2" color="text.secondary">Добавьте описание/заметки о поездке…</Typography>}
            </Box>
            {typeof avgRating === "number" && <Typography variant="caption" sx={{ display: "block", mt: 0.75, color: "#7a5b00" }}>★ {avgRating} ({ratingsCount || 0})</Typography>}
          </Box>
        </Box>
        {isEdit && editPanel}
      </Box>
      {canEditLayout && (
        <Box onMouseDown={onStartResize} title="Потянуть за угол, чтобы изменить размер"
          sx={{ position: "absolute", right: 4, bottom: 4, width: 22, height: 22, cursor: "nwse-resize", zIndex: 5,
            background: "linear-gradient(135deg, transparent 0 30%, #8aa6bf 30% 38%, transparent 38% 50%, #8aa6bf 50% 58%, transparent 58% 72%, #8aa6bf 72% 80%, transparent 80%)",
            borderBottomRightRadius: 6, opacity: 0.9 }} />
      )}
    </Paper>
  );
}
