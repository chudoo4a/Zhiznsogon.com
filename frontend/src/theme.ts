import { createTheme } from "@mui/material/styles";

export const uiTokens = {
  colors: {
    bg: "#E5F0FA",
    paper: "#E5F0FA",
    border: "#9bbad1",
    primary: "#b7d7ef",
    primaryHover: "#9cc7e8",
    primaryText: "#000000",
    text: "#1a2b3c",
    textMuted: "#5b6a75",
    accent: "#6a1b9a",
    danger: "#b00020",
  },
  radius: {
    sm: 4,
    md: 8,
    lg: 12,
    pill: 999,
  },
} as const;

export const appTheme = createTheme({
  palette: {
    primary: {
      main: uiTokens.colors.primary,
      dark: uiTokens.colors.primaryHover,
      contrastText: uiTokens.colors.primaryText,
    },
    background: {
      default: uiTokens.colors.bg,
      paper: uiTokens.colors.paper,
    },
    text: {
      primary: uiTokens.colors.text,
      secondary: uiTokens.colors.textMuted,
    },
  },
  typography: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
  },
  shape: {
    borderRadius: uiTokens.radius.md,
  },
  components: {
    MuiPaper: {
      styleOverrides: {
        root: {
          backgroundImage: "none",
          border: `1px solid ${uiTokens.colors.border}`,
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          textTransform: "none",
          boxShadow: "none",
          borderRadius: uiTokens.radius.md,
          fontWeight: 600,
          "&.MuiButton-containedPrimary": {
            backgroundColor: "rgba(183, 215, 239, 0.82)",
            color: uiTokens.colors.primaryText,
            boxShadow: "none",
            backdropFilter: "blur(2px)",
            "&:hover": {
              backgroundColor: "rgba(156, 199, 232, 0.9)",
              boxShadow: "none",
            },
          },
          "&.MuiButton-outlinedPrimary": {
            color: "#08263d",
            borderColor: "#3f7ea8",
            borderWidth: 1.5,
            backgroundColor: "#ffffff",
            "&:hover": {
              backgroundColor: "#edf5fb",
              borderColor: "#2f6f99",
              borderWidth: 1.5,
            },
          },
          "&.MuiButton-textPrimary": {
            color: "#08263d",
            fontWeight: 700,
            backgroundColor: "rgba(255,255,255,0.72)",
            "&:hover": {
              backgroundColor: "#e7f1f8",
            },
          },
        },
      },
    },
    MuiAppBar: {
      styleOverrides: {
        root: {
          backgroundImage: "none",
        },
      },
    },
  },
});
