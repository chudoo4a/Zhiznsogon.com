import { Box, Paper, Slider, TextField, Typography } from "@mui/material";
import { AppButton } from "../ui";
import { WallEmojiPicker } from "./WallEmojiPicker";

type Bg = { id: string; name: string; style: React.CSSProperties };

type Props = {
  newName: string; setNewName: (v: string) => void;
  newDesc: string; setNewDesc: (v: string) => void;
  newOpacity: number; setNewOpacity: (v: number) => void;
  newBg: string; setNewBg: (v: string) => void;
  newCover: string | null; setNewCover: (v: string | null) => void;
  newRouteName: string; newRoutePoints: any[] | null;
  creating: boolean; busyId: string | null;
  backgrounds: Bg[];
  mediaThumbUrl: (id: string | null) => string | null;
  onClose: () => void;
  onCreate: () => void;
  onUploadCover: (file: File) => void;
  onParseRouteFile: (file: File) => void;
  onClearRoute: () => void;
  onInsertEmoji: (token: string) => void;
  newDescInputRef: React.RefObject<HTMLTextAreaElement | HTMLInputElement | null>;
};

export function WallCreateTripForm(p: Props) {
  return (
    <Box sx={{ position: "fixed", inset: 0, zIndex: 2500, bgcolor: "rgba(35,50,65,0.28)", display: "flex", alignItems: "center", justifyContent: "center", p: 2 }} onMouseDown={(e) => { if (e.target === e.currentTarget) p.onClose(); }}>
      <Paper elevation={8} sx={{ width: "min(980px, 94vw)", maxHeight: "88vh", overflowY: "auto", p: 4, borderRadius: 4, bgcolor: "#fbfdfd", border: "2px solid #7f97a8", boxShadow: "0 24px 60px rgba(0,0,0,0.25)", position: "relative" }}>
        <Typography sx={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: 34, fontWeight: 700, mb: 1, color: "#1f2a33" }}>Новая страница поездки</Typography>
        <Typography sx={{ color: "#5f7282", mb: 3 }}>Заполните карточку — после сохранения она упадёт на страницу журнала.</Typography>
        <TextField label="Название" fullWidth value={p.newName} onChange={(e) => p.setNewName(e.target.value)} sx={{ mb: 2 }} />
        <TextField label="Описание / заметка" fullWidth multiline minRows={6} value={p.newDesc} onChange={(e) => p.setNewDesc(e.target.value)} sx={{ mb: 2 }} inputRef={p.newDescInputRef} />
        <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2, mb: 2 }}>
          <Box>
            <Typography variant="caption">Прозрачность: {Math.round(p.newOpacity * 100)}%</Typography>
            <Slider min={0.1} max={1} step={0.05} value={p.newOpacity} onChange={(_, v) => p.setNewOpacity(Number(v))} />
          </Box>
          <Box>
            <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Фон карточки</Typography>
            <Box sx={{ display: "flex", gap: 0.75, flexWrap: "wrap" }}>
              {p.backgrounds.map((bgOpt) => (
                <button key={bgOpt.id} type="button" onClick={() => p.setNewBg(bgOpt.id)} title={bgOpt.name}
                  style={{ width: 34, height: 34, borderRadius: 10, border: p.newBg === bgOpt.id ? "2px solid #3f7ea8" : "1px solid #9bbad1", padding: 0, cursor: "pointer", ...(bgOpt.style as any) }} />
              ))}
            </Box>
          </Box>
        </Box>
        <Box sx={{ mb: 2 }}>
          <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Аватар поездки</Typography>
          <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
            <Box sx={{ width: 72, height: 72, borderRadius: 3, overflow: "hidden", bgcolor: "rgba(210,225,235,0.6)", border: "1px solid #9bbad1" }}>
              {p.newCover ? <img src={p.mediaThumbUrl(p.newCover) || ""} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : null}
            </Box>
            <AppButton size="small" component="label" variant="outlined" disabled={p.busyId === "new"}>Из файла<input hidden type="file" accept="image/*" onChange={(e) => { const f = e.target.files?.[0]; if (f) p.onUploadCover(f); e.currentTarget.value = ""; }} /></AppButton>
            {p.newCover && <AppButton size="small" color="warning" onClick={() => p.setNewCover(null)}>Убрать</AppButton>}
            <Typography variant="caption" color="text.secondary">Выбор из альбома доступен после создания поездки (в редактировании).</Typography>
          </Box>
        </Box>
        <Box sx={{ mb: 2 }}>
          <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>GPS маршрут (GPX/KML/TCX)</Typography>
          <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap" }}>
            <AppButton size="small" component="label" variant="outlined">Выбрать файл<input hidden type="file" accept=".gpx,.kml,.tcx,application/gpx+xml,application/vnd.google-earth.kml+xml,application/xml,text/xml" onChange={(e) => { const f = e.target.files?.[0]; if (f) p.onParseRouteFile(f); e.currentTarget.value = ""; }} /></AppButton>
            <Typography variant="body2" color="text.secondary">{p.newRouteName ? `Файл: ${p.newRouteName}${p.newRoutePoints ? ` (точек: ${p.newRoutePoints.length})` : ""}` : "Маршрут не выбран"}</Typography>
            {p.newRoutePoints && <AppButton size="small" color="warning" onClick={p.onClearRoute}>Убрать</AppButton>}
          </Box>
        </Box>
        <Box sx={{ mb: 2 }}>
          <WallEmojiPicker onInsert={p.onInsertEmoji} />
        </Box>
        <Box sx={{ display: "flex", gap: 1.5, justifyContent: "flex-end" }}>
          <AppButton variant="text" onClick={p.onClose}>Отмена</AppButton>
          <AppButton variant="contained" onClick={p.onCreate} disabled={p.creating || !p.newName.trim()}>Сохранить</AppButton>
        </Box>
      </Paper>
    </Box>
  );
}
