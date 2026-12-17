import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch } from "../api/client";

type TripSummary = {
  id: string;
  name: string;
  description?: string | null;
  route_format?: string;
  created_at?: string;
};

export default function HomePage() {
  const [trips, setTrips] = useState<TripSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [creating, setCreating] = useState(false);

  const loadTrips = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<{ trips: TripSummary[] }>("/trips");
      setTrips(data.trips || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки поездок");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTrips();
  }, [loadTrips]);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setError(null);
    try {
      await apiFetch("/trips", {
        method: "POST",
        body: JSON.stringify({ name: name.trim(), description: "", route_points: [], route_format: "gpx" }),
      });
      setName("");
      await loadTrips();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка создания поездки");
    } finally {
      setCreating(false);
    }
  }

  return (
    <div>
      <h2>Мои поездки</h2>
      {error && <p style={{ color: "crimson" }}>{error}</p>}
      <form onSubmit={onCreate} style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap" }}>
        <input
          placeholder="Название поездки"
          value={name}
          onChange={(e) => setName(e.target.value)}
          style={{ flex: "1 1 200px" }}
        />
        <button type="submit" disabled={creating}>
          {creating ? "Создание..." : "Создать"}
        </button>
      </form>
      {loading ? (
        <p>Загрузка...</p>
      ) : trips.length === 0 ? (
        <p>Поездок пока нет.</p>
      ) : (
        <ul style={{ paddingLeft: 20 }}>
          {trips.map((t) => (
            <li key={t.id} style={{ marginBottom: 8 }}>
              <Link to={`/trips/${t.id}`}>
                <strong>{t.name}</strong>
              </Link>
              {t.description ? <span> — {t.description}</span> : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
