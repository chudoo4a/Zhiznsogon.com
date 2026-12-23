import { FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";
import { Box, CardContent, TextField, Typography, Alert, Divider } from "@mui/material";
import { useAuth } from "../contexts/AuthContext";
import { AppButton, AppCard } from "../components/ui";

export default function LoginPage() {
  const { login, register, user, loading } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!loading && user) {
    return <Navigate to="/" replace />;
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(username, password);
      } else {
        await register(email.trim(), username.trim(), password, displayName.trim());
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Box data-ui-module="Login: форма входа/регистрации" data-ui-note="Экран авторизации и регистрации пользователя" sx={{ maxWidth: 420, mx: "auto", mt: 4 }}>
      <AppCard>
        <CardContent>
          <Typography variant="h5" gutterBottom>
            {mode === "login" ? "Вход" : "Регистрация"}
          </Typography>
          <Box component="form" onSubmit={onSubmit} sx={{ display: "flex", flexDirection: "column", gap: 2, mt: 2 }}>
            {mode === "register" && (
              <>
                <TextField
                  label="Email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  fullWidth
                  autoComplete="email"
                />
                <TextField
                  label="Отображаемое имя"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  required
                  fullWidth
                />
              </>
            )}
            <TextField
              label={mode === "login" ? "Логин или email" : "Логин"}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              fullWidth
              autoComplete="username"
            />
            <TextField
              label="Пароль"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              fullWidth
              autoComplete={mode === "login" ? "current-password" : "new-password"}
            />
            {error && <Alert severity="error">{error}</Alert>}
            <AppButton type="submit" variant="contained" disabled={submitting} size="large">
              {submitting ? "..." : mode === "login" ? "Войти" : "Зарегистрироваться"}
            </AppButton>
          </Box>
          <Divider sx={{ my: 2 }} />
          {mode === "login" ? (
            <AppButton fullWidth variant="contained" onClick={() => { setMode("register"); setError(null); }}>
              Зарегистрироваться
            </AppButton>
          ) : (
            <AppButton fullWidth variant="text" onClick={() => { setMode("login"); setError(null); }}>
              Уже есть аккаунт? Войти
            </AppButton>
          )}
        </CardContent>
      </AppCard>
    </Box>
  );
}
