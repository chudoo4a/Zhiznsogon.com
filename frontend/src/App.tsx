import { Routes, Route, Link as RouterLink, Navigate, useLocation } from "react-router-dom";
import { AppBar, Toolbar, Typography, Container, Box, CircularProgress } from "@mui/material";
import LogoutIcon from "@mui/icons-material/Logout";
import { AppButton } from "./components/ui";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import TripDetailPage from "./pages/TripDetailPage";
import ProfilePage from "./pages/ProfilePage";
import StartPage from "./pages/StartPage";
import WallPage from "./pages/WallPage";
import { useAuth } from "./contexts/AuthContext";
import { UiDebugOverlay } from "./components/debug/UiDebugOverlay";

function RequireAuth({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth();
  if (loading) return <Box sx={{ display: "flex", justifyContent: "center", mt: 4 }}><CircularProgress /></Box>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const pageTitle = location.pathname === "/" ? "Стартовая" : location.pathname === "/my" ? "Мои поездки" : location.pathname === "/profile" ? "Профиль" : location.pathname === "/wall" ? "Стена" : location.pathname.startsWith("/trips/") ? "Поездка" : "";
  const isWall = location.pathname === "/wall";
  const isTrip = location.pathname.startsWith("/trips/");
  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "background.default" }}>
      <AppBar position="static" color="transparent" elevation={0} sx={{ bgcolor: "#E5F0FA", borderBottom: "1px solid #9bbad1", color: "#000" }} data-ui-module="Header/AppBar" data-ui-note="Верхняя панель навигации: название, заголовок страницы, вход/профиль/выход">
        <Toolbar sx={{ gap: 1 }}>
          <Typography variant="h6" sx={{ flex: "1 1 0", fontWeight: 700, color: "#000", minWidth: 0 }}>
            Travel Website V2{pageTitle ? <Box component="span" sx={{ fontWeight: 500, ml: 1.5, color: "#334" }}>/ {pageTitle}</Box> : null}
          </Typography>


          {isWall && (
            <Box sx={{ flex: "2 1 0", textAlign: "center", minWidth: 0, px: 1 }}>
              <Typography sx={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: { xs: 22, md: 30 }, lineHeight: 1.05, fontWeight: 700, color: "#1f2a33" }}>
                Travel Journal
              </Typography>
              <Typography sx={{ color: "#5b6a75", fontSize: 12.5, mt: 0.25, display: { xs: "none", md: "block" } }}>
                Личная стена путешествий — страница как в журнале: фото, заметки и впечатления.
              </Typography>
            </Box>
          )}

          <Box sx={{ flex: "1 1 0", display: "flex", justifyContent: "flex-end", alignItems: "center", gap: 1, minWidth: 0 }}>
            {!user && (
              <AppButton component={RouterLink} to="/login" variant="contained" sx={{ fontWeight: 600 }}>
                Вход
              </AppButton>
            )}
            {user && isWall && (
              <AppButton component={RouterLink} to="/" title="Вернуться на главный экран"
                sx={{ minWidth: 0, px: 1.25, py: 0.5, borderRadius: 999, border: "1px solid", borderColor: "#9bbad1", bgcolor: "background.paper", color: "text.primary", gap: 0.6, '&:hover': { bgcolor: '#d7eaf7', borderColor: 'primary.dark' } }}>
                <Box component="span" sx={{ fontSize: 18, lineHeight: 1, color: "#3b6ea5" }}>➜</Box>
                <Box component="span" sx={{ fontSize: 24, lineHeight: 1, display: "inline-block", animation: "spinPlanet 6s linear infinite", '@keyframes spinPlanet': { from: { transform: 'rotate(0deg)' }, to: { transform: 'rotate(360deg)' } } }}>🌍</Box>
              </AppButton>
            )}
            {user && (
              <>
                <AppButton component={RouterLink} to="/profile" variant="contained" sx={{ fontWeight: 600 }}>
                  {user.display_name || user.username}
                </AppButton>
                <AppButton onClick={logout} variant="contained" title="Выйти" aria-label="Выйти" sx={{ fontWeight: 600, minWidth: 44, px: 1.5 }}>
                  <LogoutIcon />
                </AppButton>
              </>
            )}
          </Box>
        </Toolbar>
      </AppBar>
      <Container
        maxWidth={(isWall || isTrip) ? false : "lg"}
        disableGutters={isWall || isTrip}
        sx={{
          py: isWall ? 1 : 3,
          pl: (isWall || isTrip) ? { xs: 1, md: 1.5 } : undefined,
          pr: isWall ? { xs: 1, md: 2 } : (isTrip ? { xs: 2, sm: 3 } : undefined),
          ...(isTrip ? { ml: 0, mr: 0, width: "100%", maxWidth: "100% !important" } : {}),
        }}
        data-ui-module="Main content container"
        data-ui-note="Основной контейнер страницы (роутинг контента)"
      >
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
          <Route
            path="/wall"
            element={
              <RequireAuth>
                <WallPage />
              </RequireAuth>
            }
          />
          <Route path="/login" element={<LoginPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Container>
      <UiDebugOverlay />
    </Box>
  );
}
