import { useEffect, useRef, useState } from "react";
import { apiFetch } from "../../api/client";

type ChatMessage = { id: string; user_id: string; text: string; created_at?: string; author_name?: string };

const TRAVEL_EMOJIS = ["✈️","🌍","🗺️","🧳","🏔️","🏕️","⛺","🚗","🚲","🛶","🚀","📸","🌴","🔥","🤪","😂","🎉","🦄","🍻","🥾","🧭","🌊","🏖️","🌋","🛸","💀","🤡"];

export function TripChatPanel({ tripId, canPost }: { tripId: string; canPost: boolean }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [showEmoji, setShowEmoji] = useState(false);
  const [box, setBox] = useState({ x: Math.max(16, window.innerWidth - 360), y: 120, w: 320, h: 400 });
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
    function onMove(e: MouseEvent) {
      const d = dragRef.current;
      if (!d) return;
      const dx = e.clientX - d.sx;
      const dy = e.clientY - d.sy;
      setBox((b) => d.mode === "move"
        ? { ...b, x: Math.max(0, d.start.x + dx), y: Math.max(0, d.start.y + dy) }
        : { ...b, w: Math.max(260, d.start.w + dx), h: Math.max(220, d.start.h + dy) });
    }
    function onUp() { dragRef.current = null; }
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
  }, []);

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

  return (
    <div style={{ position: "fixed", left: box.x, top: box.y, width: box.w, height: box.h, border: "1px solid #9bbad1", borderRadius: 12, padding: 12, display: "flex", flexDirection: "column", background: "#E5F0FA", boxShadow: "0 4px 16px rgba(0,0,0,0.12)", zIndex: 1000 }}>
      <div style={{ fontWeight: 600, marginBottom: 8, cursor: "move", userSelect: "none" }} onMouseDown={(e) => { dragRef.current = { mode: "move", sx: e.clientX, sy: e.clientY, start: { ...box } }; }}>
        Чат поездки <span style={{ fontWeight: 400, fontSize: 11, color: "#888" }}>(перетащить)</span>
      </div>
      {error && <div style={{ color: "crimson", fontSize: 12, marginBottom: 4 }}>{error}</div>}
      <div ref={scrollRef} style={{ flex: 1, overflowY: "auto", fontSize: 13, marginBottom: 8, border: "1px solid #b7d2e5", borderRadius: 8, padding: 8, background: "#E5F0FA" }}>
        {messages.length === 0 ? (
          <div style={{ color: "#666" }}>Пока нет сообщений</div>
        ) : (
          messages.map((m) => (
            <div key={m.id} style={{ marginBottom: 8, paddingBottom: 6, borderBottom: "1px solid #b7d2e5" }}>
              <div style={{ fontWeight: 600, fontSize: 12, color: "#6a1b9a" }}>{m.author_name || "Пользователь"}</div>
              <div style={{ whiteSpace: "pre-wrap", wordBreak: "break-word" }}>{m.text}</div>
            </div>
          ))
        )}
      </div>
      {canPost && showEmoji && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginBottom: 6, padding: 6, border: "1px solid #b7d2e5", borderRadius: 8, background: "#E5F0FA", maxHeight: 120, overflowY: "auto" }}>
          {TRAVEL_EMOJIS.map((em) => (
            <button key={em} type="button" onClick={() => { setText((t) => t + em); setShowEmoji(false); }} style={{ fontSize: 18, border: "none", background: "transparent", cursor: "pointer", padding: 2 }}>{em}</button>
          ))}
        </div>
      )}
      {canPost ? (
        <div style={{ display: "flex", gap: 6, minWidth: 0 }}>
          <button type="button" onClick={() => setShowEmoji((v) => !v)} style={{ padding: "6px 8px", borderRadius: 6, border: "1px solid #9bbad1", background: "#E5F0FA", cursor: "pointer", flexShrink: 0 }} title="Эмодзи">😊</button>
          <input type="text" placeholder="Сообщение..." value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") void onSend(); }} style={{ flex: 1, minWidth: 0, padding: 6, borderRadius: 6, border: "1px solid #9bbad1" }} />
          <button type="button" onClick={() => void onSend()} disabled={!text.trim() || sending} title="Отправить (Enter)" style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #9bbad1", background: "#E5F0FA", cursor: "pointer", flexShrink: 0, fontSize: 18, lineHeight: 1 }}>↵</button>
        </div>
      ) : (
        <div style={{ fontSize: 12, color: "#666" }}>Только владелец поездки может писать в чат.</div>
      )}
      <div style={{ position: "absolute", right: 4, bottom: 4, width: 14, height: 14, cursor: "nwse-resize", background: "linear-gradient(135deg, transparent 50%, #999 50%)", borderRadius: 2 }} onMouseDown={(e) => { e.stopPropagation(); dragRef.current = { mode: "resize", sx: e.clientX, sy: e.clientY, start: { ...box } }; }} title="Растянуть" />
    </div>
  );
}
