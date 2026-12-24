import { apiRequest } from "./client";

export type LocationPoint = {
  lat: number;
  lng: number;
  accuracy_m?: number | null;
  recorded_at: string;
  received_at: string;
  age_seconds: number;
  is_stale: boolean;
  source?: string | null;
};

export type LocationSettings = {
  sharing_enabled: boolean;
  mode: "off" | "manual" | "periodic";
  interval_minutes?: number | null;
  visibility: "private" | "public";
};

export type LocationBatchPoint = {
  client_point_id: string;
  lat: number;
  lng: number;
  accuracy_m?: number | null;
  recorded_at: string;
  source?: string;
  mode?: "off" | "manual" | "periodic";
};

export type LocationBatchResult = {
  accepted: number;
  duplicates: number;
  rejected: number;
  rejected_ids?: string[];
  last_received_at?: string | null;
};

export async function getLocationSettings(): Promise<LocationSettings> {
  const r = await apiRequest<{ settings: LocationSettings }>("/location/settings");
  return r.settings;
}

export async function updateLocationSettings(payload: Partial<LocationSettings>): Promise<LocationSettings> {
  const r = await apiRequest<{ settings: LocationSettings }>("/location/settings", { method: "PATCH", body: payload });
  return r.settings;
}

export async function getMyLatestLocation(): Promise<{ point: LocationPoint | null; sharing_enabled: boolean }> {
  return apiRequest<{ point: LocationPoint | null; sharing_enabled: boolean }>("/location/me/latest");
}

export async function postLocationBatch(deviceId: string, points: LocationBatchPoint[]): Promise<LocationBatchResult> {
  return apiRequest<LocationBatchResult>("/location/batch", {
    method: "POST",
    body: { device_id: deviceId, points },
  });
}
