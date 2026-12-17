import { Routes, Route, Link, Navigate } from "react-router-dom";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import TripDetailPage from "./pages/TripDetailPage";
import { useAuth } from "./contexts/AuthContext";

function RequireAuth({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth();
  if (loading) return <p>Загрузка...</p>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  const { user, logout } = useAuth();
  return (
    <div style={{ maxWidth: 960, margin: "0 auto" }}>
      <header style={{ display: "flex", gap: 16, alignItems: "center", marginBottom: 24, flexWrap: "wrap" }}>
        <h1 style={{ margin: 0, fontSize: "1.25rem" }}>Travel Website V2 (Vite)</h1>
        <nav style={{ display: "flex", gap: 12, alignItems: "center" }}>
          <Link to="/">Главная</Link>
          {!user && <Link to="/login">Вход</Link>}
          {user && (
            <>
              <span style={{ color: "#555" }}>{user.display_name || user.username}</span>
              <button type="button" onClick={logout}>
                Выйти
              </button>
            </>
          )}
        </nav>
      </header>
      <Routes>
        <Route
          path="/"
          element={
            <RequireAuth>
              <HomePage />
            </RequireAuth>
          }
        />
        <Route
          path="/trips/:id"
          element={
            <RequireAuth>
              <TripDetailPage />
            </RequireAuth>
          }
        />
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}
