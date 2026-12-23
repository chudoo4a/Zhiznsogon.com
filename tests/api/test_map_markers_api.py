import io

import pytest
from PIL import ExifTags, Image

from core.database import get_media_by_id


def _jpeg_with_exif():
    image = Image.new("RGB", (16, 16), (120, 130, 140))
    exif = Image.Exif()
    exif[ExifTags.IFD.GPSInfo] = {1: "N", 2: (55.0, 45.0, 30.0), 3: "E", 4: (37.0, 37.0, 0.0), 5: 0, 6: 10.0}
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    return buffer.getvalue()


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAVEL_UPLOAD_DIR", str(tmp_path))
    return tmp_path


def _create_trip(client, headers, name="Marker Trip"):
    resp = client.post("/trips", headers=headers, json={"name": name, "route_points": []})
    assert resp.status_code == 200, resp.text
    return resp.json()["trip"]["id"]


def _upload_media(client, headers, trip_id, name="photo.jpg"):
    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": (name, _jpeg_with_exif(), "image/jpeg")},
        data={"trip_id": trip_id},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["media"]["id"]


def test_map_markers_crud_and_reorder(client, register_user, upload_dir):
    user, headers = register_user()

    trip_id = _create_trip(client, headers)

    # create note
    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "note", "lat": 10.0, "lng": 20.0, "text": "hello"})
    assert r.status_code == 200, r.text
    note = r.json()["marker"]
    assert note["type"] == "note"
    assert note["text"] == "hello"
    assert note["lat"] == 10.0

    # update note
    r = client.patch(f"/trips/{trip_id}/map-markers/{note['id']}", headers=headers, json={"text": "updated", "lat": 11.0})
    assert r.status_code == 200, r.text
    assert r.json()["marker"]["text"] == "updated"
    assert r.json()["marker"]["lat"] == 11.0

    # create photo marker and album marker
    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "photo", "lat": 1.0, "lng": 2.0})
    assert r.status_code == 200, r.text
    photo_marker = r.json()["marker"]
    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "album", "lat": 3.0, "lng": 4.0})
    assert r.status_code == 200, r.text
    album_marker = r.json()["marker"]

    # reorder
    r = client.post(f"/trips/{trip_id}/map-markers/reorder", headers=headers, json={"ordered_ids": [album_marker["id"], note["id"], photo_marker["id"]]})
    assert r.status_code == 200, r.text
    ids = [m["id"] for m in r.json()["markers"]]
    assert ids[:3] == [album_marker["id"], note["id"], photo_marker["id"]]

    # list
    r = client.get(f"/trips/{trip_id}/map-markers", headers=headers)
    assert r.status_code == 200, r.text
    markers = r.json()["markers"]
    assert len(markers) == 3

    # delete note
    r = client.delete(f"/trips/{trip_id}/map-markers/{note['id']}", headers=headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/trips/{trip_id}/map-markers", headers=headers)
    assert len(r.json()["markers"]) == 2


def test_map_marker_media_attach_uniqueness_and_coords(client, register_user, upload_dir):
    _, headers = register_user()
    trip_id = _create_trip(client, headers)

    m1 = _upload_media(client, headers, trip_id, "a.jpg")
    m2 = _upload_media(client, headers, trip_id, "b.jpg")
    m3 = _upload_media(client, headers, trip_id, "c.jpg")

    # photo marker
    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "photo", "lat": 50.0, "lng": 60.0})
    assert r.status_code == 200, r.text
    photo_marker = r.json()["marker"]

    # attach one photo
    r = client.post(f"/trips/{trip_id}/map-markers/{photo_marker['id']}/media", headers=headers, json={"media_ids": [m1]})
    assert r.status_code == 200, r.text
    marker = r.json()["marker"]
    assert [x["id"] for x in marker["media_items"]] == [m1]

    # media coords updated
    dbm = get_media_by_id(m1)
    assert dbm is not None
    assert dbm.coordinate_lat == pytest.approx(50.0)
    assert dbm.coordinate_lng == pytest.approx(60.0)

    # photo marker cannot take 2 photos
    r = client.post(f"/trips/{trip_id}/map-markers/{photo_marker['id']}/media", headers=headers, json={"media_ids": [m1, m2]})
    assert r.status_code == 400

    # album marker
    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "album", "lat": 70.0, "lng": 80.0})
    assert r.status_code == 200, r.text
    album_marker = r.json()["marker"]

    # attach m1+m2 to album => m1 must move from photo marker (uniqueness)
    r = client.post(f"/trips/{trip_id}/map-markers/{album_marker['id']}/media", headers=headers, json={"media_ids": [m1, m2]})
    assert r.status_code == 200, r.text
    album = r.json()["marker"]
    assert sorted([x["id"] for x in album["media_items"]]) == sorted([m1, m2])

    # photo marker became empty after move and is auto-removed (policy A)
    r = client.get(f"/trips/{trip_id}/map-markers", headers=headers)
    markers = {m["id"]: m for m in r.json()["markers"]}
    assert photo_marker["id"] not in markers
    assert sorted([x["id"] for x in markers[album_marker["id"]]["media_items"]]) == sorted([m1, m2])

    # m1 coords updated to album marker coords
    dbm1 = get_media_by_id(m1)
    assert dbm1.coordinate_lat == pytest.approx(70.0)
    assert dbm1.coordinate_lng == pytest.approx(80.0)

    # moving marker updates attached media coords
    r = client.patch(f"/trips/{trip_id}/map-markers/{album_marker['id']}", headers=headers, json={"lat": 71.0, "lng": 81.0})
    assert r.status_code == 200, r.text
    dbm2 = get_media_by_id(m2)
    assert dbm2.coordinate_lat == pytest.approx(71.0)
    assert dbm2.coordinate_lng == pytest.approx(81.0)

    # detach one media
    r = client.delete(f"/trips/{trip_id}/map-markers/{album_marker['id']}/media/{m2}", headers=headers)
    assert r.status_code == 200, r.text
    assert [x["id"] for x in r.json()["marker"]["media_items"]] == [m1]


def test_map_markers_permissions(client, register_user, upload_dir):
    _, h1 = register_user()
    _, h2 = register_user()
    trip_id = _create_trip(client, h1, name="Private")

    r = client.post(f"/trips/{trip_id}/map-markers", headers=h1, json={"type": "note", "lat": 1, "lng": 2, "text": "x"})
    assert r.status_code == 200
    marker_id = r.json()["marker"]["id"]

    # other user cannot read private
    r = client.get(f"/trips/{trip_id}/map-markers", headers=h2)
    assert r.status_code == 403
    # cannot mutate
    r = client.patch(f"/trips/{trip_id}/map-markers/{marker_id}", headers=h2, json={"text": "hack"})
    assert r.status_code == 403
    r = client.delete(f"/trips/{trip_id}/map-markers/{marker_id}", headers=h2)
    assert r.status_code == 403

    # public readable
    r = client.put(f"/trips/{trip_id}", headers=h1, json={"visibility": "public"})
    assert r.status_code == 200
    r = client.get(f"/trips/{trip_id}/map-markers", headers=h2)
    assert r.status_code == 200


def test_map_markers_negative_cases(client, register_user, upload_dir):
    _, h1 = register_user()
    _, h2 = register_user()
    trip_id = _create_trip(client, h1, name="Neg")
    other_trip = _create_trip(client, h2, name="Other")

    # invalid type
    r = client.post(f"/trips/{trip_id}/map-markers", headers=h1, json={"type": "bad", "lat": 1, "lng": 2})
    assert r.status_code == 422

    # create note
    r = client.post(f"/trips/{trip_id}/map-markers", headers=h1, json={"type": "note", "lat": 1, "lng": 2, "text": "ok"})
    assert r.status_code == 200
    note_id = r.json()["marker"]["id"]

    # cannot update text on non-note marker
    r = client.post(f"/trips/{trip_id}/map-markers", headers=h1, json={"type": "photo", "lat": 1, "lng": 2})
    photo_id = r.json()["marker"]["id"]
    r = client.patch(f"/trips/{trip_id}/map-markers/{photo_id}", headers=h1, json={"text": "nope"})
    assert r.status_code == 400

    # attach to note marker forbidden
    m1 = _upload_media(client, h1, trip_id, "n1.jpg")
    r = client.post(f"/trips/{trip_id}/map-markers/{note_id}/media", headers=h1, json={"media_ids": [m1]})
    assert r.status_code == 400

    # media from another trip cannot be attached
    foreign_media = _upload_media(client, h2, other_trip, "foreign.jpg")
    r = client.post(f"/trips/{trip_id}/map-markers/{photo_id}/media", headers=h1, json={"media_ids": [foreign_media]})
    assert r.status_code == 400

    # non-existent marker
    r = client.patch(f"/trips/{trip_id}/map-markers/missing", headers=h1, json={"lat": 2})
    assert r.status_code == 404
    r = client.delete(f"/trips/{trip_id}/map-markers/missing", headers=h1)
    assert r.status_code == 404

    # detach missing link
    r = client.delete(f"/trips/{trip_id}/map-markers/{photo_id}/media/{m1}", headers=h1)
    assert r.status_code == 404

    # reorder unknown id
    r = client.post(f"/trips/{trip_id}/map-markers/reorder", headers=h1, json={"ordered_ids": [note_id, "missing"]})
    assert r.status_code == 400

    # non-owner cannot mutate
    r = client.post(f"/trips/{trip_id}/map-markers/reorder", headers=h2, json={"ordered_ids": [note_id]})
    assert r.status_code == 403
    r = client.post(f"/trips/{trip_id}/map-markers/{photo_id}/media", headers=h2, json={"media_ids": [m1]})
    assert r.status_code == 403
    r = client.delete(f"/trips/{trip_id}/map-markers/{note_id}", headers=h2)
    assert r.status_code == 403



def test_map_marker_attach_idempotent_and_detach_cleanup(client, register_user, upload_dir):
    _, headers = register_user()
    trip_id = _create_trip(client, headers)
    m1 = _upload_media(client, headers, trip_id, "a.jpg")
    m2 = _upload_media(client, headers, trip_id, "b.jpg")

    # album: attaching same media twice is idempotent
    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "album", "lat": 1, "lng": 2})
    assert r.status_code == 200
    album_id = r.json()["marker"]["id"]
    r = client.post(f"/trips/{trip_id}/map-markers/{album_id}/media", headers=headers, json={"media_ids": [m1, m1, m2]})
    assert r.status_code == 200
    ids = [x["id"] for x in r.json()["marker"]["media_items"]]
    assert ids.count(m1) == 1 and ids.count(m2) == 1

    # photo marker detach removes empty photo marker (policy A)
    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "photo", "lat": 3, "lng": 4})
    photo_id = r.json()["marker"]["id"]
    r = client.post(f"/trips/{trip_id}/map-markers/{photo_id}/media", headers=headers, json={"media_ids": [m2]})
    assert r.status_code == 200
    # m2 moved from album to photo marker
    r = client.get(f"/trips/{trip_id}/map-markers", headers=headers)
    markers = {m["id"]: m for m in r.json()["markers"]}
    assert [x["id"] for x in markers[album_id]["media_items"]] == [m1]
    assert [x["id"] for x in markers[photo_id]["media_items"]] == [m2]

    r = client.delete(f"/trips/{trip_id}/map-markers/{photo_id}/media/{m2}", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["marker"]["deleted"] is True

    r = client.get(f"/trips/{trip_id}/map-markers", headers=headers)
    markers = {m["id"]: m for m in r.json()["markers"]}
    assert photo_id not in markers
    assert album_id in markers


def test_map_marker_reorder_partial_and_duplicates(client, register_user, upload_dir):
    _, headers = register_user()
    trip_id = _create_trip(client, headers)
    ids = []
    for i in range(3):
        r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "note", "lat": i, "lng": i, "text": str(i)})
        assert r.status_code == 200
        ids.append(r.json()["marker"]["id"])

    # duplicates ignored, missing appended at end
    r = client.post(f"/trips/{trip_id}/map-markers/reorder", headers=headers, json={"ordered_ids": [ids[2], ids[2], ids[0]]})
    assert r.status_code == 200
    got = [m["id"] for m in r.json()["markers"]]
    assert got == [ids[2], ids[0], ids[1]]


def test_map_marker_trip_delete_cascade(client, register_user, upload_dir, db_session):
    from core.db.models import TripMapMarkerMediaModel, TripMapMarkerModel

    _, headers = register_user()
    trip_id = _create_trip(client, headers)
    m1 = _upload_media(client, headers, trip_id, "a.jpg")
    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "album", "lat": 1, "lng": 2})
    marker_id = r.json()["marker"]["id"]
    r = client.post(f"/trips/{trip_id}/map-markers/{marker_id}/media", headers=headers, json={"media_ids": [m1]})
    assert r.status_code == 200

    r = client.delete(f"/trips/{trip_id}", headers=headers)
    assert r.status_code == 200

    db_session.expire_all()
    assert db_session.query(TripMapMarkerModel).filter_by(trip_id=trip_id).count() == 0
    assert db_session.query(TripMapMarkerMediaModel).filter_by(marker_id=marker_id).count() == 0


def test_media_delete_cleans_empty_photo_marker(client, register_user, upload_dir):
    _, headers = register_user()
    trip_id = _create_trip(client, headers)
    media_id = _upload_media(client, headers, trip_id, "a.jpg")

    r = client.post(f"/trips/{trip_id}/map-markers", headers=headers, json={"type": "photo", "lat": 1, "lng": 2})
    assert r.status_code == 200
    marker_id = r.json()["marker"]["id"]
    r = client.post(f"/trips/{trip_id}/map-markers/{marker_id}/media", headers=headers, json={"media_ids": [media_id]})
    assert r.status_code == 200

    # delete media -> photo marker should be auto-removed
    r = client.delete(f"/media/{media_id}", headers=headers)
    assert r.status_code == 200

    r = client.get(f"/trips/{trip_id}/map-markers", headers=headers)
    assert r.status_code == 200
    ids = [m["id"] for m in r.json()["markers"]]
    assert marker_id not in ids
