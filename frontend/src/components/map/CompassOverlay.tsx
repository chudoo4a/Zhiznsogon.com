import { Box } from "@mui/material";
import compassUrl from "../../assets/ui/compass.png";

export function CompassOverlay({ position = "bottom-left", size = 72 }: { position?: "bottom-left" | "bottom-right"; size?: number }) {
  const pos = position === "bottom-right"
    ? { right: 10, bottom: 10 }
    : { left: 10, bottom: 10 };
  return (
    <Box
      component="img"
      src={compassUrl}
      alt=""
      aria-hidden
      sx={{
        position: "absolute",
        ...pos,
        width: size,
        height: "auto",
        zIndex: 450,
        pointerEvents: "none",
        userSelect: "none",
        filter: "drop-shadow(0 4px 8px rgba(0,0,0,0.25))",
        opacity: 0.92,
      }}
    />
  );
}
