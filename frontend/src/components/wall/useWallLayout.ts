import { useEffect, useRef, useState } from "react";
import type { MouseEvent as ReactMouseEvent } from "react";
import { apiFetch } from "../../api/client";
import { appLog } from "../../utils/logger";

export type WallRect = { x:number; y:number; w:number; h:number };
export type WallTrip = { id: string; wall_x?: number | null; wall_y?: number | null; wall_w?: number | null; wall_h?: number | null; wall_order?: number | null };

function snap(v: number) { return Math.round(v / 24) * 24; }

function rectsOverlap(a: WallRect, b: WallRect) {
  return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
}

export function computeWallLayout<T extends WallTrip>(list: T[], canvasWidth: number): Record<string, WallRect> {
  const next: Record<string, WallRect> = {};
  let autoX = 20, autoY = 20, rowH = 0;
  const maxW = Math.max(600, canvasWidth - 40);
  for (const t of list) {
    const hasPos = typeof t.wall_x === 'number' && typeof t.wall_y === 'number';
    const anyT: any = t;
    const w = typeof t.wall_w === "number" ? t.wall_w : (anyT.wall_size === "s" ? 220 : anyT.wall_size === "l" ? 400 : 290);
    const h = typeof t.wall_h === "number" ? t.wall_h : (anyT.wall_size === "s" ? 170 : anyT.wall_size === "l" ? 320 : 235);
    const rw = Math.max(200, Math.min(1000, w < 24 ? w * 120 : w));
    const rh = Math.max(150, Math.min(900, h < 24 ? h * 120 : h));
    let x = hasPos ? (t.wall_x as number) : autoX;
    let y = hasPos ? (t.wall_y as number) : autoY;
    if (!hasPos) {
      if (autoX + rw > maxW) { autoX = 20; autoY += rowH + 20; rowH = 0; x = autoX; y = autoY; }
      autoX += rw + 20; rowH = Math.max(rowH, rh);
    }
    next[t.id] = { x: Math.max(0, x), y: Math.max(0, y), w: rw, h: rh };
  }
  const ids = list.map(t => t.id);
  for (let i=0;i<ids.length;i++){
    for (let j=0;j<i;j++){
      const a=next[ids[i]], b=next[ids[j]];
      const ti: any = list[i];
      if (a && b && rectsOverlap(a,b) && !(typeof ti.wall_x === 'number' && typeof ti.wall_y === 'number')) {
        a.y = b.y + b.h + 20;
      }
    }
  }
  return next;
}

const WALL_LAYOUT_PENDING_KEY_BASE = "wall_layout_pending_v1";
type PendingItem = { trip_id: string; wall_x: number; wall_y: number; wall_w: number; wall_h: number; expected_updated_at?: string };
type PendingPayload = { items: PendingItem[] };

function pendingKey(scopeKey?: string | null) {
  const scope = (scopeKey || "").trim();
  return scope ? `${WALL_LAYOUT_PENDING_KEY_BASE}:${scope}` : WALL_LAYOUT_PENDING_KEY_BASE;
}

function readPending(scopeKey?: string | null): PendingPayload | null {
  try {
    const raw = localStorage.getItem(pendingKey(scopeKey));
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !Array.isArray(parsed.items)) return null;
    return { items: parsed.items.filter((i: any) => i && typeof i.trip_id === "string") };
  } catch {
    return null;
  }
}

function writePending(payload: PendingPayload, scopeKey?: string | null) {
  try { localStorage.setItem(pendingKey(scopeKey), JSON.stringify(payload)); } catch { /* ignore */ }
}

function clearPending(scopeKey?: string | null) {
  try { localStorage.removeItem(pendingKey(scopeKey)); } catch { /* ignore */ }
}

function samePending(a: PendingPayload | null, b: PendingPayload | null) {
  return JSON.stringify(a?.items || []) === JSON.stringify(b?.items || []);
}

function mergePending(base: PendingPayload | null, next: PendingPayload): PendingPayload {
  const byId = new Map<string, PendingItem>();
  for (const it of base?.items || []) byId.set(it.trip_id, it);
  for (const it of next.items || []) byId.set(it.trip_id, { ...byId.get(it.trip_id), ...it });
  return { items: Array.from(byId.values()) };
}

export function useWallLayout(
  trips: WallTrip[],
  getExpectedUpdatedAt?: (tripId: string) => string | null | undefined,
  opts?: { scopeKey?: string | null; onSaved?: () => void | Promise<void> },
) {
  const [layout, setLayout] = useState<Record<string, WallRect>>({});
  const layoutRef = useRef<Record<string, WallRect>>({});
  const dragRef = useRef<{ id: string; mode: 'move'|'resize'; sx:number; sy:number; ox:number; oy:number; ow:number; oh:number; oz:number; snapshot: Record<string,WallRect> } | null>(null);
  const getExpectedUpdatedAtRef = useRef(getExpectedUpdatedAt);
  const scopeKeyRef = useRef(opts?.scopeKey ?? null);
  const onSavedRef = useRef(opts?.onSaved);
  const [maxZ, setMaxZ] = useState(10);
  const [saveStatus, setSaveStatus] = useState<'idle'|'saving'|'saved'|'error'|'conflict'>('idle');
  const flushInFlightRef = useRef<Promise<void> | null>(null);
  const savedTimerRef = useRef<number | null>(null);

  const setSavedStatus = () => {
    setSaveStatus('saved');
    if (savedTimerRef.current) window.clearTimeout(savedTimerRef.current);
    savedTimerRef.current = window.setTimeout(() => setSaveStatus((s) => s === 'saved' ? 'idle' : s), 1200);
  };

  useEffect(() => () => { if (savedTimerRef.current) window.clearTimeout(savedTimerRef.current); }, []);

  useEffect(() => { layoutRef.current = layout; }, [layout]);
  useEffect(() => { getExpectedUpdatedAtRef.current = getExpectedUpdatedAt; }, [getExpectedUpdatedAt]);
  useEffect(() => { scopeKeyRef.current = opts?.scopeKey ?? null; }, [opts?.scopeKey]);
  useEffect(() => { onSavedRef.current = opts?.onSaved; }, [opts?.onSaved]);

  const flushPending = async () => {
    if (flushInFlightRef.current) return flushInFlightRef.current;
    const run = (async () => {
      const scopeKey = scopeKeyRef.current;
      const pending = readPending(scopeKey);
      if (!pending || pending.items.length === 0) {
        clearPending(scopeKey);
        return;
      }
      setSaveStatus('saving');
      try {
        await apiFetch('/wall/layout', { method: 'PATCH', body: JSON.stringify(pending) });
        // Only clear if no newer pending was merged while request was in flight.
        const current = readPending(scopeKey);
        if (samePending(current, pending)) clearPending(scopeKey);
        setSavedStatus();
        await onSavedRef.current?.();
      } catch (e) {
        const msg = e instanceof Error ? e.message : String(e);
        const conflict = msg.includes('409') || msg.toLowerCase().includes('conflict') || msg.includes('изменена');
        if (conflict) {
          clearPending(scopeKey);
          setSaveStatus('conflict');
        } else {
          // keep pending for next attempt
          setSaveStatus('error');
        }
      }
    })().finally(() => { flushInFlightRef.current = null; });
    flushInFlightRef.current = run;
    return run;
  };

  useEffect(() => {
    const scopeKey = opts?.scopeKey ?? null;
    // One-time migration from legacy global key to user-scoped key.
    if (scopeKey) {
      const scoped = readPending(scopeKey);
      const legacy = readPending(null);
      if ((!scoped || scoped.items.length === 0) && legacy && legacy.items.length > 0) {
        writePending(legacy, scopeKey);
        clearPending(null);
      }
    }
    const onOnline = () => { void flushPending(); };
    void flushPending();
    window.addEventListener('online', onOnline);
    return () => window.removeEventListener('online', onOnline);
  }, [opts?.scopeKey]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const m = Math.max(10, ...trips.map(t => typeof t.wall_order === 'number' ? t.wall_order : 0));
    setMaxZ(m);
  }, [trips]);

  useEffect(() => {
    let raf = 0;
    let lastEv: MouseEvent | null = null;
    const applyMove = () => {
      raf = 0;
      const e = lastEv;
      const d = dragRef.current; if (!d || !e) return;
      const dx = e.clientX - d.sx;
      const dy = e.clientY - d.sy;
      setLayout((prev) => {
        const next = { ...prev };
        const cur = next[d.id] || { x: d.ox, y: d.oy, w: d.ow, h: d.oh };
        if (d.mode === 'move') {
          next[d.id] = { ...cur, x: Math.max(12, snap(d.ox + dx)), y: Math.max(12, snap(d.oy + dy)) };
        } else {
          next[d.id] = { ...cur, w: Math.max(200, snap(d.ow + dx)), h: Math.max(150, snap(d.oh + dy)) };
        }
        const moving = next[d.id];
        const ids = Object.keys(next).filter((id) => id !== d.id);
        for (const id of ids) {
          const b = { ...next[id] };
          const a = moving;
          const overlapX = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
          const overlapY = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
          if (overlapX <= 0 || overlapY <= 0) continue;
          const pushX = overlapX - 56;
          const pushY = overlapY - 56;
          if (pushX <= 0 && pushY <= 0) continue;
          if ((pushX > 0 && pushX < pushY) || pushY <= 0) {
            const dir = (a.x + a.w/2) < (b.x + b.w/2) ? 1 : -1;
            b.x = Math.max(12, b.x + dir * Math.min(pushX, 8));
          } else {
            const dir = (a.y + a.h/2) < (b.y + b.h/2) ? 1 : -1;
            b.y = Math.max(12, b.y + dir * Math.min(pushY, 8));
          }
          next[id] = b;
        }
        return next;
      });
    };
    function onMove(e: MouseEvent) {
      if (!dragRef.current) return;
      lastEv = e;
      if (!raf) raf = window.requestAnimationFrame(applyMove);
    }
    async function onUp() {
      if (raf) { window.cancelAnimationFrame(raf); raf = 0; }
      if (lastEv) applyMove();
      lastEv = null;
      const d = dragRef.current; if (!d) return;
      dragRef.current = null;
      const snapShot = layoutRef.current;
      const before = d.snapshot || {};
      const changed = Object.entries(snapShot).filter(([id, cur]) => {
        const b = before[id];
        if (!b) return true;
        return b.x !== cur.x || b.y !== cur.y || b.w !== cur.w || b.h !== cur.h;
      });
      if (changed.length === 0) return;
      const payload: PendingPayload = { items: changed.map(([id, cur]) => ({ trip_id: id, wall_x: cur.x, wall_y: cur.y, wall_w: cur.w, wall_h: cur.h, expected_updated_at: getExpectedUpdatedAtRef.current?.(id) ?? undefined })) };
      // Merge with existing pending so older unsent moves are not lost.
      const scopeKey = scopeKeyRef.current;
      const merged = mergePending(readPending(scopeKey), payload);
      writePending(merged, scopeKey);
      if (flushInFlightRef.current) {
        // Let the current flush finish; next online/mount/manual save will pick up merged payload.
        return;
      }
      setSaveStatus('saving');
      let lastErr: unknown = null;
      for (let attempt = 0; attempt < 2; attempt++) {
        try {
          await apiFetch('/wall/layout', { method: 'PATCH', body: JSON.stringify(merged) });
          const current = readPending(scopeKey);
          if (samePending(current, merged)) clearPending(scopeKey);
          setSavedStatus();
          await onSavedRef.current?.();
          lastErr = null;
          break;
        } catch (e) {
          lastErr = e;
        }
      }
      if (lastErr) {
        appLog.warn('wall.layout.save_failed', { message: lastErr instanceof Error ? lastErr.message : String(lastErr) });
        const msg = lastErr instanceof Error ? lastErr.message : String(lastErr);
        const conflict = msg.includes('409') || msg.toLowerCase().includes('conflict') || msg.includes('изменена');
        if (conflict) {
          clearPending(scopeKey);
          setSaveStatus('conflict');
        } else {
          writePending(merged, scopeKey);
          setSaveStatus('error');
        }
      }
    }
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    return () => { window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp); if (raf) window.cancelAnimationFrame(raf); };
  }, []);

  const startDrag = (id: string, mode: 'move'|'resize', e: ReactMouseEvent, rect: WallRect, z: number) => {
    dragRef.current = { id, mode, sx: e.clientX, sy: e.clientY, ox: rect.x, oy: rect.y, ow: rect.w, oh: rect.h, oz: z, snapshot: { ...layoutRef.current } };
  };

  const bringToFrontZ = (_id: string) => {
    setMaxZ((z) => z + 1);
  };

  const setRect = (id: string, rect: WallRect) => setLayout(prev => ({ ...prev, [id]: rect }));
  const clearSaveStatus = () => setSaveStatus('idle');

  return { layout, setLayout, layoutRef, startDrag, bringToFrontZ, maxZ, setMaxZ, setRect, dragRef, saveStatus, clearSaveStatus };
}
