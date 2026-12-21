import React from "react";
import { appLog } from "./utils/logger";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ThemeProvider, createTheme, CssBaseline } from "@mui/material";
import App from "./App";
import { AuthProvider } from "./contexts/AuthContext";
import "leaflet/dist/leaflet.css";
import "./index.css";

if (typeof window !== "undefined") {
  window.addEventListener("error", (ev) => {
    appLog.error("ui.error", { message: ev.message, source: ev.filename, line: ev.lineno, col: ev.colno });
  });
  window.addEventListener("unhandledrejection", (ev) => {
    const reason = (ev.reason as any)?.message || String(ev.reason);
    appLog.error("ui.unhandledrejection", { message: reason });
  });
}

const theme = createTheme({
  palette: {
    primary: { main: "#6a1b9a" },
    background: { default: "#E5F0FA", paper: "#E5F0FA" },
  },
  components: {
    MuiPaper: {
      styleOverrides: {
        root: { backgroundImage: "none", border: "1px solid #9bbad1" },
      },
    },
  },
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <BrowserRouter>
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  </React.StrictMode>
);
