import { useEffect, useRef, useState, type CSSProperties } from "react";
import { apiFetch } from "../../api/client";
import { AppButton } from "../ui";

type ChatMessage = { id: string; user_id: string; text: string; created_at?: string; author_name?: string };

const TRAVEL_EMOJIS = ["✈️","🌍","🗺️","🧳","🏔️","🏕️","⛺","🚗","🚲","🛶","🚀","📸","🌴","🔥","🤪","😂","🎉","🦄","🍻","🥾","🧭","🌊","🏖️","🌋","🛸","💀","🤡"];

const CHAT_BOX_KEY = "trip_chat_box_v1";
const CHAT_BOX_DEFAULT = () => ({ x: Math.max(16, window.innerWidth - 360), y: 120, w: 320, h: 400 });

function loadChatBox() {
  try {
    const raw = localStorage.getItem(CHAT_BOX_KEY);
    if (!raw) return CHAT_BOX_DEFAULT();
    const p = JSON.parse(raw);
    const w = Number.isFinite(p?.w) ? Math.max(260, Number(p.w)) : 320;
    const h = Number.isFinite(p?.h) ? Math.max(220, Number(p.h)) : 400;
    const maxX = Math.max(0, window.innerWidth - 80);
    const maxY = Math.max(0, window.innerHeight - 80);
    const x = Number.isFinite(p?.x) ? Math.min(maxX, Math.max(0, Number(p.x))) : Math.max(16, window.innerWidth - 360);
    const y = Number.isFinite(p?.y) ? Math.min(maxY, Math.max(0, Number(p.y))) : 120;
    return { x, y, w, h };
  } catch {
    return CHAT_BOX_DEFAULT();
  }
}

function saveChatBox(box: { x: number; y: number; w: number; h: number }) {
  try { localStorage.setItem(CHAT_BOX_KEY, JSON.stringify(box)); } catch { /* ignore */ }
}

export function TripChatPanel({ tripId, canPost, embedded = false }: { tripId: string; canPost: boolean; embedded?: boolean }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [showEmoji, setShowEmoji] = useState(false);
  const [box, setBox] = useState(loadChatBox);
  const dragRef = useRef<{ mode: "move" | "resize"; sx: number; sy: number; start: { x: number; y: number; w: number; h: number } } | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  async function load() {
    try {
      const c = await apiFetch<{ messages: ChatMessage[] }>(`/trips/${tripId}/chat`);
      setMessages(c.messages || []);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки чата");
    }
  }

  useEffect(() => { void load(); }, [tripId]);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages]);

  useEffect(() => {
    if (embedded) return;
    function onMove(e: MouseEvent) {
      const d = dragRef.current;
      if (!d) return;
      const dx = e.clientX - d.sx;
      const dy = e.clientY - d.sy;
      setBox((b) => d.mode === "move"
        ? { ...b, x: Math.max(0, d.start.x + dx), y: Math.max(0, d.start.y + dy) }
        : { ...b, w: Math.max(260, d.start.w + dx), h: Math.max(220, d.start.h + dy) });
    }
    function onUp() {
      if (dragRef.current) {
        dragRef.current = null;
        setBox((b) => { saveChatBox(b); return b; });
      }
    }
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
  }, [embedded]);

  async function onSend() {
    if (!text.trim() || sending) return;
    setSending(true);
    setError(null);
    try {
      const data = await apiFetch<{ messages: ChatMessage[] }>(`/trips/${tripId}/chat`, {
        method: "POST",
        body: JSON.stringify({ text: text.trim() }),
      });
      setMessages(data.messages || []);
      setText("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка отправки");
    } finally {
      setSending(false);
    }
  }

  const containerStyle: CSSProperties = embedded
    ? { position: "relative", width: "100%", height: "100%", minHeight: 0, border: "1px solid #9bbad1", borderRadius: 12, padding: 12, display: "flex", flexDirection: "column", background: "#E5F0FA", boxShadow: "none" }
    : { position: "fixed", left: box.x, top: box.y, width: box.w, height: box.h, border: "1px solid #9bbad1", borderRadius: 12, padding: 12, display: "flex", flexDirection: "column", background: "#E5F0FA", boxShadow: "0 4px 16px rgba(0,0,0,0.12)", zIndex: 1000 };

  return (
    <div style={containerStyle}>
      <div
        style={{ fontWeight: 600, marginBottom: 8, cursor: embedded ? "default" : "move", userSelect: "none" }}
        onMouseDown={embedded ? undefined : (e) => { dragRef.current = { mode: "move", sx: e.clientX, sy: e.clientY, start: { ...box } }; }}
      >
        Чат поездки {!embedded && <span style={{ fontWeight: 400, fontSize: 11, color: "#888" }}>(перетащить)</span>}
      </div>
            {error && <div style={{ color: "#b00020", fontSize: 12, marginBottom: 4 }}>{error}</div>}
      <div ref={scrollRef} style={{ flex: 1, overflowY: "auto", fontSize: 13, marginBottom: 8, border: "1px solid #9bbad1", borderRadius: 8, padding: 8, background: "#E5F0FA" }}>
        {messages.length === 0 ? (
          <div style={{ color: "#666" }}>Пока нет сообщений</div>
        ) : (
          messages.map((m) => (
            <div key={m.id} style={{ marginBottom: 8, paddingBottom: 6, borderBottom: "1px solid #9bbad1" }}>
              <div style={{ fontWeight: 600, fontSize: 12, color: "#6a1b9a" }}>{m.author_name || "Пользователь"}</div>
              <div style={{ whiteSpace: "pre-wrap", wordBreak: "break-word" }}>{m.text}</div>
            </div>
          ))
        )}
      </div>
      {canPost && showEmoji && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginBottom: 6, padding: 6, border: "1px solid #9bbad1", borderRadius: 8, background: "#E5F0FA", maxHeight: 120, overflowY: "auto" }}>
          {TRAVEL_EMOJIS.map((em) => (
            <button key={em} type="button" onClick={() => { setText((t) => t + em); setShowEmoji(false); }} style={{ fontSize: 18, border: "none", background: "transparent", cursor: "pointer", padding: 2 }}>{em}</button>
          ))}
        </div>
      )}
      {canPost ? (
        <div style={{ display: "flex", gap: 6, minWidth: 0 }}>
          <AppButton size="small" variant="outlined" onClick={() => setShowEmoji((v) => !v)} sx={{ minWidth: 40, px: 1, flexShrink: 0 }} title="Эмодзи">😊</AppButton>
          <input type="text" placeholder="Сообщение..." value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") void onSend(); }} style={{ flex: 1, minWidth: 0, padding: 6, borderRadius: 6, border: "1px solid #9bbad1" }} />
          <AppButton size="small" variant="outlined" onClick={() => void onSend()} disabled={!text.trim() || sending} title="Отправить (Enter)" sx={{ minWidth: 40, px: 1, flexShrink: 0, fontSize: 18, lineHeight: 1 }}>↵</AppButton>
        </div>
      ) : (
        <div style={{ fontSize: 12, color: "#666" }}>Только владелец поездки может писать в чат.</div>
      )}
      {!embedded && <div style={{ position: "absolute", right: 4, bottom: 4, width: 14, height: 14, cursor: "nwse-resize", background: "linear-gradient(135deg, transparent 50%, #999 50%)", borderRadius: 2 }} onMouseDown={(e) => { e.stopPropagation(); dragRef.current = { mode: "resize", sx: e.clientX, sy: e.clientY, start: { ...box } }; }} title="Растянуть" />}
    </div>
  );
}
