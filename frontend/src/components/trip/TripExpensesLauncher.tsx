import { useState } from "react";
import { Box, IconButton } from "@mui/material";
import CalculateIcon from "@mui/icons-material/Calculate";
import { TripExpensesModal } from "./TripExpensesModal";

export function TripExpensesLauncher({ tripId, canEdit }: { tripId: string; canEdit: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Box sx={{ position: "fixed", left: 12, top: 120, zIndex: 1300, display: "flex", flexDirection: "column", gap: 1 }}>
        <IconButton
          onClick={() => setOpen(v => !v)}
          title="Калькулятор расходов"
          aria-label="Калькулятор расходов"
          sx={{ width: 48, height: 48, bgcolor: "rgba(229,240,250,0.92)", border: "1px solid", borderColor: "primary.dark", color: "#1f4f7a", boxShadow: "0 4px 12px rgba(0,0,0,0.12)", '&:hover': { bgcolor: '#d7eaf7' } }}
        >
          <CalculateIcon />
        </IconButton>
      </Box>
      <TripExpensesModal tripId={tripId} canEdit={canEdit} open={open} onClose={() => setOpen(false)} />
    </>
  );
}
