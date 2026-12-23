import { apiRequest } from "./client";

export type Trip = {
  id: string;
  user_id?: string;
  name: string;
  description?: string | null;
  visibility?: string;
  route_distance_km?: number | null;
  created_at?: string;
  updated_at?: string;
  route_json?: string | null;
};

export async function listTrips(): Promise<Trip[]> {
  const r = await apiRequest<{ trips: Trip[] }>("/trips");
  return r.trips || [];
}

export async function getTrip(tripId: string): Promise<Trip> {
  const r = await apiRequest<{ trip: Trip }>(`/trips/${tripId}`);
  return r.trip;
}
