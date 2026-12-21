import React from "react";
import { appLog } from "./utils/logger";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ThemeProvider, CssBaseline } from "@mui/material";
import App from "./App";
import { AuthProvider } from "./contexts/AuthContext";
import { appTheme } from "./theme";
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

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ThemeProvider theme={appTheme}>
      <CssBaseline />
      <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  </React.StrictMode>
);
