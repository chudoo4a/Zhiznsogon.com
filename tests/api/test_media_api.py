"""API-тесты загрузки медиа и метаданных медиа."""

import io

import pytest
from PIL import ExifTags, Image

from core.database import get_media_by_id, get_media_by_trip
from media.storage import resolve_stored_path


def _jpeg_with_exif(lat=(55.0, 45.0, 30.0), lng=(37.0, 37.0, 0.0), altitude=150.5):
    image = Image.new("RGB", (16, 16), (120, 130, 140))
    exif = Image.Exif()
    exif[ExifTags.IFD.GPSInfo] = {
        1: "N",
        2: lat,
        3: "E",
        4: lng,
        5: 0,
        6: altitude,
    }
    exif[ExifTags.IFD.Exif] = {36867: "2026:12:12 09:00:00"}
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    return buffer.getvalue()


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAVEL_UPLOAD_DIR", str(tmp_path))
    return tmp_path


def _create_trip(client, headers, name="Media Trip"):
    resp = client.post(
        "/trips",
        headers=headers,
        json={"name": name, "route_points": []},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["trip"]["id"]


def test_upload_media_file_with_trip_and_coordinates(client, register_user, upload_dir, db_session):
    user, headers = register_user()
    trip_id = _create_trip(client, headers)

    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("../../my photo.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 20, "image/jpeg")},
        data={
            "trip_id": trip_id,
            "lat": "55.7558",
            "lng": "37.6173",
            "altitude": "150.5",
        },
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["success"] is True
    media = data["media"]
    assert media["user_id"] == user["id"]
    assert media["trip_id"] == trip_id
    assert media["file_name"] == "my photo.jpg"
    assert media["media_type"] == "photo"
    assert media["coordinate_lat"] == pytest.approx(55.7558)
    assert media["coordinate_lng"] == pytest.approx(37.6173)
    assert media["altitude"] == pytest.approx(150.5)
    assert "file_path" not in media

    db_media = get_media_by_id(media["id"])
    assert db_media is not None
    assert db_media.file_path.startswith("uploads/")
    assert ".." not in db_media.file_path

    stored = resolve_stored_path(db_media.file_path)
    assert stored is not None and stored.is_file()
    assert stored.parent == upload_dir.resolve()
    assert stored.read_bytes() == b"\xff\xd8\xff\xe0" + b"\x00" * 20
    assert stored.name.endswith("_my photo.jpg")

    records = get_media_by_trip(trip_id)
    assert len(records) == 1
    assert records[0].id == media["id"]


def test_upload_media_infers_video_type(client, register_user, upload_dir):
    _, headers = register_user()

    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("clip.mp4", b"fake-mp4", "video/mp4")},
    )

    assert resp.status_code == 200, resp.text
    media = resp.json()["media"]
    assert media["media_type"] == "video"
    assert media["trip_id"] is None
    assert "file_path" not in media


def test_upload_media_rejects_unknown_type(client, register_user, upload_dir):
    _, headers = register_user()

    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )

    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "ERR_MEDIA_INVALID_FORMAT"


def test_upload_media_rejects_empty_file(client, register_user, upload_dir):
    _, headers = register_user()

    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("empty.jpg", b"", "image/jpeg")},
    )

    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "ERR_MEDIA_UPLOAD"


def test_upload_media_rejects_too_large_file(client, register_user, upload_dir, monkeypatch):
    monkeypatch.setenv("TRAVEL_MAX_UPLOAD_BYTES", "4")
    _, headers = register_user()

    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("photo.jpg", b"123456789", "image/jpeg")},
    )

    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "ERR_MEDIA_UPLOAD"
    assert list(upload_dir.iterdir()) == []


def test_upload_media_to_foreign_trip_returns_403(client, register_user, upload_dir):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    trip_id = _create_trip(client, owner_headers)

    resp = client.post(
        "/media/upload",
        headers=other_headers,
        files={"file": ("photo.jpg", b"fake", "image/jpeg")},
        data={"trip_id": trip_id},
    )

    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "ERR_FORBIDDEN"
    # Файл не должен сохраняться при отказе в доступе.
    assert not upload_dir.exists() or list(upload_dir.iterdir()) == []


def test_upload_media_requires_auth(client, upload_dir):
    resp = client.post(
        "/media/upload",
        files={"file": ("photo.jpg", b"fake", "image/jpeg")},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "ERR_UNAUTHORIZED"


def test_create_media_metadata_entry_uses_token_user(client, register_user):
    user, headers = register_user()
    trip_id = _create_trip(client, headers)

    resp = client.post(
        "/media",
        headers=headers,
        json={
            "file_name": "photo_001.jpg",
            "media_type": "photo",
            "trip_id": trip_id,
            "lat": 55.7558,
            "lng": 37.6173,
        },
    )

    assert resp.status_code == 200, resp.text
    media = resp.json()["media"]
    assert media["user_id"] == user["id"]
    assert media["trip_id"] == trip_id
    assert media["file_name"] == "photo_001.jpg"
    assert "file_path" not in media


def test_create_media_rejects_user_id_field(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/media",
        headers=headers,
        json={"file_name": "x.jpg", "user_id": "someone"},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ERR_VALIDATION"


def test_create_media_foreign_trip_returns_403(client, register_user):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    trip_id = _create_trip(client, owner_headers)

    resp = client.post(
        "/media",
        headers=other_headers,
        json={"file_name": "x.jpg", "trip_id": trip_id},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "ERR_FORBIDDEN"


def test_create_media_unknown_trip_returns_404(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/media",
        headers=headers,
        json={"file_name": "x.jpg", "trip_id": "missing-trip"},
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "ERR_NOT_FOUND"


def test_create_media_validation_errors(client, register_user):
    _, headers = register_user()
    for payload in (
        {"file_name": ""},
        {"file_name": "x.jpg", "media_type": "exe"},
        {"file_name": "x.jpg", "lat": 91},
        {"file_name": "x.jpg", "lng": -181},
    ):
        resp = client.post("/media", headers=headers, json=payload)
        assert resp.status_code == 422, payload
        assert resp.json()["error"]["code"] == "ERR_VALIDATION"


# ============ EXIF-геометки и фотогалерея ============

def test_upload_media_extracts_exif_geotags(client, register_user, upload_dir):
    _, headers = register_user()
    jpeg = _jpeg_with_exif()

    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("geotagged.jpg", jpeg, "image/jpeg")},
    )

    assert resp.status_code == 200, resp.text
    media = resp.json()["media"]
    assert media["coordinate_lat"] == pytest.approx(55.758333333, abs=1e-6)
    assert media["coordinate_lng"] == pytest.approx(37.616666667, abs=1e-6)
    assert media["altitude"] == pytest.approx(150.5)
    assert media["taken_at"].startswith("2026-12-12T09:00:00")


def test_upload_media_without_exif_has_no_geotags(client, register_user, upload_dir):
    _, headers = register_user()
    image = Image.new("RGB", (8, 8), (1, 2, 3))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG")

    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("plain.jpg", buffer.getvalue(), "image/jpeg")},
    )

    assert resp.status_code == 200, resp.text
    media = resp.json()["media"]
    assert media["coordinate_lat"] is None
    assert media["coordinate_lng"] is None


def test_list_trip_media_and_ownership(client, register_user, upload_dir):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    trip_id = _create_trip(client, owner_headers)
    other_trip_id = _create_trip(client, other_headers)

    # Два фото в поездку владельца, одно — в чужую поездку
    for name in ("first.jpg", "second.jpg"):
        resp = client.post(
            "/media/upload",
            headers=owner_headers,
            files={"file": (name, _jpeg_with_exif(), "image/jpeg")},
            data={"trip_id": trip_id},
        )
        assert resp.status_code == 200, resp.text
    resp = client.post(
        "/media/upload",
        headers=other_headers,
        files={"file": ("other.jpg", _jpeg_with_exif(), "image/jpeg")},
        data={"trip_id": other_trip_id},
    )
    assert resp.status_code == 200

    resp = client.get(f"/trips/{trip_id}/media", headers=owner_headers)
    assert resp.status_code == 200
    media = resp.json()["media"]
    assert len(media) == 2
    assert {m["file_name"] for m in media} == {"first.jpg", "second.jpg"}
    assert all(m["coordinate_lat"] is not None for m in media)

    # Приватная поездка: чужой пользователь не может читать медиа
    resp_other = client.get(f"/trips/{trip_id}/media", headers=other_headers)
    assert resp_other.status_code == 403
    # После публикации поездки — может читать
    pub = client.put(f"/trips/{trip_id}", headers=owner_headers, json={"visibility": "public"})
    assert pub.status_code == 200
    resp_other2 = client.get(f"/trips/{trip_id}/media", headers=other_headers)
    assert resp_other2.status_code == 200
    assert resp_other2.json()["success"] is True
    # Без токена — 401
    client.cookies.clear()
    assert client.get(f"/trips/{trip_id}/media").status_code == 401
    # Несуществующая поездка — 404
    assert client.get("/trips/missing-trip/media", headers=owner_headers).status_code == 404


def test_download_media_file_and_ownership(client, register_user, upload_dir):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    jpeg = _jpeg_with_exif()
    upload = client.post(
        "/media/upload",
        headers=owner_headers,
        files={"file": ("photo.jpg", jpeg, "image/jpeg")},
    )
    media_id = upload.json()["media"]["id"]

    resp = client.get(f"/media/{media_id}/file", headers=owner_headers)
    assert resp.status_code == 200
    assert resp.content == jpeg
    assert resp.headers["content-type"].startswith("image/jpeg")

    client.cookies.clear()
    assert client.get(f"/media/{media_id}/file").status_code == 401
    assert client.get(f"/media/{media_id}/file", headers=other_headers).status_code == 403
    assert client.get("/media/missing-id/file", headers=owner_headers).status_code == 404


# ============ Обновление координат медиа (привязка к карте) ============

def test_patch_media_sets_coordinates(client, register_user, upload_dir):
    _, headers = register_user()
    created = client.post(
        "/media",
        headers=headers,
        json={"file_name": "a.jpg", "media_type": "photo"},
    )
    assert created.status_code == 200
    media_id = created.json()["media"]["id"]

    resp = client.patch(
        f"/media/{media_id}",
        headers=headers,
        json={"lat": 54.1720, "lng": 45.1908, "altitude": 100.5},
    )
    assert resp.status_code == 200, resp.text
    media = resp.json()["media"]
    assert media["coordinate_lat"] == pytest.approx(54.1720)
    assert media["coordinate_lng"] == pytest.approx(45.1908)
    assert media["altitude"] == pytest.approx(100.5)


def test_patch_media_clear_coordinates(client, register_user, upload_dir):
    _, headers = register_user()
    created = client.post(
        "/media",
        headers=headers,
        json={"file_name": "b.jpg", "media_type": "photo", "lat": 1.0, "lng": 2.0},
    )
    media_id = created.json()["media"]["id"]

    resp = client.patch(
        f"/media/{media_id}",
        headers=headers,
        json={"clear_coordinates": True},
    )
    assert resp.status_code == 200, resp.text
    media = resp.json()["media"]
    assert media["coordinate_lat"] is None
    assert media["coordinate_lng"] is None


def test_patch_media_forbidden_for_other_user(client, register_user, upload_dir):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    created = client.post("/media", headers=owner_headers, json={"file_name": "c.jpg"})
    media_id = created.json()["media"]["id"]

    resp = client.patch(
        f"/media/{media_id}",
        headers=other_headers,
        json={"lat": 1.0, "lng": 2.0},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "ERR_FORBIDDEN"


def test_patch_media_requires_auth(client, register_user):
    _, headers = register_user()
    created = client.post("/media", headers=headers, json={"file_name": "d.jpg"})
    media_id = created.json()["media"]["id"]
    client.cookies.clear()
    resp = client.patch(f"/media/{media_id}", json={"lat": 1.0, "lng": 2.0})
    assert resp.status_code == 401


def test_patch_media_validation(client, register_user):
    _, headers = register_user()
    created = client.post("/media", headers=headers, json={"file_name": "e.jpg"})
    media_id = created.json()["media"]["id"]

    resp = client.patch(f"/media/{media_id}", headers=headers, json={"lat": 1.0})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ERR_VALIDATION"

    resp2 = client.patch(f"/media/{media_id}", headers=headers, json={"lat": 1.0, "lng": 2.0, "clear_coordinates": False})
    assert resp2.status_code == 200

def test_download_metadata_only_media_file_returns_404(client, register_user, upload_dir):
    _, headers = register_user()
    created = client.post(
        "/media",
        headers=headers,
        json={"file_name": "virtual.jpg", "media_type": "photo"},
    )
    media_id = created.json()["media"]["id"]

    resp = client.get(f"/media/{media_id}/file", headers=headers)
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "ERR_NOT_FOUND"


def test_download_file_has_security_headers(client, register_user, upload_dir):
    _, headers = register_user()
    # JPEG magic bytes
    jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 10
    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("test.jpg", jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200, resp.text
    media_id = resp.json()["media"]["id"]
    r2 = client.get(f"/media/{media_id}/file", headers=headers)
    assert r2.status_code == 200
    assert r2.headers.get("X-Content-Type-Options") == "nosniff"
    assert "Content-Disposition" in r2.headers


def test_get_media_thumb_success(client, register_user):
    _, headers = register_user()
    jpeg = _jpeg_with_exif()
    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("photo.jpg", jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200, resp.text
    media_id = resp.json()["media"]["id"]
    r2 = client.get(f"/media/{media_id}/thumb", headers=headers)
    assert r2.status_code == 200
    assert r2.headers.get("content-type", "").startswith("image/jpeg")
    assert r2.headers.get("X-Content-Type-Options") == "nosniff"


def test_get_media_file_accepts_token_query(client, register_user):
    """<img>/direct requests cannot send headers; JWT via ?token= is allowed (policy decided by owner)."""
    _, headers = register_user()
    jpeg = _jpeg_with_exif()
    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("photo.jpg", jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200, resp.text
    media_id = resp.json()["media"]["id"]
    token = headers.get("Authorization", "").replace("Bearer ", "")
    client.cookies.clear()
    r2 = client.get(f"/media/{media_id}/file?token={token}")
    assert r2.status_code == 200

    # Garbage/expired token in query is still rejected.
    r3 = client.get(f"/media/{media_id}/file?token=not-a-jwt")
    assert r3.status_code == 401


def test_get_media_thumb_accepts_token_query(client, register_user):
    _, headers = register_user()
    jpeg = _jpeg_with_exif()
    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("photo.jpg", jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200, resp.text
    media_id = resp.json()["media"]["id"]
    token = headers.get("Authorization", "").replace("Bearer ", "")
    client.cookies.clear()
    r2 = client.get(f"/media/{media_id}/thumb?token={token}")
    assert r2.status_code == 200
    assert r2.headers.get("content-type", "").startswith("image/jpeg")


def test_get_media_thumb_requires_auth(client, register_user):
    _, headers = register_user()
    jpeg = _jpeg_with_exif()
    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("photo.jpg", jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200
    media_id = resp.json()["media"]["id"]
    client.cookies.clear()
    r2 = client.get(f"/media/{media_id}/thumb")
    assert r2.status_code == 401


def test_delete_media_success(client, register_user):
    _, headers = register_user()
    jpeg = _jpeg_with_exif()
    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("photo.jpg", jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200, resp.text
    media_id = resp.json()["media"]["id"]
    r2 = client.delete(f"/media/{media_id}", headers=headers)
    assert r2.status_code == 200
    assert r2.json().get("success") is True
    # file gone / record gone
    r3 = client.get(f"/media/{media_id}/file", headers=headers)
    assert r3.status_code == 404


def test_delete_media_requires_auth(client, register_user):
    _, headers = register_user()
    jpeg = _jpeg_with_exif()
    resp = client.post(
        "/media/upload",
        headers=headers,
        files={"file": ("photo.jpg", jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200
    media_id = resp.json()["media"]["id"]
    client.cookies.clear()
    r2 = client.delete(f"/media/{media_id}")
    assert r2.status_code == 401


def test_delete_media_forbidden_other_user(client, register_user):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    jpeg = _jpeg_with_exif()
    resp = client.post(
        "/media/upload",
        headers=owner_headers,
        files={"file": ("photo.jpg", jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200
    media_id = resp.json()["media"]["id"]
    r2 = client.delete(f"/media/{media_id}", headers=other_headers)
    assert r2.status_code == 403


def test_delete_media_not_found(client, register_user):
    _, headers = register_user()
    r2 = client.delete("/media/missing-id", headers=headers)
    assert r2.status_code == 404


def test_list_trip_media_pagination(client, register_user):
    _, headers = register_user()
    trip_id = _create_trip(client, headers)
    for i in range(3):
        r = client.post(
            "/media",
            headers=headers,
            json={"file_name": f"f{i}.jpg", "media_type": "photo", "trip_id": trip_id},
        )
        assert r.status_code == 200
    r1 = client.get(f"/trips/{trip_id}/media?limit=2&offset=0", headers=headers)
    assert r1.status_code == 200
    assert len(r1.json()["media"]) == 2
    r2 = client.get(f"/trips/{trip_id}/media?limit=2&offset=2", headers=headers)
    assert r2.status_code == 200
    assert len(r2.json()["media"]) >= 1


def test_delete_media_clears_cover_reference(client, register_user, upload_dir):
    _, headers = register_user()
    # create trip
    trip = client.post("/trips", headers=headers, json={"name": "T", "route_points": []}).json()["trip"]
    trip_id = trip["id"]
    # upload photo
    from PIL import Image
    import io
    buf = io.BytesIO(); Image.new("RGB", (10,10), (1,2,3)).save(buf, format="PNG")
    r = client.post("/media/upload", headers=headers, files={"file": ("p.png", buf.getvalue(), "image/png")}, data={"trip_id": trip_id, "media_type": "photo"})
    assert r.status_code == 200
    media_id = r.json()["media"]["id"]
    # set cover
    r2 = client.put(f"/wall/items/{trip_id}", headers=headers, json={"cover_media_id": media_id})
    assert r2.status_code == 200
    assert r2.json()["item"]["cover_media_id"] == media_id
    # delete media
    r3 = client.delete(f"/media/{media_id}", headers=headers)
    assert r3.status_code == 200
    # cover should be cleared
    r4 = client.get(f"/trips/{trip_id}", headers=headers)
    assert r4.status_code == 200
    assert r4.json()["trip"]["cover_media_id"] is None
