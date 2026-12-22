import { describe, expect, it } from "vitest";
import { buildMigrationPayload, normalizeServerMarker, shouldSkipMigration } from "./tripMapMarkers";

describe("tripMapMarkers utils", () => {
  it("normalizes server marker with media items", () => {
    const m = normalizeServerMarker({
      id: "m1",
      type: "album",
      lat: 10,
      lng: 20,
      text: null,
      sort_order: 2,
      media_items: [
        { id: "p1", file_url: "/media/p1/file", thumb_url: "/media/p1/thumb", file_name: "a.jpg" },
      ],
    });
    expect(m.kind).toBe("album");
    expect(m.mediaId).toBe("p1");
    expect(m.mediaIds).toEqual(["p1"]);
    expect(m.mediaItems?.[0].file_url).toBe("/media/p1/file");
  });

  it("builds note migration payload", () => {
    const r = buildMigrationPayload({ id: "n1", kind: "note", lat: 1, lng: 2, text: "hi" });
    expect(r.kind).toBe("note");
    expect(r.payload).toEqual({ type: "note", lat: 1, lng: 2, text: "hi" });
    expect(r.mediaIds).toEqual([]);
  });

  it("builds photo/album migration payloads with media ids", () => {
    const photo = buildMigrationPayload({ kind: "photo", lat: 1, lng: 2, mediaId: "m1" });
    expect(photo.mediaIds).toEqual(["m1"]);
    const album = buildMigrationPayload({ kind: "album", lat: 1, lng: 2, mediaIds: ["m1", "m2"] });
    expect(album.payload.type).toBe("album");
    expect(album.mediaIds).toEqual(["m1", "m2"]);
  });

  it("skip migration only when done or no local data", () => {
    expect(shouldSkipMigration({ doneFlag: "1", hasLocal: true })).toBe(true);
    expect(shouldSkipMigration({ doneFlag: null, hasLocal: false })).toBe(true);
    expect(shouldSkipMigration({ doneFlag: null, hasLocal: true })).toBe(false);
  });
});
