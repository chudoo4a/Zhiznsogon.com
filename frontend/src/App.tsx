import { Routes, Route, Link as RouterLink, Navigate, useLocation } from "react-router-dom";
import { AppBar, Toolbar, Typography, Button, Container, Box, CircularProgress } from "@mui/material";
import LogoutIcon from "@mui/icons-material/Logout";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import TripDetailPage from "./pages/TripDetailPage";
import ProfilePage from "./pages/ProfilePage";
import StartPage from "./pages/StartPage";
import { useAuth } from "./contexts/AuthContext";

function RequireAuth({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth();
  if (loading) return <Box sx={{ display: "flex", justifyContent: "center", mt: 4 }}><CircularProgress /></Box>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const pageTitle = location.pathname === "/" ? "Стартовая" : location.pathname === "/my" ? "Мои поездки" : location.pathname === "/profile" ? "Профиль" : location.pathname.startsWith("/trips/") ? "Поездка" : "";
  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#E5F0FA" }}>
      <AppBar position="static" color="transparent" elevation={0} sx={{ bgcolor: "#E5F0FA", borderBottom: "1px solid #9bbad1", color: "#000" }}>
        <Toolbar>
          <Typography variant="h6" sx={{ flexGrow: 1, fontWeight: 700, color: "#000" }}>
            Travel Website V2{pageTitle ? <Box component="span" sx={{ fontWeight: 500, ml: 1.5, color: "#334" }}>/ {pageTitle}</Box> : null}
          </Typography>
          {!user && (
            <Button component={RouterLink} to="/login" variant="contained" sx={{ fontWeight: 600, bgcolor: "#b7d7ef", color: "#000", "&:hover": { bgcolor: "#9cc7e8" } }}>
              Вход
            </Button>
          )}
          {user && (
            <>
              <Button component={RouterLink} to="/profile" variant="contained" sx={{ textTransform: "none", fontWeight: 600, mr: 1, bgcolor: "#b7d7ef", color: "#000", "&:hover": { bgcolor: "#9cc7e8" } }}>
                {user.display_name || user.username}
              </Button>
              <Button onClick={logout} variant="contained" title="Выйти" aria-label="Выйти" sx={{ fontWeight: 600, bgcolor: "#b7d7ef", color: "#000", "&:hover": { bgcolor: "#9cc7e8" }, minWidth: 44, px: 1.5 }}>
                <LogoutIcon />
              </Button>
            </>
          )}
        </Toolbar>
      </AppBar>
      <Container maxWidth="lg" sx={{ py: 3 }}>
        <Routes>
          <Route
            path="/"
            element={
              <RequireAuth>
                <StartPage />
              </RequireAuth>
            }
          />
          <Route
            path="/my"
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
          <Route
            path="/profile"
            element={
              <RequireAuth>
                <ProfilePage />
              </RequireAuth>
            }
          />
          <Route path="/login" element={<LoginPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Container>
    </Box>
  );
}
