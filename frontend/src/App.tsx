import { Routes, Route, Link, Navigate } from "react-router-dom";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";

export default function App() {
  return (
    <div style={{ maxWidth: 960, margin: "0 auto" }}>
      <header style={{ display: "flex", gap: 16, alignItems: "center", marginBottom: 24 }}>
        <h1 style={{ margin: 0, fontSize: "1.25rem" }}>Travel Website V2 (Vite)</h1>
        <nav style={{ display: "flex", gap: 12 }}>
          <Link to="/">Главная</Link>
          <Link to="/login">Вход</Link>
        </nav>
      </header>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}
