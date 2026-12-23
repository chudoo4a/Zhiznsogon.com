import { Box, Typography } from "@mui/material";
import { AppButton, AppModal } from "../ui";
import type { MapMarkerItem } from "../../utils/tripMapMarkers";

type MediaItem = { id: string; thumb_url?: string | null; file_url?: string | null; file_name?: string | null };

export function TripPhotoMarkerPickerModal(props: {
  base: string;
  notes: MapMarkerItem[];
  media: MediaItem[];
  photoMarkerPickId: string | null;
  pickerSelectedIds: string[];
  markerBusy: boolean;
  setPhotoMarkerPickId: (v: string | null) => void;
  setPickerSelectedIds: (v: string[] | ((prev: string[]) => string[])) => void;
  setMarkerBusy: (v: boolean) => void;
  setActionError: (v: string | null) => void;
  attachMedia: (markerId: string, mediaIds: string[]) => Promise<any>;
  loadMapMarkers: () => Promise<any>;
  loadData: () => Promise<any>;
}) {
  const { base, notes, media, photoMarkerPickId, pickerSelectedIds, markerBusy } = props;
  if (!photoMarkerPickId) return null;
  const marker = (notes as any[]).find((n) => n.id === photoMarkerPickId && (n.kind === "photo" || n.kind === "album"));
  if (!marker) return null;
  const isAlbum = marker.kind === "album";

  return (
    <AppModal
      open
      onClose={() => { props.setPhotoMarkerPickId(null); props.setPickerSelectedIds([]); }}
      title={isAlbum ? "Выберите фото для альбома" : "Выберите фото для маркера"}
      ariaLabel={isAlbum ? "Выбор фото для альбома" : "Выбор фото для маркера"}
      maxWidth={980}
    >
      {media.length === 0 ? (
        <Typography color="text.secondary">В альбоме пока нет фото.</Typography>
      ) : (
        <>
          <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))", gap: 1 }}>
            {media.map((m) => {
              const thumb = m.thumb_url ? (m.thumb_url.startsWith("http") ? m.thumb_url : `${base}${m.thumb_url.startsWith("/") ? "" : "/"}${m.thumb_url}`) : null;
              const selected = pickerSelectedIds.includes(m.id);
              return (
                <Box
                  key={m.id}
                  role="button"
                  tabIndex={0}
                  onClick={async () => {
                    if (markerBusy) return;
                    if (isAlbum) {
                      props.setPickerSelectedIds((prev) => prev.includes(m.id) ? prev.filter((x) => x !== m.id) : [...prev, m.id]);
                      return;
                    }
                    if (!window.confirm("Привязать это фото к маркеру?")) return;
                    try {
                      props.setMarkerBusy(true);
                      props.setActionError(null);
                      await props.attachMedia(marker.id, [m.id]);
                      await props.loadMapMarkers();
                      props.setPhotoMarkerPickId(null);
                      await props.loadData();
                    } catch (err) {
                      props.setActionError(err instanceof Error ? err.message : "Не удалось привязать фото");
                    } finally {
                      props.setMarkerBusy(false);
                    }
                  }}
                  sx={{ border: selected ? "2px solid #1a2b3c" : "1px solid #9bbad1", borderRadius: 1.5, overflow: "hidden", cursor: markerBusy ? "default" : "pointer", opacity: markerBusy ? 0.7 : 1, bgcolor: "#fff" }}
                  title={isAlbum ? "Выбрать фото" : "Привязать фото к маркеру"}
                >
                  {thumb ? <Box component="img" src={thumb} alt="" sx={{ width: "100%", aspectRatio: "1", objectFit: "cover", display: "block" }} /> : <Box sx={{ width: "100%", aspectRatio: "1", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, color: "#5b6a75" }}>файл</Box>}
                </Box>
              );
            })}
          </Box>
          {isAlbum && (
            <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end", mt: 2, flexWrap: "wrap" }}>
              <AppButton variant="outlined" onClick={() => { props.setPhotoMarkerPickId(null); props.setPickerSelectedIds([]); }}>Отмена</AppButton>
              <AppButton
                variant="contained"
                onClick={async () => {
                  if (!window.confirm(`Привязать выбранные фото (${pickerSelectedIds.length}) к маркеру альбома?`)) return;
                  try {
                    props.setMarkerBusy(true);
                    props.setActionError(null);
                    await props.attachMedia(marker.id, pickerSelectedIds);
                    await props.loadMapMarkers();
                    props.setPhotoMarkerPickId(null);
                    props.setPickerSelectedIds([]);
                    await props.loadData();
                  } catch (err) {
                    props.setActionError(err instanceof Error ? err.message : "Не удалось привязать фото");
                  } finally {
                    props.setMarkerBusy(false);
                  }
                }}
                disabled={pickerSelectedIds.length === 0 || markerBusy}
              >
                {markerBusy ? "Привязка..." : "Привязать"}
              </AppButton>
            </Box>
          )}
        </>
      )}
    </AppModal>
  );
}
