import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";

export default function HomePage() {
  const [health, setHealth] = useState<string>("…");

  useEffect(() => {
    apiFetch<{ status: string }>("/health")
      .then((d) => setHealth(d.status))
      .catch(() => setHealth("недоступен"));
  }, []);

  return (
    <div>
      <h2>Главная (заглушка)</h2>
      <p>API health: <strong>{health}</strong></p>
      <p>Дальше: миграция экранов из Streamlit (логин, поездки, карта, галерея).</p>
    </div>
  );
}
