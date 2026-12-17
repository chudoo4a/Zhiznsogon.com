import { Routes, Route, Link as RouterLink, Navigate } from "react-router-dom";
import { AppBar, Toolbar, Typography, Button, Container, Box, CircularProgress } from "@mui/material";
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
  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#fafafa" }}>
      <AppBar position="static" color="primary">
        <Toolbar>
          <Typography variant="h6" sx={{ flexGrow: 1 }}>
            Travel Website V2
          </Typography>
          <Button color="inherit" component={RouterLink} to="/">
            Главная
          </Button>
          {!user && (
            <Button color="inherit" component={RouterLink} to="/login">
              Вход
            </Button>
          )}
          {user && (
            <>
              <Button color="inherit" component={RouterLink} to="/profile" sx={{ textTransform: "none" }}>
                {user.display_name || user.username}
              </Button>
              <Button color="inherit" onClick={logout}>
                Выйти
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
