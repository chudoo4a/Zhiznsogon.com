import { useState } from "react";
import { Box, Typography } from "@mui/material";
import { AppButton } from "../ui";
import type { MapMarkerItem } from "../../utils/tripMapMarkers";

type MediaItem = { id: string; thumb_url?: string | null; file_url?: string | null; file_name?: string | null };

export function TripNotesList(props: {
  base: string;
  notes: MapMarkerItem[];
  media: MediaItem[];
  markerBusy: boolean;
  persistNotes: (next: MapMarkerItem[]) => void;
  reorderMarkers: (ids: string[]) => Promise<any>;
  deleteMarker: (id: string) => Promise<any>;
  setActionError: (v: string | null) => void;
  setMarkerBusy: (v: boolean) => void;
  setFocusedToolMarkerId: (id: string | null) => void;
  setFocusedToolMarkerNonce: (fn: (v: number) => number) => void;
  scrollToMap: () => void;
  setEditingNoteId: (id: string | null) => void;
  setNoteDraft: (v: string) => void;
  setPhotoMarkerPickId: (id: string | null) => void;
  setAlbumPreviewMarkerId: (id: string | null) => void;
  focusedToolMarkerId: string | null;
  editingNoteId: string | null;
}) {
  const { notes, media, base } = props;
  const [dragNoteId, setDragNoteId] = useState<string | null>(null);
  const list = notes.filter((n: any) => n.kind !== "calculator");
  if (list.length === 0) {
    return <Typography color="text.secondary">Заметок пока нет. Перетащите иконку «Заметка» с бокового меню на карту.</Typography>;
  }
  return (
    <Box sx={{ display: "grid", gap: 1 }}>
      {list.map((n: any) => {
        const isPhoto = n.kind === "photo";
        const isAlbum = n.kind === "album";
        const photoMedia = isPhoto ? media.find((mm: any) => mm.id === n.mediaId) : null;
        const photoThumb = photoMedia ? (photoMedia.thumb_url || photoMedia.file_url || null) : null;
        const albumItems = isAlbum ? (Array.isArray(n.mediaIds) ? n.mediaIds : []).map((mid: string) => media.find((mm: any) => mm.id === mid)).filter(Boolean).slice(0, 4) : [];
        return (
          <Box
            key={n.id}
            draggable
            onDragStart={() => setDragNoteId(n.id)}
            onDragOver={(e) => { e.preventDefault(); }}
            onDrop={(e) => {
              e.preventDefault();
              if (!dragNoteId || dragNoteId === n.id) return;
              const current = notes.filter((x: any) => x.kind !== "calculator");
              const from = current.findIndex((x: any) => x.id === dragNoteId);
              const to = current.findIndex((x: any) => x.id === n.id);
              if (from < 0 || to < 0) return;
              const reordered = [...current];
              const [moved] = reordered.splice(from, 1);
              reordered.splice(to, 0, moved);
              const calcs = notes.filter((x: any) => x.kind === "calculator");
              const next = [...reordered, ...calcs];
              props.persistNotes(next as any);
              setDragNoteId(null);
              void props.reorderMarkers(next.filter((x: any) => x.kind !== "calculator").map((x: any) => x.id)).catch((err) => props.setActionError(err instanceof Error ? err.message : "Не удалось сохранить порядок заметок"));
            }}
            onDragEnd={() => setDragNoteId(null)}
            onClick={() => {
              props.setFocusedToolMarkerId(n.id);
              props.setFocusedToolMarkerNonce((v) => v + 1);
              props.scrollToMap();
            }}
            sx={{ p: 1.25, border: dragNoteId === n.id ? "1px dashed #1a2b3c" : "1px solid #9bbad1", borderRadius: 1.5, bgcolor: dragNoteId === n.id ? "rgba(183,215,239,0.25)" : "#fff", cursor: "grab" }}
            title="Клик — показать на карте. Перетащите для изменения порядка."
          >
            <Box sx={{ display: "flex", gap: 1, alignItems: "center" }}>
              <Box sx={{ width: 28, height: 28, flex: "0 0 28px", display: "flex", alignItems: "center", justifyContent: "center", color: "#1a2b3c", border: "1px solid rgba(26,43,60,0.25)", borderRadius: 1, bgcolor: "rgba(255,255,255,0.5)" }} title={isPhoto ? "Фото" : isAlbum ? "Альбом" : "Заметка"}>
                {isPhoto ? (
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M20 4h-3.17L15 2H9L7.17 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 14H4V6h4.05l1.83-2h4.24l1.83 2H20v12zM12 7c-2.76 0-5 2.24-5 5s2.24 5 5 5 5-2.24 5-5-2.24-5-5-5zm0 8c-1.65 0-3-1.35-3-3s1.35-3 3-3 3 1.35 3 3-1.35 3-3 3z"/></svg>
                ) : isAlbum ? (
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M20 4v12H8V4h12m0-2H8c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm-8.5 9.67 1.69 2.26 2.48-3.1L19 15H9zM2 6v14c0 1.1.9 2 2 2h14v-2H4V6H2z"/></svg>
                ) : (
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M21 5c-1.11-.35-2.33-.5-3.5-.5-1.95 0-4.05.4-5.5 1.5-1.45-1.1-3.55-1.5-5.5-1.5S2.45 4.9 1 6v14.65c0 .25.25.5.5.5.1 0 .15-.05.25-.05C3.1 20.45 5.05 20 6.5 20c1.95 0 4.05.4 5.5 1.5 1.35-.85 3.8-1.5 5.5-1.5 1.65 0 3.35.3 4.75 1.05.1.05.15.05.25.05.25 0 .5-.25.5-.5V6c-.6-.45-1.25-.75-2-1zm0 13.5c-1.1-.35-2.3-.5-3.5-.5-1.7 0-4.15.65-5.5 1.5V8c1.35-.85 3.8-1.5 5.5-1.5 1.2 0 2.4.15 3.5.5v11.5z"/><path d="M17.5 10.5c.88 0 1.73.09 2.5.26V9.24c-.79-.15-1.64-.24-2.5-.24-1.7 0-3.24.29-4.5.83v1.66c1.13-.64 2.7-.99 4.5-.99zM13 12.49v1.66c1.13-.64 2.7-.99 4.5-.99.88 0 1.73.09 2.5.26V11.9c-.79-.15-1.64-.24-2.5-.24-1.7 0-3.24.3-4.5.83zm4.5 1.84c-1.7 0-3.24.29-4.5.83v1.66c1.13-.64 2.7-.99 4.5-.99.88 0 1.73.09 2.5.26v-1.52c-.79-.16-1.64-.24-2.5-.24z"/></svg>
                )}
              </Box>
              {(isPhoto || isAlbum) && (
                <Box sx={{ width: 44, height: 44, flex: "0 0 44px", borderRadius: 1, overflow: "hidden", border: "1px solid #9bbad1", bgcolor: "#F7FBFF", display: "grid", gridTemplateColumns: isAlbum ? "1fr 1fr" : "1fr", gridTemplateRows: isAlbum ? "1fr 1fr" : "1fr", gap: "1px" }}>
                  {isPhoto ? (
                    photoThumb ? <Box component="img" src={(photoThumb.startsWith("http") ? photoThumb : `${base}${photoThumb.startsWith("/") ? "" : "/"}${photoThumb}`)} alt="" sx={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} /> : <Box sx={{ display: "flex", alignItems: "center", justifyContent: "center", fontSize: 10, color: "#5b6a75" }}>Фото</Box>
                  ) : (
                    (albumItems.length ? albumItems : [null, null, null, null]).slice(0, 4).map((it: any, idx: number) => {
                      const src = it ? (it.thumb_url || it.file_url) : null;
                      return src ? <Box key={idx} component="img" src={(src.startsWith("http") ? src : `${base}${src.startsWith("/") ? "" : "/"}${src}`)} alt="" sx={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} /> : <Box key={idx} sx={{ bgcolor: "#eef5fb" }} />;
                    })
                  )}
                </Box>
              )}
              <Box sx={{ minWidth: 0, flex: 1 }}>
                <Typography sx={{ whiteSpace: "pre-wrap", color: "#1a2b3c", fontSize: 14, overflow: "hidden", textOverflow: "ellipsis" }}>
                  {isPhoto ? (photoMedia?.file_name ? "Фото" : "Фото (без привязки)") : isAlbum ? `Альбом (${(Array.isArray(n.mediaIds) ? n.mediaIds.length : 0)})` : n.text}
                </Typography>
              </Box>
              <Box sx={{ display: "flex", gap: 0.5, flexShrink: 0 }}>
                {!isPhoto && !isAlbum && <AppButton size="small" variant="text" onClick={(e) => { e.stopPropagation(); props.setEditingNoteId(n.id); props.setNoteDraft(n.text || ""); }}>Открыть</AppButton>}
                <AppButton size="small" variant="text" color="error" disabled={props.markerBusy} onClick={(e) => { e.stopPropagation(); const label = n.kind === "note" ? "Удалить заметку?" : "Удалить метку?"; if (!window.confirm(label)) return; void (async () => { try { props.setMarkerBusy(true); await props.deleteMarker(n.id); if (props.focusedToolMarkerId === n.id) props.setFocusedToolMarkerId(null); if (props.editingNoteId === n.id) { props.setEditingNoteId(null); props.setNoteDraft(""); } if (props.setPhotoMarkerPickId) props.setPhotoMarkerPickId(null); if (props.setAlbumPreviewMarkerId) props.setAlbumPreviewMarkerId(null); } catch (err) { props.setActionError(err instanceof Error ? err.message : "Не удалось удалить маркер"); } finally { props.setMarkerBusy(false); } })(); }}>Удалить</AppButton>
              </Box>
            </Box>
          </Box>
        );
      })}
    </Box>
  );
}
