import * as Location from "expo-location";
import type { LocationBatchPoint } from "../api/location";

function uuidLike() {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export async function ensureForegroundLocationPermission(): Promise<boolean> {
  const current = await Location.getForegroundPermissionsAsync();
  if (current.status === "granted") return true;
  const req = await Location.requestForegroundPermissionsAsync();
  return req.status === "granted";
}

export async function captureCurrentPoint(mode: "manual" | "periodic" = "manual"): Promise<LocationBatchPoint> {
  const ok = await ensureForegroundLocationPermission();
  if (!ok) throw new Error("Нет разрешения на геолокацию");

  const pos = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
  const nowMs = Date.now();
  const rawTs = typeof pos.timestamp === "number" ? pos.timestamp : nowMs;
  // Guard against badly skewed device clocks (server rejects far-future points).
  const safeTs = Math.abs(rawTs - nowMs) > 5 * 60 * 1000 ? nowMs : rawTs;
  return {
    client_point_id: uuidLike(),
    lat: pos.coords.latitude,
    lng: pos.coords.longitude,
    accuracy_m: pos.coords.accuracy ?? null,
    recorded_at: new Date(safeTs).toISOString(),
    source: "android",
    mode,
  };
}
