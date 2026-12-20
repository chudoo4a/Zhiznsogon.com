import { Box, IconButton, Paper, Typography } from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import { TripExpensesSection } from "./TripExpensesSection";

export function TripExpensesModal({ tripId, canEdit, open, onClose }: { tripId: string; canEdit: boolean; open: boolean; onClose: () => void }) {
  if (!open) return null;
  return (
    <Box
      role="dialog"
      aria-modal="true"
      aria-label="Калькулятор расходов"
      onClick={onClose}
      sx={{ position: "fixed", inset: 0, zIndex: 1400, bgcolor: "rgba(20,30,40,0.35)", display: "flex", alignItems: "center", justifyContent: "center", p: 2 }}
    >
      <Paper
        onClick={(e) => e.stopPropagation()}
        sx={{ width: "min(1100px, 96vw)", maxHeight: "88vh", overflowY: "auto", p: 2, bgcolor: "rgba(245,250,255,0.78)", backdropFilter: "blur(8px)", border: "1px solid rgba(185,206,222,0.8)", boxShadow: "0 16px 40px rgba(0,0,0,0.25)" }}
      >
        <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 1 }}>
          <Typography variant="h6">Калькулятор расходов</Typography>
          <IconButton onClick={onClose} title="Закрыть"><CloseIcon /></IconButton>
        </Box>
        <TripExpensesSection tripId={tripId} canEdit={canEdit} embedded />
      </Paper>
    </Box>
  );
}
