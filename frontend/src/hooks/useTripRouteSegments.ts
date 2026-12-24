import { useEffect, useRef, useState } from "react";
import { apiFetch } from "../api/client";
import { appLog } from "../utils/logger";
import { DEFAULT_SEGMENT_COLOR, SEGMENT_COLORS } from "../utils/routeColors";

export type RouteSegment = { id: string; color: string; pointIdxs: number[]; comment?: string };

export function useTripRouteSegments(opts: {
  tripId: string | undefined;
  setActionError: (msg: string | null) => void;
}) {
  const { tripId, setActionError } = opts;
  const [routeSegments, setRouteSegments] = useState<RouteSegment[]>([]);
  const [selectedMainIdxs, setSelectedMainIdxs] = useState<number[]>([]);
  const [activeSegmentId, setActiveSegmentId] = useState<string | null>(null);
  const [focusedSegmentId, setFocusedSegmentId] = useState<string | null>(null);
  const commentTimers = useRef<Record<string, any>>({});
  const pendingComments = useRef<Record<string, { tripId: string; comment: string }>>({});
  const routeSegmentsRef = useRef(routeSegments);
  useEffect(() => { routeSegmentsRef.current = routeSegments; }, [routeSegments]);

  useEffect(() => {
    return () => {
      for (const [segId, t] of Object.entries(commentTimers.current)) {
        clearTimeout(t);
        const pending = pendingComments.current[segId];
        if (pending) {
          // Flush a debounced comment instead of dropping it on unmount.
          void apiFetch(`/trips/${pending.tripId}/segments/${segId}`, { method: "PATCH", body: JSON.stringify({ comment: pending.comment }) }).catch((e) => {
            appLog.warn("trip.segment.comment_save_failed", { segmentId: segId, message: e instanceof Error ? e.message : String(e) });
          });
        }
      }
      commentTimers.current = {};
      pendingComments.current = {};
    };
  }, []);

  useEffect(() => {
    if (!tripId) return;
    (async () => {
      try {
        const r = await apiFetch<{ segments: RouteSegment[] }>(`/trips/${tripId}/segments`);
        const list = Array.isArray(r.segments) ? r.segments.filter((x: any) => x && Array.isArray(x.point_idxs)) : [];
        setRouteSegments(list.map((x: any) => ({ id: String(x.id), color: x.color || DEFAULT_SEGMENT_COLOR, pointIdxs: (x.point_idxs || []).map((n: any) => Number(n)).filter((n: number) => Number.isFinite(n)), comment: x.comment || "" })));
        // migrate localStorage once if server empty
        if (list.length === 0) {
          try {
            const raw = localStorage.getItem(`trip_route_segments:${tripId}`);
            if (raw) {
              const parsed = JSON.parse(raw);
              if (Array.isArray(parsed) && parsed.length > 0) {
                for (const seg of parsed.filter((x: any) => x && Array.isArray(x.pointIdxs))) {
                  try {
                    const created = await apiFetch<{ segment: any }>(`/trips/${tripId}/segments`, { method: "POST", body: JSON.stringify({ point_idxs: seg.pointIdxs, color: seg.color, comment: seg.comment || "" }) });
                    if (created?.segment?.id) {
                      setRouteSegments((prev) => {
                        const exists = prev.some((p) => p.id === created.segment.id);
                        const mapped = { id: String(created.segment.id), color: created.segment.color || seg.color || DEFAULT_SEGMENT_COLOR, pointIdxs: (created.segment.point_idxs || seg.pointIdxs || []).map((n: any) => Number(n)), comment: created.segment.comment || "" };
                        return exists ? prev : [...prev, mapped];
                      });
                    }
                  } catch { /* ignore */ }
                }
                localStorage.removeItem(`trip_route_segments:${tripId}`);
              }
            }
          } catch { /* ignore */ }
        }
      } catch {
        // fallback to localStorage
        try {
          const raw = localStorage.getItem(`trip_route_segments:${tripId}`);
          if (raw) {
            const parsed = JSON.parse(raw);
            if (Array.isArray(parsed)) setRouteSegments(parsed.filter((x: any) => x && Array.isArray(x.pointIdxs)).map((x: any) => ({ id: String(x.id), color: x.color || DEFAULT_SEGMENT_COLOR, pointIdxs: (x.pointIdxs || []).map((n: any) => Number(n)), comment: x.comment || "" })));
          }
        } catch { /* ignore */ }
      }
    })();
  }, [tripId]);

  function toggleMainPointSelection(idx: number) {
    setSelectedMainIdxs((prev) => prev.includes(idx) ? prev.filter((x) => x !== idx) : [...prev, idx]);
  }

  async function createRouteSegment() {
    const pts = selectedMainIdxs.slice().sort((a, b) => a - b);
    if (pts.length < 2 || !tripId) return;
    const color = SEGMENT_COLORS[routeSegments.length % SEGMENT_COLORS.length];
    try {
      const r = await apiFetch<{ segment: any }>(`/trips/${tripId}/segments`, { method: "POST", body: JSON.stringify({ point_idxs: pts, color, comment: "" }) });
      const seg = r.segment;
      const mapped = { id: String(seg.id), color: seg.color || color, pointIdxs: (seg.point_idxs || pts).map((n: any) => Number(n)), comment: seg.comment || "" };
      setRouteSegments((prev) => [...prev, mapped]);
      setSelectedMainIdxs([]);
      setActiveSegmentId(mapped.id);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "Не удалось создать отрезок");
    }
  }

  async function deleteRouteSegment(segId: string) {
    if (!tripId) return;
    const prev = routeSegmentsRef.current;
    const next = prev.filter((s) => s.id !== segId);
    routeSegmentsRef.current = next;
    setRouteSegments(next);
    setActiveSegmentId((cur) => (cur === segId ? null : cur));
    try {
      await apiFetch(`/trips/${tripId}/segments/${segId}`, { method: "DELETE" });
    } catch (e) {
      routeSegmentsRef.current = prev;
      setRouteSegments(prev);
      setActionError(e instanceof Error ? e.message : "Не удалось удалить отрезок");
    }
  }

  function updateRouteSegmentComment(segId: string, comment: string) {
    setRouteSegments((prev) => prev.map((s) => (s.id === segId ? { ...s, comment } : s)));
    if (!tripId) return;
    const timers = commentTimers.current;
    if (timers[segId]) clearTimeout(timers[segId]);
    pendingComments.current[segId] = { tripId, comment };
    timers[segId] = setTimeout(async () => {
      delete pendingComments.current[segId];
      try {
        await apiFetch(`/trips/${tripId}/segments/${segId}`, { method: "PATCH", body: JSON.stringify({ comment }) });
      } catch (e) {
        appLog.warn("trip.segment.comment_save_failed", { segmentId: segId, message: e instanceof Error ? e.message : String(e) });
      }
    }, 500);
  }

  return {
    routeSegments, setRouteSegments,
    selectedMainIdxs, setSelectedMainIdxs,
    activeSegmentId, setActiveSegmentId,
    focusedSegmentId, setFocusedSegmentId,
    toggleMainPointSelection, createRouteSegment, deleteRouteSegment, updateRouteSegmentComment,
    segmentColors: SEGMENT_COLORS,
  };
}
