import AsyncStorage from "@react-native-async-storage/async-storage";
import type { LocationBatchPoint } from "../api/location";

const KEY = "pending_location_points_v1";

export async function getPendingPoints(): Promise<LocationBatchPoint[]> {
  const raw = await AsyncStorage.getItem(KEY);
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export async function enqueuePoint(point: LocationBatchPoint): Promise<number> {
  const items = await getPendingPoints();
  if (!items.some((p) => p.client_point_id === point.client_point_id)) {
    items.push(point);
    await AsyncStorage.setItem(KEY, JSON.stringify(items));
  }
  return items.length;
}

export async function removePoints(ids: string[]): Promise<number> {
  const set = new Set(ids);
  const items = (await getPendingPoints()).filter((p) => !set.has(p.client_point_id));
  await AsyncStorage.setItem(KEY, JSON.stringify(items));
  return items.length;
}

export async function clearQueue(): Promise<void> {
  await AsyncStorage.removeItem(KEY);
}
