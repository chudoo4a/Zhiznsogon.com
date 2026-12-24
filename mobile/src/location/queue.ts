import AsyncStorage from "@react-native-async-storage/async-storage";
import type { LocationBatchPoint } from "../api/location";

const KEY_PREFIX = "pending_location_points_v1";
export const MAX_QUEUE_SIZE = 500;

function queueKey(userId: string) {
  return `${KEY_PREFIX}:${userId}`;
}

// Serialize all queue mutations to avoid lost updates (read-modify-write races).
let lock: Promise<unknown> = Promise.resolve();

function withLock<T>(fn: () => Promise<T>): Promise<T> {
  const run = lock.then(fn, fn);
  lock = run.then(
    () => undefined,
    () => undefined,
  );
  return run;
}

async function readQueue(userId: string): Promise<LocationBatchPoint[]> {
  const raw = await AsyncStorage.getItem(queueKey(userId));
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

async function writeQueue(userId: string, items: LocationBatchPoint[]): Promise<void> {
  if (items.length === 0) {
    await AsyncStorage.removeItem(queueKey(userId));
  } else {
    await AsyncStorage.setItem(queueKey(userId), JSON.stringify(items));
  }
}

export function getPendingPoints(userId: string): Promise<LocationBatchPoint[]> {
  return withLock(() => readQueue(userId));
}

export function enqueuePoint(userId: string, point: LocationBatchPoint): Promise<number> {
  return withLock(async () => {
    const items = await readQueue(userId);
    if (!items.some((p) => p.client_point_id === point.client_point_id)) {
      items.push(point);
      if (items.length > MAX_QUEUE_SIZE) {
        items.splice(0, items.length - MAX_QUEUE_SIZE);
      }
      await writeQueue(userId, items);
    }
    return items.length;
  });
}

export function removePoints(userId: string, ids: string[]): Promise<number> {
  return withLock(async () => {
    const set = new Set(ids);
    const items = (await readQueue(userId)).filter((p) => !set.has(p.client_point_id));
    await writeQueue(userId, items);
    return items.length;
  });
}

export function clearQueue(userId: string): Promise<void> {
  return withLock(async () => {
    await AsyncStorage.removeItem(queueKey(userId));
  });
}

// Drop the legacy owner-less queue left by older builds.
export function clearLegacyQueue(): Promise<void> {
  return withLock(async () => {
    await AsyncStorage.removeItem(KEY_PREFIX);
  });
}
