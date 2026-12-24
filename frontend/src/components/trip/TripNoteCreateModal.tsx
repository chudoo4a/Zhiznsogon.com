import { Box, Typography } from "@mui/material";
import { AppButton, AppModal } from "../ui";

export function TripNoteCreateModal(props: {
  id: string | undefined;
  droppedTool: { tool: "calculator" | "photo" | "album" | "note"; lat: number; lng: number } | null;
  noteDraft: string;
  savingNote: boolean;
  setDroppedTool: (v: { tool: "calculator" | "photo" | "album" | "note"; lat: number; lng: number } | null) => void;
  setNoteDraft: (v: string) => void;
  setSavingNote: (v: boolean) => void;
  setActionError: (v: string | null) => void;
  createMarker: (payload: { type: "note"; lat: number; lng: number; text: string }) => Promise<any>;
  openInfoTab: (tab: "description" | "album" | "notes" | "calculator") => void;
}) {
  const { id, droppedTool, noteDraft, savingNote } = props;
  if (!id || !droppedTool || droppedTool.tool !== "note") return null;
  return (
    <AppModal
      open
      onClose={() => { props.setDroppedTool(null); props.setNoteDraft(""); }}
      title="Новая заметка на карте"
      ariaLabel="Новая заметка"
      maxWidth={640}
    >
      <Typography sx={{ mb: 1, color: "#5b6a75", fontSize: 14 }}>
        Координаты: {droppedTool.lat.toFixed(5)}, {droppedTool.lng.toFixed(5)}
      </Typography>
      <Box component="textarea"
        value={noteDraft}
        onChange={(e: any) => props.setNoteDraft(e.target.value)}
        placeholder="Текст заметки..."
        style={{ width: "100%", minHeight: 120, padding: 10, borderRadius: 8, border: "1px solid #9bbad1", font: "inherit", color: "#1a2b3c", background: "#F7FBFF", boxSizing: "border-box" }}
      />
      <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end", mt: 2, flexWrap: "wrap" }}>
        <AppButton variant="outlined" onClick={() => { props.setDroppedTool(null); props.setNoteDraft(""); }}>Отмена</AppButton>
        <AppButton
          variant="contained"
          disabled={!id || !noteDraft.trim() || savingNote}
          onClick={async () => {
            if (!id) return;
            props.setSavingNote(true);
            try {
              await props.createMarker({ type: "note", lat: droppedTool.lat, lng: droppedTool.lng, text: noteDraft.trim() });
              props.setDroppedTool(null);
              props.setNoteDraft("");
              props.openInfoTab("notes");
            } catch (err) {
              props.setActionError(err instanceof Error ? err.message : "Не удалось сохранить заметку");
            } finally {
              props.setSavingNote(false);
            }
          }}
        >
          Сохранить заметку
        </AppButton>
      </Box>
    </AppModal>
  );
}
