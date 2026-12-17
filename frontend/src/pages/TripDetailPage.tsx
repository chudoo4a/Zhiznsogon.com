import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch, getApiBase } from "../api/client";

type TripDetail = {
  id: string;
  name: string;
  description?: string | null;
  route_format?: string;
  route_json?: string;
};

type MediaItem = {
  id: string;
  file_name: string;
  media_type: string;
  thumb_url?: string | null;
  file_url?: string | null;
  coordinate_lat?: number | null;
  coordinate_lng?: number | null;
};

export default function TripDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [trip, setTrip] = useState<TripDetail | null>(null);
  const [media, setMedia] = useState<MediaItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  async function loadData() {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const [t, m] = await Promise.all([
        apiFetch<{ trip: TripDetail }>(`/trips/${id}`),
        apiFetch<{ media: MediaItem[] }>(`/trips/${id}/media`),
      ]);
      setTrip(t.trip);
      setMedia(m.media || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !id) return;
    setUploadError(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("trip_id", id);
      await apiFetch("/media/upload", { method: "POST", body: form });
      await loadData();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Ошибка загрузки файла");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  if (loading) return <p>Загрузка...</p>;
  if (error) return <p style={{ color: "crimson" }}>{error}</p>;
  if (!trip) return <p>Поездка не найдена.</p>;

  const base = getApiBase();

  return (
    <div>
      <p>
        <Link to="/">← К списку</Link>
      </p>
      <h2>{trip.name}</h2>
      {trip.description && <p>{trip.description}</p>}
      <p>Формат маршрута: {trip.route_format || "—"}</p>
      <h3>Фото ({media.length})</h3>
      <div style={{ marginBottom: 12 }}>
        <label>
          Добавить фото:{" "}
          <input type="file" accept="image/*,video/*" onChange={onUpload} disabled={uploading} />
        </label>
        {uploading && <span style={{ marginLeft: 8 }}>Загрузка...</span>}
        {uploadError && <p style={{ color: "crimson" }}>{uploadError}</p>}
      </div>
      {media.length === 0 ? (
        <p>Нет медиа.</p>
      ) : (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
          {media.map((m) => (
            <div key={m.id} style={{ width: 160 }}>
              {m.thumb_url ? (
                <img
                  src={`${base}${m.thumb_url}`}
                  alt={m.file_name}
                  style={{ width: 160, height: 160, objectFit: "cover", borderRadius: 4 }}
                />
              ) : (
                <div style={{ width: 160, height: 160, background: "#eee" }} />
              )}
              <div style={{ fontSize: 12, wordBreak: "break-word" }}>{m.file_name}</div>
              {m.file_url && (
                <a href={`${base}${m.file_url}`} target="_blank" rel="noreferrer">
                  Открыть файл
                </a>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
