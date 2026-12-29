import { useEffect, useRef, useState } from "react";
import { Marker, Popup, Polyline, CircleMarker, useMap } from "react-leaflet";
import L from "leaflet";
import { apiFetch, getAuthToken } from "../../api/client";
import { snapToRoute } from "../../utils/geo";
import { MapClickHandler, MapController, safeMediaUrl } from "./TripMapHelpers";
import { AppButton } from "../ui";

type RoutePoint = { lat: number; lng: number; elevation?: number | null; time?: string | null; label?: string | null; manual?: boolean };
type MediaItem = {
  id: string;
  file_name: string;
  media_type: string;
  thumb_url?: string | null;
  file_url?: string | null;
  coordinate_lat?: number | null;
  coordinate_lng?: number | null;
};

type MapViewProps = {
  center: [number, number];
  zoom: number;
  fitKey: string;
  bindMediaId: string | null;
  onPickMap: (lat: number, lng: number) => void;
  isDrawingRoute?: boolean;
  onAddDrawPoint?: (lat: number, lng: number, label?: string | null) => void;
  onUpdateDrawPoint?: (idx: number, lat: number, lng: number) => void;
  drawnPoints?: RoutePoint[];
  routePoints: RoutePoint[];
  showRoutePoints: boolean;
  downsampledRoutePoints: RoutePoint[];
  mediaWithCoords: MediaItem[];
  base: string;
  onUnbind: (mediaId: string) => Promise<void>;
  setActionError: (v: string | null) => void;
  loadData: (opts?: { silent?: boolean }) => Promise<void>;
  canEdit?: boolean;
  routeSegments?: {id:string;color:string;pointIdxs:number[];comment?:string}[];
  selectedMainIdxs?: number[];
  onSegmentClick?: (id: string) => void;
  focusedSegmentId?: string | null;
  onMapReady?: (map: L.Map) => void;
  toolMarkers?: { id: string; lat: number; lng: number; kind: "note" | "calculator" | "photo" | "album"; text?: string; mediaId?: string | null; mediaUrl?: string | null; mediaThumbUrl?: string | null; mediaName?: string | null; mediaItems?: Array<{ id: string; url: string | null; thumbUrl: string | null; name: string | null }>; expensesPreview?: Array<{ id: string; title: string; amount: number; currency: string }>; expensesCount?: number; totalAmount?: number; currency?: string }[];
  onToolMarkerClick?: (marker: { id: string; kind: "note" | "calculator" | "photo" | "album" }) => void;
  onDeleteToolMarker?: (marker: { id: string; kind: "note" | "calculator" | "photo" | "album" }) => void;
  onAddPhotoToMarker?: (markerId: string) => void;
  onOpenPhotoMarker?: (marker: { id: string; mediaUrl?: string | null; mediaName?: string | null }) => void;
  onOpenAlbumMarker?: (markerId: string) => void;
  focusedToolMarkerId?: string | null;
  focusedToolMarkerNonce?: number;
};

export function TripRouteMapView(props: MapViewProps) {
  const { center, zoom: propZoom, fitKey, bindMediaId, onPickMap, isDrawingRoute, onAddDrawPoint, onUpdateDrawPoint, drawnPoints = [], routePoints, showRoutePoints, downsampledRoutePoints, mediaWithCoords, base, onUnbind, setActionError, loadData, canEdit = true, routeSegments = [], selectedMainIdxs = [], onSegmentClick, focusedSegmentId = null, onMapReady, toolMarkers = [], onToolMarkerClick, onDeleteToolMarker, onAddPhotoToMarker, onOpenPhotoMarker, onOpenAlbumMarker, focusedToolMarkerId = null, focusedToolMarkerNonce = 0 } = props;
  const [selectedToolMarkerId, setSelectedToolMarkerId] = useState<string | null>(null);
  const markerRefs = useRef<Record<string, L.Marker | L.CircleMarker | null>>({});
  const lastFocusNonceRef = useRef(0);
  const map = useMap();
  useEffect(() => { onMapReady?.(map); }, [map, onMapReady]);
  useEffect(() => {
    if (!focusedToolMarkerId) return;
    if (focusedToolMarkerNonce === lastFocusNonceRef.current) return;
    const m = toolMarkers.find((tm) => tm.id === focusedToolMarkerId);
    if (!m) return;
    lastFocusNonceRef.current = focusedToolMarkerNonce;
    setSelectedToolMarkerId(m.id);
    map.panTo([m.lat, m.lng], { animate: true });
    // open popup after pan/render
    setTimeout(() => {
      const ref = markerRefs.current[m.id] as any;
      if (ref && typeof ref.openPopup === "function") ref.openPopup();
    }, 60);
  }, [focusedToolMarkerId, focusedToolMarkerNonce, toolMarkers, map]);
  const [zoom, setZoom] = useState(map.getZoom());
  const fittedRouteRef = useRef(false);
  useEffect(() => {
    if (routePoints.length === 0) {
      fittedRouteRef.current = false;
      return;
    }
    if (!fittedRouteRef.current && routePoints.length >= 1) {
      if (routePoints.length === 1) {
        map.setView([routePoints[0].lat, routePoints[0].lng], 14);
      } else {
        const bounds = L.latLngBounds(routePoints.map((p) => L.latLng(p.lat, p.lng)));
        map.fitBounds(bounds, { padding: [30, 30] });
      }
      fittedRouteRef.current = true;
    }
  }, [routePoints, map]);
  useEffect(() => {
    const onZoom = () => setZoom(map.getZoom());
    map.on("zoomend", onZoom);
    return () => { map.off("zoomend", onZoom); };
  }, [map]);

  useEffect(() => {
    const src = drawnPoints.length > 0 ? drawnPoints : routePoints;
    if (focusedSegmentId) {
      const seg = routeSegments.find((s) => s.id === focusedSegmentId);
      if (!seg) return;
      const valid = seg.pointIdxs.filter((i) => i >= 0 && i < src.length).sort((a,b)=>a-b);
      if (valid.length < 1) return;
      const pts = src.slice(valid[0], valid[valid.length - 1] + 1);
      if (pts.length === 1) { map.setView([pts[0].lat, pts[0].lng], 14); return; }
      if (pts.length > 1) { map.fitBounds(L.latLngBounds(pts.map((p) => L.latLng(p.lat, p.lng))), { padding: [40, 40], maxZoom: 16 }); }
      return;
    }
    // when focus cleared, fit whole route
    if (src.length === 1) { map.setView([src[0].lat, src[0].lng], 14); return; }
    if (src.length > 1) { map.fitBounds(L.latLngBounds(src.map((p) => L.latLng(p.lat, p.lng))), { padding: [30, 30] }); }
  }, [focusedSegmentId, routeSegments, drawnPoints, routePoints, map]);
  const iconSize = Math.max(18, Math.min(48, zoom * 4));
  return (
    <>
      <MapController center={center} zoom={propZoom} fitKey={fitKey} />
      <MapClickHandler bindMediaId={canEdit ? bindMediaId : null} onPick={onPickMap} isDrawingRoute={canEdit && !!isDrawingRoute} onAddDrawPoint={onAddDrawPoint} />
      {drawnPoints.length > 1 && !focusedSegmentId && (
        <Polyline positions={drawnPoints.map((p) => [p.lat, p.lng])} pathOptions={{ color: "red", weight: 4 }} />
      )}
      {routeSegments.filter((seg) => !focusedSegmentId || seg.id === focusedSegmentId).map((seg) => {
        const src = drawnPoints.length > 0 ? drawnPoints : routePoints;
        const valid = seg.pointIdxs.filter((i) => i >= 0 && i < src.length).sort((a,b)=>a-b);
        if (valid.length < 2) return null;
        const start = valid[0];
        const end = valid[valid.length - 1];
        const pts = src.slice(start, end + 1);
        if (pts.length < 2) return null;
        return [
          <Polyline key={`seg-hit-${seg.id}`} positions={pts.map((p) => [p.lat, p.lng])} pathOptions={{ color: seg.color, weight: 20, opacity: 0.001 }} eventHandlers={{ click: () => { if (!bindMediaId && !isDrawingRoute) onSegmentClick?.(seg.id); } }} />,
          <Polyline key={`seg-${seg.id}`} positions={pts.map((p) => [p.lat, p.lng])} pathOptions={{ color: seg.color, weight: 7, opacity: 0.95 }} eventHandlers={{ click: () => { if (!bindMediaId && !isDrawingRoute) onSegmentClick?.(seg.id); } }} />,
        ];
      })}
      {!focusedSegmentId && (() => {
        const src = drawnPoints.length > 0 ? drawnPoints : routePoints;
        const valid = selectedMainIdxs.filter((i) => i >= 0 && i < src.length).sort((a,b)=>a-b);
        if (valid.length < 2) return null;
        const pts = src.slice(valid[0], valid[valid.length - 1] + 1);
        if (pts.length < 2) return null;
        return <Polyline positions={pts.map((p) => [p.lat, p.lng])} pathOptions={{ color: "#ff00ff", weight: 7, opacity: 0.9, dashArray: "10 6" }} />;
      })()}
      {!focusedSegmentId && drawnPoints.map((p, idx) => {
        // Show only main/manual points (and endpoints when no manual points exist) to avoid clutter.
        const manualOnly = drawnPoints.filter((x) => x.manual);
        const showMarker = manualOnly.length > 0 ? !!p.manual : (idx === 0 || idx === drawnPoints.length - 1);
        if (!showMarker) return null;
        return (
        <Marker
          key={`draw-${idx}`}
          position={[p.lat, p.lng]}
          draggable
          eventHandlers={{
            dragend: (e) => {
              const pos = e.target.getLatLng();
              onUpdateDrawPoint?.(idx, pos.lat, pos.lng);
            },
          }}
        >
          <Popup>{p.label || `Точка ${idx + 1}`}</Popup>
        </Marker>
        );
      })}
      {!isDrawingRoute && routePoints.length > 1 && !focusedSegmentId && (
        <Polyline positions={routePoints.map((p) => [p.lat, p.lng])} pathOptions={{ color: "blue" }} />
      )}
      {!isDrawingRoute && routePoints.length >= 1 && (
        <Marker position={[routePoints[0].lat, routePoints[0].lng]}>
          <Popup>Старт маршрута</Popup>
        </Marker>
      )}
      {!isDrawingRoute && routePoints.length > 1 && (
        <Marker position={[routePoints[routePoints.length - 1].lat, routePoints[routePoints.length - 1].lng]}>
          <Popup>Финиш маршрута</Popup>
        </Marker>
      )}
      {showRoutePoints && !isDrawingRoute &&
        routePoints.filter((p) => p.manual).map((p, idx) => (
          <CircleMarker
            key={`rp-main-${p.lat.toFixed(5)}-${p.lng.toFixed(5)}-${idx}`}
            center={[p.lat, p.lng]}
            radius={Math.max(5, Math.min(9, zoom * 0.7))}
            pathOptions={{ color: "#2e7d32", fillColor: "#2e7d32", fillOpacity: 0.9 }}
          >
            <Popup>{p.label || `Основная точка ${idx + 1}`}</Popup>
          </CircleMarker>
        ))}
      {mediaWithCoords.map((m) => {
        const thumbSrc = safeMediaUrl(base, m.thumb_url, { token: getAuthToken() });
        const original = { lat: Number(m.coordinate_lat), lng: Number(m.coordinate_lng) };
        const display = snapToRoute(original, routePoints, 0.05);
        const icon =
          thumbSrc && m.media_type === "photo"
            ? L.divIcon({
                className: "",
                html: `<div style="width:${iconSize}px;height:${iconSize}px;border-radius:50%;overflow:hidden;border:2px solid #6a1b9a;box-shadow:0 1px 4px rgba(0,0,0,0.4);background:#fff;"><img src="${thumbSrc.replace(/"/g, "&quot;")}" style="width:100%;height:100%;object-fit:cover;display:block;" alt=""/></div>`,
                iconSize: [iconSize, iconSize],
                iconAnchor: [iconSize / 2, iconSize / 2],
              })
            : undefined;
        return (
          <Marker
            key={m.id}
            position={[display.lat, display.lng]}
            draggable={canEdit}
            {...(icon ? { icon } : {})}
            eventHandlers={canEdit ? {
              dragend: (e) => {
                const pos = e.target.getLatLng();
                void (async () => {
                  try {
                    setActionError(null);
                    await apiFetch(`/media/${m.id}`, {
                      method: "PATCH",
                      body: JSON.stringify({ lat: pos.lat, lng: pos.lng }),
                    });
                    await loadData({ silent: true });
                  } catch (err) {
                    setActionError(err instanceof Error ? err.message : "Не удалось переместить маркер");
                  }
                })();
              },
            } : {}}
          >
            <Popup>
              <div>
                <strong>{m.file_name}</strong>
                <br />
                {thumbSrc && (
                  <img
                    src={thumbSrc}
                    alt={m.file_name}
                    style={{ maxWidth: 200, display: "block", marginTop: 4 }}
                  />
                )}
                {canEdit && (
                  <div style={{ marginTop: 8 }}>
                    <AppButton
                      size="small"
                      variant="outlined"
                      onClick={() => {
                        if (window.confirm("Удалить привязку координат у этого фото? Маркер будет убран с карты.")) {
                          void onUnbind(m.id);
                        }
                      }}
                    >
                      Удалить привязку
                    </AppButton>
                  </div>
                )}
              </div>
            </Popup>
          </Marker>
        );
      })}
      {toolMarkers.map((m) => {
        if (m.kind === "calculator") {
          const isFocused = focusedToolMarkerId === m.id;
          const icon = L.divIcon({
            className: "",
            html: `<div style="width:36px;height:36px;display:flex;align-items:center;justify-content:center;background:${isFocused ? 'rgba(183,215,239,0.85)' : 'rgba(255,255,255,0.35)'};border:2px solid ${isFocused ? '#1f4f7a' : 'rgba(26,43,60,0.45)'};border-radius:8px;backdrop-filter:blur(2px);box-shadow:${isFocused ? '0 0 0 4px rgba(31,79,122,0.18), 0 2px 8px rgba(0,0,0,0.25)' : '0 2px 6px rgba(0,0,0,0.2)'};color:#1a2b3c;transform:${isFocused ? 'scale(1.08)' : 'scale(1)'};">
              <svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="currentColor"><path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 16H5V5h14v14z"/><path d="M6.25 7.72h5v1.5h-5zM13 15.75h5v1.5h-5zM13 13.25h5v1.5h-5zM8 18h1.5v-2h2v-1.5h-2v-2H8v2H6V16h2zm6.09-7.05 1.41-1.41 1.41 1.41 1.06-1.06-1.41-1.42 1.41-1.41L16.91 6 15.5 7.41 14.09 6l-1.06 1.06 1.41 1.41-1.41 1.42z"/></svg>
            </div>`,
            iconSize: [36, 36],
            iconAnchor: [18, 18],
          });
          return (
            <Marker
              key={m.id}
              ref={(r: any) => { markerRefs.current[m.id] = r; }}
              position={[m.lat, m.lng]}
              icon={icon}
              eventHandlers={{
                click: () => {
                  if (selectedToolMarkerId === m.id) {
                    onToolMarkerClick?.({ id: m.id, kind: m.kind });
                  } else {
                    setSelectedToolMarkerId(m.id);
                  }
                },
              }}
            >
              <Popup closeButton={false} eventHandlers={{ remove: () => setSelectedToolMarkerId((cur) => (cur === m.id ? null : cur)) }}>
                <div style={{ fontSize: 12, minWidth: 180, maxWidth: 260 }}>
                  <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 10 }}>
                    <b style={{ color: "#1a2b3c", lineHeight: 1.2 }}>Калькулятор точки</b>
                    <button
                      type="button"
                      title="Удалить калькулятор точки"
                      aria-label="Удалить калькулятор точки"
                      onClick={() => onDeleteToolMarker?.({ id: m.id, kind: m.kind })}
                      style={{ border: "none", background: "transparent", color: "#c62828", cursor: "pointer", fontSize: 18, lineHeight: 1, padding: 0, marginTop: -2 }}
                    >
                      ×
                    </button>
                  </div>
                  <div style={{ marginTop: 6, color: "#1a2b3c" }}>
                    {(!m.expensesPreview || m.expensesPreview.length === 0) ? (
                      <div style={{ color: "#5b6a75" }}>Расходов пока нет.</div>
                    ) : (
                      <div style={{ display: "grid", gap: 4 }}>
                        {m.expensesPreview.slice(0, 5).map((e) => (
                          <div key={e.id} style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                            <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{e.title}</span>
                            <span style={{ whiteSpace: "nowrap", color: "#5b6a75" }}>{Number(e.amount).toFixed(2)} {e.currency}</span>
                          </div>
                        ))}
                        {(m.expensesCount || 0) > 5 && <div style={{ color: "#5b6a75" }}>…и ещё {(m.expensesCount || 0) - 5}</div>}
                        <div style={{ marginTop: 2, fontWeight: 600 }}>Итого: {Number(m.totalAmount || 0).toFixed(2)} {m.currency || "RUB"}</div>
                      </div>
                    )}
                  </div>
                  <div style={{ marginTop: 8, color: "#5b6a75" }}>Повторный клик по маркеру — открыть калькулятор.</div>
                </div>
              </Popup>
            </Marker>
          );
        }
        if (m.kind === "photo") {
          const isFocused = focusedToolMarkerId === m.id;
          const thumb = safeMediaUrl(base, m.mediaThumbUrl, { token: getAuthToken() });
          const full = safeMediaUrl(base, m.mediaUrl, { token: getAuthToken() });
          const photoIcon = L.divIcon({
            className: "",
            html: thumb
              ? `<div style="width:34px;height:34px;border-radius:7px;overflow:hidden;border:2px solid ${isFocused ? '#1f4f7a' : 'rgba(26,43,60,0.45)'};box-shadow:${isFocused ? '0 0 0 4px rgba(31,79,122,0.18), 0 2px 8px rgba(0,0,0,0.25)' : '0 2px 6px rgba(0,0,0,0.2)'};background:#fff;"><img src="${thumb}" style="width:100%;height:100%;object-fit:cover;display:block;" /></div>`
              : `<div style="width:36px;height:36px;display:flex;align-items:center;justify-content:center;background:${isFocused ? 'rgba(183,215,239,0.85)' : 'rgba(255,255,255,0.35)'};border:2px solid ${isFocused ? '#1f4f7a' : 'rgba(26,43,60,0.45)'};border-radius:8px;backdrop-filter:blur(2px);box-shadow:${isFocused ? '0 0 0 4px rgba(31,79,122,0.18), 0 2px 8px rgba(0,0,0,0.25)' : '0 2px 6px rgba(0,0,0,0.2)'};color:#1a2b3c;">
                  <svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="currentColor"><path d="M20 4h-3.17L15 2H9L7.17 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 14H4V6h4.05l1.83-2h4.24l1.83 2H20v12zM12 7c-2.76 0-5 2.24-5 5s2.24 5 5 5 5-2.24 5-5-2.24-5-5-5zm0 8c-1.65 0-3-1.35-3-3s1.35-3 3-3 3 1.35 3 3-1.35 3-3 3z"/></svg>
                </div>`,
            iconSize: thumb ? [34, 34] : [36, 36],
            iconAnchor: thumb ? [17, 17] : [18, 18],
          });
          return (
            <Marker
              key={m.id}
              ref={(r: any) => { markerRefs.current[m.id] = r; }}
              position={[m.lat, m.lng]}
              icon={photoIcon}
              eventHandlers={{
                click: () => {
                  if (selectedToolMarkerId === m.id && full) {
                    onOpenPhotoMarker?.({ id: m.id, mediaUrl: full, mediaName: m.mediaName || null });
                  } else {
                    setSelectedToolMarkerId(m.id);
                  }
                },
              }}
            >
              <Popup closeButton={false} eventHandlers={{ remove: () => setSelectedToolMarkerId((cur) => (cur === m.id ? null : cur)) }}>
                <div style={{ fontSize: 12, minWidth: 180, maxWidth: 260 }}>
                  <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 10 }}>
                    <b style={{ color: "#1a2b3c", lineHeight: 1.2 }}>Фото</b>
                    <button type="button" title="Удалить метку" aria-label="Удалить метку" onClick={() => onDeleteToolMarker?.({ id: m.id, kind: m.kind })} style={{ border: "none", background: "transparent", color: "#c62828", cursor: "pointer", fontSize: 18, lineHeight: 1, padding: 0, marginTop: -2 }}>×</button>
                  </div>
                  {full ? (
                    <div style={{ marginTop: 8 }}>
                      <img src={full} alt={m.mediaName || "Фото"} style={{ width: "100%", maxHeight: 180, objectFit: "cover", borderRadius: 6, display: "block", cursor: "pointer" }} onClick={() => onOpenPhotoMarker?.({ id: m.id, mediaUrl: full, mediaName: m.mediaName || null })} />
                      <div style={{ marginTop: 6, color: "#5b6a75" }}>Повторный клик — открыть фото в полном размере.</div>
                    </div>
                  ) : (
                    <div style={{ marginTop: 8 }}>
                      <button type="button" onClick={() => onAddPhotoToMarker?.(m.id)} style={{ display: "inline-flex", alignItems: "center", gap: 6, padding: "8px 10px", borderRadius: 8, border: "1px solid #9bbad1", background: "#F7FBFF", color: "#1a2b3c", cursor: "pointer" }}>+ Добавить фото</button>
                    </div>
                  )}
                </div>
              </Popup>
            </Marker>
          );
        }
        if (m.kind === "album") {
          const isFocused = focusedToolMarkerId === m.id;
          const items = m.mediaItems || [];
          const albumIcon = L.divIcon({
            className: "",
            html: `<div style="width:36px;height:36px;display:flex;align-items:center;justify-content:center;background:${isFocused ? 'rgba(183,215,239,0.85)' : 'rgba(255,255,255,0.35)'};border:2px solid ${isFocused ? '#1f4f7a' : 'rgba(26,43,60,0.45)'};border-radius:8px;backdrop-filter:blur(2px);box-shadow:${isFocused ? '0 0 0 4px rgba(31,79,122,0.18), 0 2px 8px rgba(0,0,0,0.25)' : '0 2px 6px rgba(0,0,0,0.2)'};color:#1a2b3c;">
              <svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="currentColor"><path d="M20 4v12H8V4h12m0-2H8c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm-8.5 9.67 1.69 2.26 2.48-3.1L19 15H9zM2 6v14c0 1.1.9 2 2 2h14v-2H4V6H2z"/></svg>
            </div>`,
            iconSize: [36, 36],
            iconAnchor: [18, 18],
          });
          return (
            <Marker
              key={m.id}
              ref={(r: any) => { markerRefs.current[m.id] = r; }}
              position={[m.lat, m.lng]}
              icon={albumIcon}
              eventHandlers={{
                click: () => {
                  if (selectedToolMarkerId === m.id && items.length > 0) {
                    onOpenAlbumMarker?.(m.id);
                  } else {
                    setSelectedToolMarkerId(m.id);
                  }
                },
              }}
            >
              <Popup closeButton={false} eventHandlers={{ remove: () => setSelectedToolMarkerId((cur) => (cur === m.id ? null : cur)) }}>
                <div style={{ fontSize: 12, minWidth: 200, maxWidth: 280 }}>
                  <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 10 }}>
                    <b style={{ color: "#1a2b3c", lineHeight: 1.2 }}>Альбом</b>
                    <button type="button" title="Удалить метку" aria-label="Удалить метку" onClick={() => onDeleteToolMarker?.({ id: m.id, kind: m.kind })} style={{ border: "none", background: "transparent", color: "#c62828", cursor: "pointer", fontSize: 18, lineHeight: 1, padding: 0, marginTop: -2 }}>×</button>
                  </div>
                  {items.length > 0 ? (
                    <div style={{ marginTop: 8 }}>
                      <div onClick={() => onOpenAlbumMarker?.(m.id)} style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 4, cursor: "pointer" }} title="Открыть альбом">
                        {items.slice(0, 6).map((it) => {
                          const src = safeMediaUrl(base, it.thumbUrl || it.url, { token: getAuthToken() });
                          return src ? <img key={it.id} src={src} alt="" style={{ width: "100%", aspectRatio: "1", objectFit: "cover", borderRadius: 4, display: "block" }} /> : <div key={it.id} style={{ width: "100%", aspectRatio: "1", background: "#eee", borderRadius: 4 }} />;
                        })}
                      </div>
                      <div style={{ marginTop: 6, color: "#5b6a75" }}>Повторный клик — открыть альбом.</div>
                    </div>
                  ) : (
                    <div style={{ marginTop: 8, color: "#5b6a75" }}>Фото пока не добавлены.</div>
                  )}
                  <div style={{ marginTop: 8 }}>
                    <button type="button" onClick={() => onAddPhotoToMarker?.(m.id)} style={{ display: "inline-flex", alignItems: "center", gap: 6, padding: "8px 10px", borderRadius: 8, border: "1px solid #9bbad1", background: "#F7FBFF", color: "#1a2b3c", cursor: "pointer" }}>+ Добавить фото</button>
                  </div>
                </div>
              </Popup>
            </Marker>
          );
        }
        const isFocused = focusedToolMarkerId === m.id;
        const noteIcon = L.divIcon({
          className: "",
          html: `<div style="width:36px;height:36px;display:flex;align-items:center;justify-content:center;background:${isFocused ? 'rgba(183,215,239,0.85)' : 'rgba(255,255,255,0.35)'};border:2px solid ${isFocused ? '#1f4f7a' : 'rgba(26,43,60,0.45)'};border-radius:8px;backdrop-filter:blur(2px);box-shadow:${isFocused ? '0 0 0 4px rgba(31,79,122,0.18), 0 2px 8px rgba(0,0,0,0.25)' : '0 2px 6px rgba(0,0,0,0.2)'};color:#1a2b3c;transform:${isFocused ? 'scale(1.08)' : 'scale(1)'};">
            <svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="currentColor"><path d="M21 5c-1.11-.35-2.33-.5-3.5-.5-1.95 0-4.05.4-5.5 1.5-1.45-1.1-3.55-1.5-5.5-1.5S2.45 4.9 1 6v14.65c0 .25.25.5.5.5.1 0 .15-.05.25-.05C3.1 20.45 5.05 20 6.5 20c1.95 0 4.05.4 5.5 1.5 1.35-.85 3.8-1.5 5.5-1.5 1.65 0 3.35.3 4.75 1.05.1.05.15.05.25.05.25 0 .5-.25.5-.5V6c-.6-.45-1.25-.75-2-1zm0 13.5c-1.1-.35-2.3-.5-3.5-.5-1.7 0-4.15.65-5.5 1.5V8c1.35-.85 3.8-1.5 5.5-1.5 1.2 0 2.4.15 3.5.5v11.5z"/><path d="M17.5 10.5c.88 0 1.73.09 2.5.26V9.24c-.79-.15-1.64-.24-2.5-.24-1.7 0-3.24.29-4.5.83v1.66c1.13-.64 2.7-.99 4.5-.99zM13 12.49v1.66c1.13-.64 2.7-.99 4.5-.99.88 0 1.73.09 2.5.26V11.9c-.79-.15-1.64-.24-2.5-.24-1.7 0-3.24.3-4.5.83zm4.5 1.84c-1.7 0-3.24.29-4.5.83v1.66c1.13-.64 2.7-.99 4.5-.99.88 0 1.73.09 2.5.26v-1.52c-.79-.16-1.64-.24-2.5-.24z"/></svg>
          </div>`,
          iconSize: [36, 36],
          iconAnchor: [18, 18],
        });
        return (
          <Marker
            key={m.id}
            ref={(r: any) => { markerRefs.current[m.id] = r; }}
            position={[m.lat, m.lng]}
            icon={noteIcon}
            eventHandlers={{
              click: () => {
                if (selectedToolMarkerId === m.id) {
                  onToolMarkerClick?.({ id: m.id, kind: m.kind });
                } else {
                  setSelectedToolMarkerId(m.id);
                }
              },
            }}
          >
            <Popup closeButton={false} eventHandlers={{ remove: () => setSelectedToolMarkerId((cur) => (cur === m.id ? null : cur)) }}>
              <div style={{ fontSize: 12, minWidth: 180, maxWidth: 260 }}>
                <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 10 }}>
                  <b style={{ color: "#1a2b3c", lineHeight: 1.2 }}>Заметка</b>
                  <button
                    type="button"
                    title="Удалить заметку"
                    aria-label="Удалить заметку"
                    onClick={() => onDeleteToolMarker?.({ id: m.id, kind: m.kind })}
                    style={{ border: "none", background: "transparent", color: "#c62828", cursor: "pointer", fontSize: 18, lineHeight: 1, padding: 0, marginTop: -2 }}
                  >
                    ×
                  </button>
                </div>
                <div style={{ marginTop: 6, color: "#1a2b3c", whiteSpace: "pre-wrap" }}>
                  {m.text ? (m.text.length > 140 ? `${m.text.slice(0, 140)}…` : m.text) : <span style={{ color: "#5b6a75" }}>Пустая заметка</span>}
                </div>
                <div style={{ marginTop: 8, color: "#5b6a75" }}>Повторный клик по маркеру — открыть заметку.</div>
              </div>
            </Popup>
          </Marker>
        );
      })}
    </>
  );
}
