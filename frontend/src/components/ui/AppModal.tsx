import type { ReactNode } from "react";
import { Box, Paper, Typography } from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import { AppButton } from "./AppButton";

type Props = {
  open: boolean;
  onClose: () => void;
  title?: ReactNode;
  ariaLabel?: string;
  maxWidth?: number | string;
  zIndex?: number;
  showCloseButton?: boolean;
  children: ReactNode;
};

export function AppModal({ open, onClose, title, ariaLabel, maxWidth = 1100, zIndex = 1400, showCloseButton = true, children }: Props) {
  if (!open) return null;
  return (
    <Box
      role="dialog"
      aria-modal="true"
      aria-label={ariaLabel || (typeof title === "string" ? title : undefined)}
      onClick={onClose}
      sx={{
        position: "fixed",
        inset: 0,
        zIndex,
        bgcolor: "rgba(20,30,40,0.35)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        p: 2,
      }}
    >
      <Paper
        onClick={(e) => e.stopPropagation()}
        sx={{
          width: `min(${typeof maxWidth === "number" ? `${maxWidth}px` : maxWidth}, 96vw)`,
          maxHeight: "88vh",
          overflowY: "auto",
          p: 2,
          bgcolor: "rgba(245,250,255,0.92)",
          backdropFilter: "blur(8px)",
          border: "1px solid",
          borderColor: "#9bbad1",
          boxShadow: "0 16px 40px rgba(0,0,0,0.25)",
        }}
      >
        {(title != null || showCloseButton) && (
          <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 1, gap: 1 }}>
            {typeof title === "string" ? <Typography variant="h6">{title}</Typography> : <Box sx={{ minWidth: 0, flex: 1 }}>{title}</Box>}
            {showCloseButton && (
              <AppButton onClick={onClose} variant="text" size="small" aria-label="Закрыть" sx={{ minWidth: 36, px: 1 }}>
                <CloseIcon fontSize="small" />
              </AppButton>
            )}
          </Box>
        )}
        {children}
      </Paper>
    </Box>
  );
}
