import { useEffect, useMemo, useState } from "react";
import { Box, Typography } from "@mui/material";

type Item = { id: number; name: string; rect: DOMRect; note: string };

function isEnabled(): boolean {
  try {
    const sp = new URLSearchParams(window.location.search);
    if (sp.get("debug_ui") === "1") return true;
    if (sp.get("debug_ui") === "0") return false;
    return localStorage.getItem("debug_ui") === "1";
  } catch {
    return false;
  }
}

export function UiDebugOverlay() {
  const [enabled, setEnabled] = useState<boolean>(() => (typeof window !== "undefined" ? isEnabled() : false));
  const [items, setItems] = useState<Item[]>([]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.shiftKey && (e.key === "U" || e.key === "u")) {
        setEnabled((v) => {
          const next = !v;
          try { localStorage.setItem("debug_ui", next ? "1" : "0"); } catch { /* ignore */ }
          return next;
        });
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!enabled) { setItems([]); return; }
    const scan = () => {
      const nodes = Array.from(document.querySelectorAll<HTMLElement>("[data-ui-module]"));
      const next: Item[] = nodes
        .map((el, idx) => {
          const r = el.getBoundingClientRect();
          return { id: idx + 1, name: el.dataset.uiModule || `module-${idx + 1}`, note: el.dataset.uiNote || "", rect: r };
        })
        .filter((x) => x.rect.width > 0 && x.rect.height > 0 && x.rect.bottom > 0 && x.rect.right > 0 && x.rect.top < window.innerHeight && x.rect.left < window.innerWidth);
      setItems(next);
    };
    scan();
    const t = window.setInterval(scan, 500);
    window.addEventListener("resize", scan);
    window.addEventListener("scroll", scan, true);
    return () => { window.clearInterval(t); window.removeEventListener("resize", scan); window.removeEventListener("scroll", scan, true); };
  }, [enabled]);

  const legend = useMemo(() => items.map((i) => ({ id: i.id, name: i.name, note: i.note })), [items]);
  if (!enabled) return null;

  return (
    <>
      {items.map((i) => (
        <Box key={`${i.id}-${i.name}`} sx={{ position: "fixed", left: i.rect.left, top: i.rect.top, width: i.rect.width, height: i.rect.height, border: "2px solid #e53935", boxSizing: "border-box", pointerEvents: "none", zIndex: 99999, bgcolor: "rgba(229,57,53,0.03)" }}>
          <Box sx={{ position: "absolute", top: -1, left: -1, bgcolor: "#e53935", color: "#fff", px: 0.6, py: 0.1, fontSize: 11, fontWeight: 700, lineHeight: 1.3, maxWidth: "calc(100% + 2px)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
            {i.id}. {i.name}
          </Box>
        </Box>
      ))}
      <Box sx={{ position: "fixed", right: 12, bottom: 12, width: { xs: 260, md: 380 }, maxHeight: "45vh", overflow: "auto", bgcolor: "rgba(255,255,255,0.96)", border: "2px solid #e53935", borderRadius: 1.5, p: 1, zIndex: 100000, boxShadow: "0 8px 24px rgba(0,0,0,0.2)" }}>
        <Typography sx={{ fontSize: 13, fontWeight: 700, color: "#b71c1c", mb: 0.5 }}>UI debug (Ctrl+Shift+U)</Typography>
        {legend.map((i) => (
          <Typography key={i.id} sx={{ fontSize: 11, lineHeight: 1.35, mb: 0.35 }}>
            <b style={{ color: "#b71c1c" }}>{i.id}.</b> <b>{i.name}</b>{i.note ? ` — ${i.note}` : ""}
          </Typography>
        ))}
      </Box>
    </>
  );
}
