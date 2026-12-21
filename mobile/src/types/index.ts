export type User = {
  id: string;
  email: string;
  username: string;
  display_name: string;
  avatar_url?: string | null;
};

export type TripSummary = {
  id: string;
  name: string;
  description?: string | null;
  route_format?: string | null;
  visibility?: "private" | "public";
  route_distance_km?: number | null;
  created_at?: string;
};

export type TripDetail = TripSummary & {
  route_json?: string | null;
  original_route_json?: string | null;
  is_owner?: boolean;
  owner_name?: string | null;
  updated_at?: string;
};

export type MediaItem = {
  id: string;
  file_name: string;
  media_type: string;
  thumb_url?: string | null;
  file_url?: string | null;
  coordinate_lat?: number | null;
  coordinate_lng?: number | null;
};

export type RoutePoint = { lat: number; lng: number };
