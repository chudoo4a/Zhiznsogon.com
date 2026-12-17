import { FormEvent, useState } from "react";
import { apiFetch, setAuthToken } from "../api/client";

export default function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const data = await apiFetch<{ access_token: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setAuthToken(data.access_token);
      setOk(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка входа");
    }
  }

  return (
    <div>
      <h2>Вход</h2>
      {ok ? (
        <p>Вход выполнен (токен сохранён в sessionStorage). Дальше добавим маршруты и загрузку профиля.</p>
      ) : (
        <form onSubmit={onSubmit} style={{ display: "grid", gap: 12, maxWidth: 360 }}>
          <label>
            Логин или email
            <input value={username} onChange={(e) => setUsername(e.target.value)} required style={{ width: "100%" }} />
          </label>
          <label>
            Пароль
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required style={{ width: "100%" }} />
          </label>
          {error && <p style={{ color: "crimson" }}>{error}</p>}
          <button type="submit">Войти</button>
        </form>
      )}
    </div>
  );
}
