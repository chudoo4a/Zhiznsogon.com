import { useEffect, useState } from "react";
import { Box, Typography } from "@mui/material";
import { apiFetch } from "../../api/client";

type RatingSummary = { avg_rating: number | null; ratings_count: number; my_rating: number | null };

export function TripRating({ tripId, onError, sx }: { tripId: string; onError?: (msg: string) => void; sx?: Record<string, unknown> }) {
  const [summary, setSummary] = useState<RatingSummary>({ avg_rating: null, ratings_count: 0, my_rating: null });
  const [hover, setHover] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const r = await apiFetch<RatingSummary>(`/trips/${tripId}/rating`);
        if (!cancelled) setSummary({ avg_rating: r.avg_rating ?? null, ratings_count: r.ratings_count ?? 0, my_rating: r.my_rating ?? null });
      } catch {
        // ignore
      }
    })();
    return () => { cancelled = true; };
  }, [tripId]);

  async function rate(value: number) {
    if (busy) return;
    setBusy(true);
    try {
      const r = await apiFetch<RatingSummary>(`/trips/${tripId}/rating`, { method: "POST", body: JSON.stringify({ rating: value }) });
      setSummary({ avg_rating: r.avg_rating ?? null, ratings_count: r.ratings_count ?? 0, my_rating: r.my_rating ?? null });
    } catch (err) {
      onError?.(err instanceof Error ? err.message : "Не удалось сохранить оценку");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Box sx={{ mb: 1, display: "flex", alignItems: "center", gap: 1.25, flexWrap: "wrap", ...sx }}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 0.25 }} onMouseLeave={() => setHover(null)} aria-label="Рейтинг поездки">
        {[1, 2, 3, 4, 5].map((star) => {
          const shown = hover ?? summary.my_rating ?? summary.avg_rating ?? 0;
          const fill = Math.max(0, Math.min(1, shown - (star - 1)));
          return (
            <button
              key={star}
              type="button"
              disabled={busy}
              style={{ position: "relative", width: 28, height: 28, padding: 0, border: "none", background: "transparent", cursor: busy ? "default" : "pointer" }}
              onMouseMove={(e) => {
                if (busy) return;
                const rect = (e.currentTarget as HTMLButtonElement).getBoundingClientRect();
                const half = (e.clientX - rect.left) < rect.width / 2 ? 0.5 : 1;
                setHover(star - 1 + half);
              }}
              onClick={(e) => {
                const rect = (e.currentTarget as HTMLButtonElement).getBoundingClientRect();
                const half = (e.clientX - rect.left) < rect.width / 2 ? 0.5 : 1;
                void rate(star - 1 + half);
              }}
              title={summary.my_rating != null ? `Ваша оценка: ${summary.my_rating} (можно изменить)` : `Оценить: ${star}`}
              aria-label={`Оценить на ${star}`}
            >
              <span style={{ position: "absolute", inset: 0, fontSize: 28, lineHeight: "28px", color: "#c7d7e5" }}>★</span>
              <span style={{ position: "absolute", inset: 0, fontSize: 28, lineHeight: "28px", color: "#f5b301", width: `${fill * 100}%`, overflow: "hidden" }}>★</span>
            </button>
          );
        })}
      </Box>
      <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
        {summary.avg_rating != null ? `Рейтинг: ${summary.avg_rating.toFixed(1)} (${summary.ratings_count})` : "Нет оценок"}
        {summary.my_rating != null ? ` • ваша оценка: ${summary.my_rating} (можно изменить)` : " • выберите оценку"}
      </Typography>
    </Box>
  );
}
