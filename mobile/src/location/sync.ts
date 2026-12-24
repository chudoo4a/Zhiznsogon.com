import AsyncStorage from "@react-native-async-storage/async-storage";
import { ApiError } from "../api/client";
import { getLocationSettings, postLocationBatch, type LocationBatchPoint } from "../api/location";
import { enqueuePoint, getPendingPoints, removePoints } from "./queue";
import { captureCurrentPoint } from "./gps";

const DEVICE_ID_KEY = "device_id_v1";
const BATCH_CHUNK_SIZE = 100;

export type SyncResult = {
  queued: number;
  accepted: number;
  duplicates: number;
  rejected: number;
};

let deviceIdPromise: Promise<string> | null = null;

export function getDeviceId(): Promise<string> {
  if (!deviceIdPromise) {
    deviceIdPromise = (async () => {
      let id = await AsyncStorage.getItem(DEVICE_ID_KEY);
      if (!id) {
        id = `android-${Math.random().toString(16).slice(2)}-${Date.now()}`;
        await AsyncStorage.setItem(DEVICE_ID_KEY, id);
      }
      return id;
    })().catch((e) => {
      deviceIdPromise = null;
      throw e;
    });
  }
  return deviceIdPromise;
}

async function sendChunk(userId: string, deviceId: string, chunk: LocationBatchPoint[]): Promise<Omit<SyncResult, "queued">> {
  try {
    const res = await postLocationBatch(deviceId, chunk);
    await removePoints(userId, chunk.map((p) => p.client_point_id));
    return {
      accepted: res.accepted || 0,
      duplicates: res.duplicates || 0,
      rejected: res.rejected || 0,
    };
  } catch (e) {
    if (e instanceof ApiError && e.status === 422) {
      // Poison-pill protection: isolate an invalid point instead of blocking the queue forever.
      if (chunk.length === 1) {
        await removePoints(userId, [chunk[0].client_point_id]);
        return { accepted: 0, duplicates: 0, rejected: 1 };
      }
      const mid = Math.ceil(chunk.length / 2);
      const left = await sendChunk(userId, deviceId, chunk.slice(0, mid));
      const right = await sendChunk(userId, deviceId, chunk.slice(mid));
      return {
        accepted: left.accepted + right.accepted,
        duplicates: left.duplicates + right.duplicates,
        rejected: left.rejected + right.rejected,
      };
    }
    throw e;
  }
}

export async function flushQueue(userId: string): Promise<SyncResult> {
  const pending = await getPendingPoints(userId);
  if (pending.length === 0) return { queued: 0, accepted: 0, duplicates: 0, rejected: 0 };

  const settings = await getLocationSettings();
  if (!settings.sharing_enabled) {
    throw new Error("Передача геопозиции выключена. Включите её в Профиле.");
  }

  const deviceId = await getDeviceId();
  let accepted = 0;
  let duplicates = 0;
  let rejected = 0;
  for (let i = 0; i < pending.length; i += BATCH_CHUNK_SIZE) {
    const chunk = pending.slice(i, i + BATCH_CHUNK_SIZE);
    const r = await sendChunk(userId, deviceId, chunk);
    accepted += r.accepted;
    duplicates += r.duplicates;
    rejected += r.rejected;
  }
  const remaining = await getPendingPoints(userId);
  return { queued: remaining.length, accepted, duplicates, rejected };
}

export async function markAndSyncNow(userId: string): Promise<SyncResult> {
  const settings = await getLocationSettings();
  if (!settings.sharing_enabled) {
    throw new Error("Передача геопозиции выключена. Включите её в Профиле.");
  }
  const point = await captureCurrentPoint(settings.mode === "periodic" ? "periodic" : "manual");
  await enqueuePoint(userId, point);
  return flushQueue(userId);
}
