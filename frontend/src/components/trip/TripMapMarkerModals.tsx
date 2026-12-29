import { Box, Typography } from "@mui/material";
import { AppButton, AppModal } from "../ui";
import type { MapMarkerItem } from "../../utils/tripMapMarkers";
import { authedImgUrl, withAuthToken } from "../../utils/mediaUrl";

type MediaItem = { id: string; thumb_url?: string | null; file_url?: string | null; file_name?: string | null };

export function TripMapMarkerModals(props: {
  id: string | undefined;
  base: string;
  notes: MapMarkerItem[];
  media: MediaItem[];
  editingNoteId: string | null;
  noteDraft: string;
  savingNote: boolean;
  photoViewer: { url: string; name?: string | null } | null;
  photoZoom: number;
  albumPreviewMarkerId: string | null;
  setEditingNoteId: (v: string | null) => void;
  setNoteDraft: (v: string) => void;
  setSavingNote: (v: boolean) => void;
  setActionError: (v: string | null) => void;
  updateMarker: (id: string, body: any) => Promise<any>;
  openInfoTab: (tab: "description" | "album" | "notes" | "calculator") => void;
  setPhotoViewer: (v: { url: string; name?: string | null } | null) => void;
  setPhotoZoom: (v: number | ((z: number) => number)) => void;
  setAlbumPreviewMarkerId: (v: string | null) => void;
}) {
  const { id, base, notes, media, editingNoteId, noteDraft, savingNote, photoViewer, photoZoom, albumPreviewMarkerId } = props;

  return (
    <>
      {editingNoteId && (() => {
        const note = notes.find((n: any) => n.id === editingNoteId);
        if (!note) return null;
        return (
          <AppModal open onClose={() => { props.setEditingNoteId(null); props.setNoteDraft(""); }} title="Заметка" ariaLabel="Заметка" maxWidth={640}>
            <Box component="textarea"
              value={noteDraft}
              onChange={(e: any) => props.setNoteDraft(e.target.value)}
              placeholder="Текст заметки..."
              style={{ width: "100%", minHeight: 140, padding: 10, borderRadius: 8, border: "1px solid #9bbad1", font: "inherit", color: "#1a2b3c", background: "#F7FBFF", boxSizing: "border-box" }}
            />
            <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end", mt: 2, flexWrap: "wrap" }}>
              <AppButton
                variant="contained"
                disabled={!noteDraft.trim() || savingNote}
                onClick={async () => {
                  if (!id || !editingNoteId) return;
                  props.setSavingNote(true);
                  try {
                    await props.updateMarker(editingNoteId, { text: noteDraft.trim() });
                    props.setEditingNoteId(null);
                    props.setNoteDraft("");
                    props.openInfoTab("notes");
                  } catch (err) {
                    props.setActionError(err instanceof Error ? err.message : "Не удалось сохранить заметку");
                  } finally {
                    props.setSavingNote(false);
                  }
                }}
              >
                {savingNote ? "Сохранение..." : "Сохранить"}
              </AppButton>
            </Box>
          </AppModal>
        );
      })()}

      {albumPreviewMarkerId && (() => {
        const marker = (notes as any[]).find((n) => n.id === albumPreviewMarkerId && n.kind === "album");
        if (!marker) return null;
        const items = (Array.isArray(marker.mediaIds) ? marker.mediaIds : []).map((mid: string) => {
          const mm = media.find((x: any) => x.id === mid);
          const full = authedImgUrl(base, mm?.file_url, { allowAbsoluteHttp: true });
          const thumb = authedImgUrl(base, mm?.thumb_url, { allowAbsoluteHttp: true }) || full;
          return { id: mid, full, thumb, name: mm?.file_name || null };
        }).filter((x: any) => x.full || x.thumb);
        return (
          <AppModal open onClose={() => props.setAlbumPreviewMarkerId(null)} title="Альбом точки" ariaLabel="Альбом точки" maxWidth={1100}>
            {items.length === 0 ? (
              <Typography color="text.secondary">В этом альбоме пока нет фото.</Typography>
            ) : (
              <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: 1 }}>
                {items.map((it: any) => (
                  <Box key={it.id} role="button" tabIndex={0} onClick={() => { if (it.full) { props.setPhotoZoom(1); props.setPhotoViewer({ url: it.full, name: it.name }); } }} sx={{ border: "1px solid #9bbad1", borderRadius: 1.5, overflow: "hidden", cursor: "pointer", bgcolor: "#fff" }} title="Открыть фото">
                    {it.thumb ? <Box component="img" src={it.thumb} alt="" sx={{ width: "100%", aspectRatio: "1", objectFit: "cover", display: "block" }} /> : <Box sx={{ width: "100%", aspectRatio: "1", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, color: "#5b6a75" }}>файл</Box>}
                  </Box>
                ))}
              </Box>
            )}
          </AppModal>
        );
      })()}

      {photoViewer && (
        <Box role="dialog" aria-modal="true" onClick={() => props.setPhotoViewer(null)} sx={{ position: "fixed", inset: 0, zIndex: 1600, bgcolor: "rgba(15,20,25,0.82)", display: "flex", alignItems: "center", justifyContent: "center", p: 2 }}>
          <Box onClick={(e) => e.stopPropagation()} sx={{ position: "relative", maxWidth: "96vw", maxHeight: "92vh", overflow: "auto", bgcolor: "rgba(245,250,255,0.08)", borderRadius: 1, minWidth: 320 }}>
            <Box sx={{ position: "sticky", top: 0, zIndex: 2, display: "flex", gap: 1, p: 1, bgcolor: "rgba(20,30,40,0.35)" }}>
              <AppButton size="small" variant="contained" onClick={() => props.setPhotoZoom((z) => Math.max(0.25, +(z - 0.25).toFixed(2)))}>−</AppButton>
              <AppButton size="small" variant="contained" onClick={() => props.setPhotoZoom((z) => Math.min(4, +(z + 0.25).toFixed(2)))}>+</AppButton>
              <AppButton size="small" variant="outlined" onClick={() => props.setPhotoZoom(1)} sx={{ bgcolor: "rgba(255,255,255,0.75)" }}>100%</AppButton>
              <Box sx={{ flex: 1 }} />
              <AppButton size="small" variant="contained" onClick={() => props.setPhotoViewer(null)}>Закрыть</AppButton>
            </Box>
            <Box sx={{ p: 1, display: "flex", justifyContent: "center" }}>
              <img
                src={(photoViewer.url.startsWith("/") ? authedImgUrl(base, photoViewer.url) : withAuthToken(photoViewer.url)) || ""}
                alt={photoViewer.name || "Фото"}
                onWheel={(e) => { e.preventDefault(); props.setPhotoZoom((z) => Math.max(0.25, Math.min(4, +(z + (e.deltaY < 0 ? 0.1 : -0.1)).toFixed(2)))); }}
                style={{ display: "block", maxWidth: "92vw", maxHeight: "82vh", width: "auto", height: "auto", objectFit: "contain", transform: `scale(${photoZoom})`, transformOrigin: "center center", transition: "transform 80ms linear" }}
              />
            </Box>
          </Box>
        </Box>
      )}
    </>
  );
}
