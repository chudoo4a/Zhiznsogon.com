import type { ChangeEvent } from "react";
import { Box, Typography } from "@mui/material";
import { AppButton } from "../ui";

type MediaItem = {
  id: string;
  file_name: string;
  media_type: string;
  coordinate_lat?: string | number | null;
  coordinate_lng?: string | number | null;
  file_url?: string | null;
  thumb_url?: string | null;
};

function safeMediaUrl(base: string, p?: string | null, token?: string | null): string | null {
  if (!p || typeof p !== "string") return null;
  if (!p.startsWith("/") || p.startsWith("//")) return null;
  const sep = p.includes("?") ? "&" : "?";
  return base + p + (token ? `${sep}token=${encodeURIComponent(token)}` : "");
}

export function TripMediaSection(props: {
  media: MediaItem[];
  base: string;
  token: string | null;
  isOwner: boolean;
  uploading: boolean;
  uploadError: string | null;
  bindBusy: boolean;
  selectedMediaId: string | null;
  pendingDeleteId: string | null;
  onUpload: (e: ChangeEvent<HTMLInputElement>) => void;
  onSelect: (id: string | null) => void;
  onBind: (id: string) => void;
  onUnbind: (id: string) => void;
  onOpenDelete: (id: string | null) => void;
  onDelete: (id: string) => void;
}) {
  const { media, base, token, isOwner, uploading, uploadError, bindBusy, selectedMediaId, pendingDeleteId } = props;

  return (
    <>
      <Typography variant="h6" component="h3" sx={{ mb: 1 }}>Фото ({media.length})</Typography>
      {isOwner && (
        <Box sx={{ mb: 1.5 }}>
          <Box component="label" sx={{ display: "inline-flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}>
            <Typography component="span">Добавить фото:</Typography>
            <input type="file" accept="image/*,video/*" multiple onChange={props.onUpload} disabled={uploading} />
          </Box>
          {uploading && <Typography component="span" sx={{ ml: 1 }}>Загрузка...</Typography>}
          {uploadError && <Typography sx={{ color: "crimson", mt: 0.5 }}>{uploadError}</Typography>}
        </Box>
      )}
      {media.length === 0 ? (
        <Typography color="text.secondary">Нет медиа.</Typography>
      ) : (
        <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: 1.5 }}>
          {media.map((m) => {
            const isSelected = selectedMediaId === m.id;
            const thumb = safeMediaUrl(base, m.thumb_url, token);
            const fileUrl = safeMediaUrl(base, m.file_url, token);
            return (
              <Box key={m.id} sx={{ display: "flex", flexDirection: "column" }}>
                <Box
                  role="button"
                  tabIndex={0}
                  onClick={() => props.onSelect(isSelected ? null : m.id)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); props.onSelect(isSelected ? null : m.id); } }}
                  sx={{ border: isSelected ? "2px solid #6a1b9a" : "1px solid #ddd", borderRadius: 2, overflow: "hidden", cursor: "pointer", bgcolor: "background.default" }}
                  title="Нажмите, чтобы показать действия"
                >
                  {thumb ? (
                    <Box component="img" src={thumb} alt={m.file_name} sx={{ width: "100%", aspectRatio: "1", objectFit: "cover", display: "block" }} />
                  ) : (
                    <Box sx={{ width: "100%", aspectRatio: "1", bgcolor: "#eee", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, color: "text.secondary" }}>
                      {m.media_type}
                    </Box>
                  )}
                </Box>
                {isSelected && (
                  <Box sx={{ mt: 0.75, p: 1, border: "1px solid", borderColor: "#9bbad1", borderRadius: 2, bgcolor: "background.default", boxShadow: "0 2px 6px rgba(0,0,0,0.08)", fontSize: 12 }}>
                    <Typography sx={{ fontWeight: 600, wordBreak: "break-word", mb: 0.5, fontSize: 12 }}>{m.file_name}</Typography>
                    {m.coordinate_lat != null && m.coordinate_lng != null ? (
                      <Typography sx={{ color: "#2e7d32", mb: 0.75, fontSize: 12 }}>Привязано: {Number(m.coordinate_lat).toFixed(4)}, {Number(m.coordinate_lng).toFixed(4)}</Typography>
                    ) : (
                      <Typography color="text.secondary" sx={{ mb: 0.75, fontSize: 12 }}>Не привязано</Typography>
                    )}
                    <Box sx={{ display: "flex", flexDirection: "column", gap: 0.5 }}>
                      {isOwner && <AppButton size="small" variant="outlined" onClick={() => props.onBind(m.id)} disabled={bindBusy}>Привязать</AppButton>}
                      {isOwner && m.coordinate_lat != null && m.coordinate_lng != null && <AppButton size="small" variant="outlined" onClick={() => props.onUnbind(m.id)} disabled={bindBusy}>Отвязать координаты</AppButton>}
                      {fileUrl && <AppButton size="small" variant="text" component="a" href={fileUrl} target="_blank" rel="noreferrer">Открыть</AppButton>}
                      {isOwner && (pendingDeleteId === m.id ? (
                        <Box>
                          <Typography sx={{ mb: 0.5, fontSize: 12 }}>Удалить фото?</Typography>
                          <Box sx={{ display: "flex", gap: 0.75, flexWrap: "wrap" }}>
                            <AppButton size="small" variant="outlined" onClick={() => props.onDelete(m.id)} disabled={bindBusy} sx={{ color: "#b00", borderColor: "#d8a0a0" }}>Да, удалить</AppButton>
                            <AppButton size="small" variant="text" onClick={() => props.onOpenDelete(null)} disabled={bindBusy}>Отмена</AppButton>
                          </Box>
                        </Box>
                      ) : (
                        <AppButton size="small" variant="text" onClick={() => props.onOpenDelete(m.id)} disabled={bindBusy} sx={{ color: "#b00" }}>Удалить</AppButton>
                      ))}
                    </Box>
                  </Box>
                )}
              </Box>
            );
          })}
        </Box>
      )}
    </>
  );
}
