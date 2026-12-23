import AsyncStorage from "@react-native-async-storage/async-storage";
import { postLocationBatch } from "../api/location";
import { enqueuePoint, getPendingPoints, removePoints } from "./queue";
import { captureCurrentPoint } from "./gps";

const DEVICE_ID_KEY = "device_id_v1";

export async function getDeviceId(): Promise<string> {
  let id = await AsyncStorage.getItem(DEVICE_ID_KEY);
  if (!id) {
    id = `android-${Math.random().toString(16).slice(2)}-${Date.now()}`;
    await AsyncStorage.setItem(DEVICE_ID_KEY, id);
  }
  return id;
}

export async function markAndSyncNow(): Promise<{ queued: number; accepted: number; duplicates: number }> {
  const point = await captureCurrentPoint("manual");
  await enqueuePoint(point);
  return flushQueue();
}

export async function flushQueue(): Promise<{ queued: number; accepted: number; duplicates: number }> {
  const pending = await getPendingPoints();
  if (pending.length === 0) return { queued: 0, accepted: 0, duplicates: 0 };
  const deviceId = await getDeviceId();
  const res = await postLocationBatch(deviceId, pending);
  // Idempotent on server; safe to remove sent points.
  await removePoints(pending.map((p) => p.client_point_id));
  const remaining = await getPendingPoints();
  return { queued: remaining.length, accepted: res.accepted || 0, duplicates: res.duplicates || 0 };
}
