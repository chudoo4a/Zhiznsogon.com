import { useEffect, useRef } from "react";
import { useMap, useMapEvents } from "react-leaflet";

export function MapClickHandler({
  bindMediaId,
  onPick,
  isDrawingRoute,
  onAddDrawPoint,
}: {
  bindMediaId: string | null;
  onPick: (lat: number, lng: number) => void;
  isDrawingRoute?: boolean;
  onAddDrawPoint?: (lat: number, lng: number) => void;
}) {
  useMapEvents({
    click(e) {
      if (isDrawingRoute && onAddDrawPoint) {
        onAddDrawPoint(e.latlng.lat, e.latlng.lng);
        return;
      }
      if (!bindMediaId) return;
      onPick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

export function MapController({ center, zoom, fitKey }: { center: [number, number]; zoom: number; fitKey: string }) {
  const map = useMap();
  const lastKeyRef = useRef<string>("");
  useEffect(() => {
    if (!fitKey || fitKey === lastKeyRef.current) return;
    lastKeyRef.current = fitKey;
    map.setView(center, zoom);
  }, [fitKey, map, center, zoom]);
  return null;
}

export function InvalidateSizeOnChange({ w, h }: { w: number; h: number }) {
  const map = useMap();
  useEffect(() => {
    const t = window.setTimeout(() => { map.invalidateSize(); }, 60);
    return () => window.clearTimeout(t);
  }, [w, h, map]);
  return null;
}

export function safeMediaUrl(base: string, p?: string | null): string | null {
  if (!p || typeof p !== "string") return null;
  if (!p.startsWith("/") || p.startsWith("//")) return null;
  return base + p;
}
