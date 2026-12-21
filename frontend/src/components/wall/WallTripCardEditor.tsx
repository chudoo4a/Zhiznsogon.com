import { Box, CircularProgress, Slider, TextField, Typography } from "@mui/material";
import { AppButton } from "../ui";
import { WallEmojiPicker } from "./WallEmojiPicker";

type Bg = { id: string; name: string; style: React.CSSProperties };

type Props = {
  tripId: string;
  draftName: string; setDraftName: (v: string) => void;
  draftDesc: string; setDraftDesc: (v: string) => void;
  draftOpacity: number; setDraftOpacity: (v: number) => void;
  draftBg: string; setDraftBg: (v: string) => void;
  draftCover: string | null; setDraftCover: (v: string | null) => void;
  draftRouteName: string; draftRoutePoints: any[] | null;
  busyId: string | null; albumLoading: boolean; albumFor: string | null;
  album: Array<{ id: string }>;
  backgrounds: Bg[];
  bodyFontSize: number;
  mediaThumbUrl: (id: string | null) => string | null;
  onUploadCover: (tripId: string, file: File) => void;
  onLoadAlbum: (tripId: string) => void;
  onParseRouteFile: (file: File) => void;
  onClearRoute: () => void;
  onInsertEmoji: (token: string) => void;
  onSave: () => void;
  onCancel: () => void;
  descInputRef: React.RefObject<HTMLTextAreaElement | HTMLInputElement | null>;
};

export function WallTripCardEditor(p: Props) {
  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 1, height: "100%", overflowY: "auto", pr: 0.5, fontSize: p.bodyFontSize, '& .MuiInputBase-root': { fontSize: Math.max(12, p.bodyFontSize - 1), bgcolor: 'rgba(255,255,255,0.72)' }, '& .MuiInputLabel-root': { fontSize: Math.max(12, p.bodyFontSize - 1) } }}>
      <TextField label="Название" size="small" value={p.draftName} onChange={(e) => p.setDraftName(e.target.value)} />
      <TextField label="Описание / заметка" size="small" value={p.draftDesc} onChange={(e) => p.setDraftDesc(e.target.value)} multiline minRows={3} inputRef={p.descInputRef} />
      <Box>
        <Typography variant="caption">Прозрачность: {Math.round(p.draftOpacity * 100)}%</Typography>
        <Slider min={0.1} max={1} step={0.05} value={p.draftOpacity} onChange={(_, v) => p.setDraftOpacity(Number(v))} />
      </Box>
      <Box>
        <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Фон карточки</Typography>
        <Box sx={{ display: "flex", gap: 0.75, flexWrap: "wrap" }}>
          {p.backgrounds.map((bgOpt) => (
            <button key={bgOpt.id} type="button" onClick={() => p.setDraftBg(bgOpt.id)} title={bgOpt.name}
              style={{ width: 34, height: 34, borderRadius: 10, border: p.draftBg === bgOpt.id ? "2px solid #1976d2" : "1px solid #c8d6e2", padding: 0, cursor: "pointer", ...(bgOpt.style as any) }} />
          ))}
        </Box>
      </Box>
      <Box>
        <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Аватар поездки</Typography>
        <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
          <Box sx={{ width: 64, height: 64, borderRadius: 3, overflow: "hidden", bgcolor: "rgba(210,225,235,0.6)", border: "1px solid #cfdbe6" }}>
            {p.draftCover ? <img src={p.mediaThumbUrl(p.draftCover) || ""} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : null}
          </Box>
          <AppButton size="small" component="label" variant="outlined" disabled={p.busyId === p.tripId}>Из файла<input hidden type="file" accept="image/*" onChange={(e) => { const f = e.target.files?.[0]; if (f) p.onUploadCover(p.tripId, f); e.currentTarget.value = ""; }} /></AppButton>
          <AppButton size="small" variant="outlined" onClick={() => p.onLoadAlbum(p.tripId)} disabled={p.albumLoading}>Из альбома</AppButton>
          {p.draftCover && <AppButton size="small" color="warning" onClick={() => p.setDraftCover(null)}>Убрать</AppButton>}
        </Box>
        {p.albumFor === p.tripId && (
          <Box sx={{ mt: 1, display: "flex", gap: 0.75, flexWrap: "wrap", maxHeight: 140, overflowY: "auto", p: 0.75, border: "1px solid #9bbad1", borderRadius: 3, bgcolor: "rgba(255,255,255,0.7)" }}>
            {p.albumLoading ? <CircularProgress size={20} /> : p.album.length === 0 ? <Typography variant="caption" color="text.secondary">В альбоме нет фото</Typography> : p.album.map((m) => {
              const src = p.mediaThumbUrl(m.id);
              return <button key={m.id} type="button" onClick={() => p.setDraftCover(m.id)} style={{ padding: 0, border: p.draftCover === m.id ? "2px solid #3f7ea8" : "1px solid #9bbad1", borderRadius: 8, background: "transparent", cursor: "pointer", overflow: "hidden" }}>{src ? <img src={src} alt="" style={{ width: 52, height: 52, objectFit: "cover", display: "block" }} /> : null}</button>;
            })}
          </Box>
        )}
      </Box>
      <Box>
        <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>GPS маршрут (GPX/KML/TCX)</Typography>
        <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
          <AppButton size="small" component="label" variant="outlined">Загрузить маршрут<input hidden type="file" accept=".gpx,.kml,.tcx,application/gpx+xml,application/vnd.google-earth.kml+xml,application/xml,text/xml" onChange={(e) => { const f = e.target.files?.[0]; if (f) p.onParseRouteFile(f); e.currentTarget.value = ""; }} /></AppButton>
          <Typography variant="caption" color="text.secondary">{p.draftRouteName ? `Выбран: ${p.draftRouteName}${p.draftRoutePoints ? ` (${p.draftRoutePoints.length} точек)` : ""} — сохранится по кнопке «Сохранить»` : "Маршрут не выбран"}</Typography>
          {p.draftRoutePoints && <AppButton size="small" color="warning" onClick={p.onClearRoute}>Убрать</AppButton>}
        </Box>
      </Box>
      <WallEmojiPicker onInsert={p.onInsertEmoji} />
      <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap", mt: "auto" }}>
        <AppButton size="small" variant="contained" onClick={p.onSave} disabled={p.busyId === p.tripId}>Сохранить</AppButton>
        <AppButton size="small" variant="text" onClick={p.onCancel}>Отмена</AppButton>
      </Box>
    </Box>
  );
}
