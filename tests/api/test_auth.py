"""Тесты аутентификации: хеширование паролей, JWT, защита эндпоинтов."""

from datetime import timedelta

import pytest

from core.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from core.database import get_user_by_username
from core.error_handling import UnauthorizedError, ValidationError


# ============ Unit: hashing & tokens ============

def test_hash_password_uses_bcrypt_salt():
    first = hash_password("password123")
    second = hash_password("password123")

    assert first != second  # уникальная соль на каждый хеш
    assert first != "password123"
    assert first.startswith("$2")
    assert verify_password("password123", first) is True
    assert verify_password("password124", first) is False
    assert verify_password("password123", second) is True


def test_hash_password_rejects_empty_and_too_long():
    with pytest.raises(ValidationError):
        hash_password("")
    with pytest.raises(ValidationError):
        hash_password("a" * 73)


def test_verify_password_handles_garbage_hash():
    assert verify_password("password123", "not-a-bcrypt-hash") is False
    assert verify_password("", "$2b$12$abc") is False


def test_access_token_roundtrip():
    token = create_access_token("user-123", "alice")
    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
    assert payload["username"] == "alice"
    assert "exp" in payload


def test_expired_access_token_is_rejected():
    token = create_access_token("user-123", "alice", expires_delta=timedelta(seconds=-5))
    with pytest.raises(UnauthorizedError):
        decode_access_token(token)


def test_invalid_access_token_is_rejected():
    with pytest.raises(UnauthorizedError):
        decode_access_token("not-a-jwt")
    with pytest.raises(UnauthorizedError):
        decode_access_token("")


# ============ API: register / login / me ============

def test_register_stores_bcrypt_hash_not_plaintext(client, register_user):
    user, _ = register_user(password="supersecret1")

    db_user = get_user_by_username(user["username"])
    assert db_user is not None
    assert db_user.password_hash != "supersecret1"
    assert db_user.password_hash.startswith("$2")
    assert verify_password("supersecret1", db_user.password_hash) is True


def test_login_by_username_returns_token(client, register_user):
    user, _ = register_user(password="supersecret1")

    resp = client.post(
        "/auth/login",
        json={"username": user["username"], "password": "supersecret1"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["user"]["id"] == user["id"]
    assert data["access_token"]

    me = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["user"]["username"] == user["username"]


def test_login_by_email_returns_token(client, register_user):
    user, _ = register_user(password="supersecret1")

    resp = client.post(
        "/auth/login",
        json={"username": user["email"], "password": "supersecret1"},
    )

    assert resp.status_code == 200
    assert resp.json()["user"]["id"] == user["id"]


def test_login_wrong_password_returns_401(client, register_user):
    user, _ = register_user(password="supersecret1")

    resp = client.post(
        "/auth/login",
        json={"username": user["username"], "password": "wrongpassword"},
    )

    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "ERR_UNAUTHORIZED"


def test_patch_me_updates_profile(client, register_user):
    user, headers = register_user()
    resp = client.patch(
        "/auth/me",
        headers=headers,
        json={"display_name": "New Name", "home_lat": 55.75, "home_lng": 37.61},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["user"]["display_name"] == "New Name"
    assert data["user"]["home_lat"] == pytest.approx(55.75)
    assert data["user"]["home_lng"] == pytest.approx(37.61)


def test_patch_me_clears_home_coords(client, register_user):
    user, headers = register_user()
    client.patch("/auth/me", headers=headers, json={"home_lat": 1.0, "home_lng": 2.0})
    resp = client.patch("/auth/me", headers=headers, json={"home_lat": None, "home_lng": None})
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["home_lat"] is None
    assert data["user"]["home_lng"] is None


def test_login_unknown_user_returns_401(client):
    resp = client.post(
        "/auth/login",
        json={"username": "nobody_here", "password": "password123"},
    )

    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "ERR_UNAUTHORIZED"


def test_me_requires_valid_bearer_token(client, register_user):
    _, headers = register_user()

    client.cookies.clear()
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer broken"}).status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401
    assert client.get("/auth/me", headers=headers).status_code == 200


def test_expired_token_rejected_by_api(client, register_user):
    user, _ = register_user()
    expired = create_access_token(user["id"], user["username"], expires_delta=timedelta(seconds=-1))

    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})

    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "ERR_UNAUTHORIZED"


def test_duplicate_email_returns_409(client, register_user):
    user, _ = register_user()
    resp = client.post(
        "/auth/register",
        json={
            "email": user["email"],
            "username": "another_unique_name",
            "password": "password123",
            "display_name": "Other",
        },
    )

    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "ERR_DUPLICATE"


# ============ API: validation & user_id from token only ============

@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "username": "validuser", "password": "password123", "display_name": "X"},
        {"email": "a@example.com", "username": "ab", "password": "password123", "display_name": "X"},
        {"email": "a@example.com", "username": "bad user!", "password": "password123", "display_name": "X"},
        {"email": "a@example.com", "username": "validuser", "password": "short", "display_name": "X"},
        {"email": "a@example.com", "username": "validuser", "password": "password123", "display_name": ""},
        {"email": "a@example.com", "username": "validuser", "password": "password123", "display_name": "X", "user_id": "hack"},
        {"email": "a@example.com", "username": "validuser", "password": "password123"},
    ],
)
def test_register_validation_errors_are_standardized(client, payload):
    resp = client.post("/auth/register", json=payload)

    assert resp.status_code == 422
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "ERR_VALIDATION"
    assert body["error"]["status"] == 422
    assert "errors" in body["error"]["metadata"]


@pytest.mark.parametrize("bad_path", ["/trips", "/trips/anything", "/media"])
def test_protected_endpoints_require_token(client, bad_path):
    if bad_path == "/trips":
        resp = client.get(bad_path)
        assert resp.status_code == 401
        resp_post = client.post(bad_path, json={"name": "X"})
        assert resp_post.status_code == 401
    elif bad_path == "/media":
        resp = client.post(bad_path, json={"file_name": "x.jpg"})
        assert resp.status_code == 401
    else:
        resp = client.get(bad_path)
        assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "ERR_UNAUTHORIZED"


def test_trip_creation_rejects_user_id_field(client, register_user):
    _, headers = register_user()
    resp = client.post(
        "/trips",
        headers=headers,
        json={"name": "X", "route_points": [], "user_id": "someone-else"},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ERR_VALIDATION"


@pytest.mark.parametrize(
    "payload",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "X", "route_points": [{"lat": 91.0, "lng": 0.0}]},
        {"name": "X", "route_points": [{"lat": 0.0, "lng": 181.0}]},
        {"name": "X", "route_format": "exe"},
        {"name": "X", "route_points": [{"lat": "abc", "lng": 0.0}]},
    ],
)
def test_trip_creation_validation_errors(client, register_user, payload):
    _, headers = register_user()
    resp = client.post("/trips", headers=headers, json=payload)

    assert resp.status_code == 422
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "ERR_VALIDATION"


def test_user_id_comes_only_from_token(client, register_user):
    owner, owner_headers = register_user()
    other, other_headers = register_user()

    created = client.post(
        "/trips",
        headers=owner_headers,
        params={"user_id": other["id"]},
        json={"name": "Token Owned", "route_points": []},
    )
    assert created.status_code == 200
    trip = created.json()["trip"]
    assert trip["user_id"] == owner["id"]

    # Подмена query-параметра не меняет выборку списка.
    owner_list = client.get("/trips", headers=owner_headers, params={"user_id": other["id"]})
    assert owner_list.status_code == 200
    assert [t["id"] for t in owner_list.json()["trips"]] == [trip["id"]]

    other_list = client.get("/trips", headers=other_headers)
    assert other_list.status_code == 200
    assert other_list.json()["trips"] == []


# ============ «Запомнить меня» ============

def test_login_remember_me_issues_long_lived_expiring_token(client, register_user):
    user, _ = register_user(password="supersecret1")

    resp = client.post(
        "/auth/login",
        json={
            "username": user["username"],
            "password": "supersecret1",
            "remember_me": True,
        },
    )

    assert resp.status_code == 200
    token = resp.json()["access_token"]
    payload = decode_access_token(token)
    assert payload["sub"] == user["id"]
    assert payload["remember"] is True
    # Security fix: remember-me tokens expire too (long TTL), not eternal.
    assert "exp" in payload
    assert payload["exp"] > payload["iat"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["id"] == user["id"]


def test_login_without_remember_me_keeps_expiring_token(client, register_user):
    user, _ = register_user(password="supersecret1")

    resp = client.post(
        "/auth/login",
        json={"username": user["username"], "password": "supersecret1"},
    )

    assert resp.status_code == 200
    payload = decode_access_token(resp.json()["access_token"])
    assert "exp" in payload
    assert "remember" not in payload


def test_remember_me_must_be_boolean(client, register_user):
    user, _ = register_user(password="supersecret1")
    resp = client.post(
        "/auth/login",
        json={
            "username": user["username"],
            "password": "supersecret1",
            "remember_me": "yes-please",
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ERR_VALIDATION"


def test_jwt_secret_file_is_persistent_and_private(tmp_path, monkeypatch):
    from core import auth as auth_module

    monkeypatch.delenv("TRAVEL_JWT_SECRET", raising=False)
    secret_file = tmp_path / ".jwt_secret"
    monkeypatch.setenv("TRAVEL_JWT_SECRET_FILE", str(secret_file))

    first = auth_module._load_or_create_secret()
    second = auth_module._load_or_create_secret()

    assert first == second
    assert len(first) > 30
    assert secret_file.read_text(encoding="utf-8").strip() == first
    assert (secret_file.stat().st_mode & 0o777) == 0o600


def test_jwt_secret_env_has_priority(tmp_path, monkeypatch):
    from core import auth as auth_module

    secret_file = tmp_path / ".jwt_secret"
    monkeypatch.setenv("TRAVEL_JWT_SECRET_FILE", str(secret_file))
    monkeypatch.setenv("TRAVEL_JWT_SECRET", "env-secret-value")

    assert auth_module._load_or_create_secret() == "env-secret-value"
    assert not secret_file.exists()


def test_avatar_accepts_token_query(client, register_user):
    """Image tags cannot send headers: avatar must accept JWT via ?token=."""
    user, headers = register_user()
    token = headers.get("Authorization", "").replace("Bearer ", "")
    client.cookies.clear()
    r = client.get(f"/auth/avatar?uid={user['id']}&token={token}")
    # User has no avatar yet -> 404 means auth passed; 401 would mean token rejected.
    assert r.status_code in (200, 404)
    assert r.status_code != 401

    r_bad = client.get(f"/auth/avatar?uid={user['id']}&token=not-a-jwt")
    assert r_bad.status_code == 401
