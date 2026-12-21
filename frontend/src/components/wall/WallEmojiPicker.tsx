import { Box, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { EMOJI_PACKS } from "./emojiPacks";

export function WallEmojiPicker({ onInsert }: { onInsert: (token: string) => void }) {
  const [packId, setPackId] = useState(EMOJI_PACKS[0].id);
  const activePack = EMOJI_PACKS.find(p => p.id === packId) || EMOJI_PACKS[0];
  return (
    <Box>
      <Typography variant="caption" sx={{ display: "block", mb: 0.5 }}>Смайлики / стикеры (в описание)</Typography>
      <Box sx={{ display: "flex", gap: 1, alignItems: "center", mb: 0.75, flexWrap: "wrap" }}>
        <TextField select size="small" value={packId} onChange={(e) => setPackId(e.target.value)} sx={{ minWidth: 220 }} slotProps={{ select: { native: true } }}>
          {EMOJI_PACKS.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </TextField>
        <Typography variant="caption" color="text.secondary">Пак можно переключать</Typography>
      </Box>
      <Box sx={{ display: "flex", gap: 0.75, flexWrap: "wrap", p: 0.75, border: "1px solid #9bbad1", borderRadius: 3, bgcolor: "rgba(255,255,255,0.7)" }}>
        {activePack.items.map((it) => (
          <button key={it.key} type="button" title={it.label}
            onClick={() => onInsert(it.url ? ` ![emoji:${activePack.id}:${it.key}] ` : (it.char || ""))}
            style={{ width: 40, height: 40, borderRadius: 10, border: "1px solid #9bbad1", background: "#F7FBFF", cursor: "pointer", padding: 4, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 22 }}>
            {it.url ? <img src={it.url} alt={it.label} style={{ width: 28, height: 28 }} /> : it.char}
          </button>
        ))}
      </Box>
    </Box>
  );
}
