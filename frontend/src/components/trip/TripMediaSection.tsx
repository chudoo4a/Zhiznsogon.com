import type { ChangeEvent } from "react";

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
      <h3>Фото ({media.length})</h3>
      {isOwner && (
        <div style={{ marginBottom: 12 }}>
          <label>
            Добавить фото:{" "}
            <input type="file" accept="image/*,video/*" multiple onChange={props.onUpload} disabled={uploading} />
          </label>
          {uploading && <span style={{ marginLeft: 8 }}>Загрузка...</span>}
          {uploadError && <p style={{ color: "crimson" }}>{uploadError}</p>}
        </div>
      )}
      {media.length === 0 ? (
        <p>Нет медиа.</p>
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: 12 }}>
          {media.map((m) => {
            const isSelected = selectedMediaId === m.id;
            const thumb = safeMediaUrl(base, m.thumb_url, token);
            const fileUrl = safeMediaUrl(base, m.file_url, token);
            return (
              <div key={m.id} style={{ display: "flex", flexDirection: "column" }}>
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => props.onSelect(isSelected ? null : m.id)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); props.onSelect(isSelected ? null : m.id); } }}
                  style={{ border: isSelected ? "2px solid #6a1b9a" : "1px solid #ddd", borderRadius: 8, overflow: "hidden", cursor: "pointer", background: "#E5F0FA" }}
                  title="Нажмите, чтобы показать действия"
                >
                  {thumb ? (
                    <img src={thumb} alt={m.file_name} style={{ width: "100%", aspectRatio: "1", objectFit: "cover", display: "block" }} />
                  ) : (
                    <div style={{ width: "100%", aspectRatio: "1", background: "#eee", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, color: "#666" }}>
                      {m.media_type}
                    </div>
                  )}
                </div>
                {isSelected && (
                  <div style={{ marginTop: 6, padding: 8, border: "1px solid #9bbad1", borderRadius: 8, background: "#E5F0FA", boxShadow: "0 2px 6px rgba(0,0,0,0.08)", fontSize: 12 }}>
                    <div style={{ fontWeight: 600, wordBreak: "break-word", marginBottom: 4 }}>{m.file_name}</div>
                    {m.coordinate_lat != null && m.coordinate_lng != null ? (
                      <div style={{ color: "#2e7d32", marginBottom: 6 }}>Привязано: {Number(m.coordinate_lat).toFixed(4)}, {Number(m.coordinate_lng).toFixed(4)}</div>
                    ) : (
                      <div style={{ color: "#666", marginBottom: 6 }}>Не привязано</div>
                    )}
                    <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                      {isOwner && <button type="button" onClick={() => props.onBind(m.id)} disabled={bindBusy}>Привязать</button>}
                      {isOwner && m.coordinate_lat != null && m.coordinate_lng != null && <button type="button" onClick={() => props.onUnbind(m.id)} disabled={bindBusy}>Отвязать координаты</button>}
                      {fileUrl && <a href={fileUrl} target="_blank" rel="noreferrer">Открыть</a>}
                      {isOwner && (pendingDeleteId === m.id ? (
                        <div>
                          <div style={{ marginBottom: 4 }}>Удалить фото?</div>
                          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                            <button type="button" onClick={() => props.onDelete(m.id)} disabled={bindBusy} style={{ color: "#b00" }}>Да, удалить</button>
                            <button type="button" onClick={() => props.onOpenDelete(null)} disabled={bindBusy}>Отмена</button>
                          </div>
                        </div>
                      ) : (
                        <button type="button" onClick={() => props.onOpenDelete(m.id)} disabled={bindBusy} style={{ color: "#b00" }}>Удалить</button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </>
  );
}
