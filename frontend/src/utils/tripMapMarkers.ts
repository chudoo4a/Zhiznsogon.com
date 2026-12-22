export type MapMarkerItem = {
  id: string;
  lat: number;
  lng: number;
  text: string;
  created_at?: string;
  kind: "note" | "photo" | "album";
  mediaId?: string | null;
  mediaIds?: string[];
  mediaItems?: Array<{ id: string; file_name?: string | null; file_url?: string | null; thumb_url?: string | null; coordinate_lat?: number | null; coordinate_lng?: number | null }>;
  sort_order?: number;
};

export function normalizeServerMarker(m: any): MapMarkerItem {
  const kind = (m?.type || "note") as "note" | "photo" | "album";
  const mediaItems = Array.isArray(m?.media_items) ? m.media_items : [];
  const mediaIds = mediaItems.map((x: any) => String(x.id));
  return {
    id: String(m.id),
    lat: Number(m.lat),
    lng: Number(m.lng),
    text: m?.text || "",
    created_at: m?.created_at,
    kind,
    mediaId: mediaIds[0] || null,
    mediaIds,
    mediaItems,
    sort_order: typeof m?.sort_order === "number" ? m.sort_order : Number(m?.sort_order || 0),
  };
}

export type LocalNoteMigrationItem = {
  id?: string;
  kind?: string;
  lat: number;
  lng: number;
  text?: string;
  mediaId?: string | null;
  mediaIds?: string[];
};

export function buildMigrationPayload(n: LocalNoteMigrationItem) {
  const kind = (n?.kind === "photo" || n?.kind === "album") ? n.kind : "note";
  return {
    kind,
    payload: {
      type: kind,
      lat: Number(n.lat),
      lng: Number(n.lng),
      text: kind === "note" ? (n.text || "") : null,
    },
    mediaIds:
      kind === "photo" && n.mediaId
        ? [n.mediaId]
        : kind === "album" && Array.isArray(n.mediaIds)
          ? n.mediaIds.filter((x: any) => typeof x === "string")
          : [],
  } as const;
}

export function shouldSkipMigration(opts: { doneFlag: string | null; hasLocal: boolean }) {
  if (opts.doneFlag === "1") return true;
  if (!opts.hasLocal) return true;
  return false;
}
