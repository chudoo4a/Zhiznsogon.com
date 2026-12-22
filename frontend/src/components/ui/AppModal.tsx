import { useEffect, useId, useRef, type ReactNode } from "react";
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
  closeOnBackdrop?: boolean;
  closeOnEsc?: boolean;
  children: ReactNode;
};

function getFocusable(root: HTMLElement | null): HTMLElement[] {
  if (!root) return [];
  return Array.from(root.querySelectorAll<HTMLElement>(
    'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
  )).filter((el) => !el.hasAttribute('disabled') && el.tabIndex !== -1);
}

export function AppModal({ open, onClose, title, ariaLabel, maxWidth = 1100, zIndex = 1300, showCloseButton = true, closeOnBackdrop = true, closeOnEsc = true, children }: Props) {
  const titleId = useId();
  const paperRef = useRef<HTMLDivElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    prevFocusRef.current = (document.activeElement instanceof HTMLElement) ? document.activeElement : null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const t = window.setTimeout(() => {
      const focusables = getFocusable(paperRef.current);
      (focusables[0] || paperRef.current)?.focus?.();
    }, 0);
    return () => {
      window.clearTimeout(t);
      document.body.style.overflow = prevOverflow;
      prevFocusRef.current?.focus?.();
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      const active = document.activeElement as HTMLElement | null;
      const inMuiPortal = !!active?.closest?.('.MuiPopover-root, .MuiMenu-root, .MuiPopper-root, .MuiAutocomplete-popper');
      if (inMuiPortal) return;

      if (e.key === "Escape" && closeOnEsc) {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "Tab") {
        const focusables = getFocusable(paperRef.current);
        if (focusables.length === 0) {
          e.preventDefault();
          (paperRef.current as HTMLElement | null)?.focus?.();
          return;
        }
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey) {
          if (active === first || !paperRef.current?.contains(active)) {
            e.preventDefault();
            last.focus();
          }
        } else if (active === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, closeOnEsc, onClose]);

  if (!open) return null;
  const label = ariaLabel || (typeof title === "string" ? title : undefined);
  return (
    <Box
      role="dialog"
      aria-modal="true"
      aria-label={label}
      aria-labelledby={!label && title != null ? titleId : undefined}
      onClick={() => { if (closeOnBackdrop) onClose(); }}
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
        ref={paperRef}
        tabIndex={-1}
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
          outline: "none",
        }}
      >
        {(title != null || showCloseButton) && (
          <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 1, gap: 1 }}>
            {typeof title === "string" ? <Typography id={titleId} variant="h6">{title}</Typography> : <Box id={titleId} sx={{ minWidth: 0, flex: 1 }}>{title}</Box>}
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
