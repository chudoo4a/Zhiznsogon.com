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

export async function getLocationSettings(): Promise<LocationSettings> {
  const r = await apiRequest<{ settings: LocationSettings }>("/location/settings");
  return r.settings;
}

export async function getMyLatestLocation(): Promise<{ point: LocationPoint | null; sharing_enabled: boolean }> {
  return apiRequest<{ point: LocationPoint | null; sharing_enabled: boolean }>("/location/me/latest");
}
