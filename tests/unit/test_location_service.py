from datetime import datetime, timedelta, timezone

from core.database import create_user
from core.services.location_service import get_latest, get_settings, ingest_batch, list_live, update_settings


def _user(db_session, suffix: str):
    return create_user(
        email=f"loc{suffix}@example.com",
        username=f"loc_{suffix}",
        password_hash="hash",
        display_name=f"Loc {suffix}",
        db=db_session,
    )


def test_location_settings_defaults_and_update(db_session):
    user = _user(db_session, "settings")
    s = get_settings(user_id=user.id, db=db_session)
    assert s["sharing_enabled"] is False
    assert s["mode"] == "manual"
    assert s["visibility"] == "private"

    s2 = update_settings(user_id=user.id, sharing_enabled=True, mode="periodic", interval_minutes=15, visibility="public", db=db_session)
    assert s2["sharing_enabled"] is True
    assert s2["mode"] == "periodic"
    assert s2["interval_minutes"] == 15
    assert s2["visibility"] == "public"


def test_ingest_batch_dedup_and_latest(db_session):
    user = _user(db_session, "batch")
    t1 = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=5)
    t2 = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)

    r1 = ingest_batch(
        user_id=user.id,
        device_id="dev1",
        points=[
            {"client_point_id": "p1", "lat": 10.0, "lng": 20.0, "accuracy_m": 5.0, "recorded_at": t1, "source": "android", "mode": "manual"},
            {"client_point_id": "p2", "lat": 11.0, "lng": 21.0, "accuracy_m": 6.0, "recorded_at": t2, "source": "android", "mode": "manual"},
        ],
        db=db_session,
    )
    assert r1["accepted"] == 2
    assert r1["duplicates"] == 0

    # duplicate resend
    r2 = ingest_batch(
        user_id=user.id,
        device_id="dev1",
        points=[
            {"client_point_id": "p2", "lat": 11.0, "lng": 21.0, "accuracy_m": 6.0, "recorded_at": t2, "source": "android", "mode": "manual"},
        ],
        db=db_session,
    )
    assert r2["accepted"] == 0
    assert r2["duplicates"] == 1

    latest = get_latest(user_id=user.id, db=db_session)
    assert latest["point"] is not None
    assert latest["point"]["lat"] == 11.0
    assert latest["point"]["lng"] == 21.0


def test_older_point_does_not_overwrite_last_location(db_session):
    user = _user(db_session, "older")
    newer = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    older = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=10)

    ingest_batch(
        user_id=user.id,
        device_id="dev1",
        points=[{"client_point_id": "new", "lat": 1.0, "lng": 2.0, "recorded_at": newer}],
        db=db_session,
    )
    ingest_batch(
        user_id=user.id,
        device_id="dev1",
        points=[{"client_point_id": "old", "lat": 9.0, "lng": 9.0, "recorded_at": older}],
        db=db_session,
    )

    latest = get_latest(user_id=user.id, db=db_session)
    assert latest["point"]["lat"] == 1.0
    assert latest["point"]["lng"] == 2.0


def test_list_live_respects_privacy(db_session):
    u_public = _user(db_session, "pub")
    u_private = _user(db_session, "priv")
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    update_settings(user_id=u_public.id, sharing_enabled=True, mode="manual", visibility="public", db=db_session)
    update_settings(user_id=u_private.id, sharing_enabled=True, mode="manual", visibility="private", db=db_session)

    ingest_batch(user_id=u_public.id, device_id="d1", points=[{"client_point_id": "a", "lat": 50.0, "lng": 30.0, "recorded_at": now}], db=db_session)
    ingest_batch(user_id=u_private.id, device_id="d2", points=[{"client_point_id": "b", "lat": 51.0, "lng": 31.0, "recorded_at": now}], db=db_session)

    items = list_live(current_user_id=None, db=db_session)
    ids = {i["user_id"] for i in items}
    assert u_public.id in ids
    assert u_private.id not in ids

    # owner can see self even if private
    items_self = list_live(current_user_id=u_private.id, db=db_session)
    ids_self = {i["user_id"] for i in items_self}
    assert u_private.id in ids_self


def test_ingest_batch_rejects_future_point_individually(db_session):
    user = _user(db_session, "future")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    future = now + timedelta(hours=1)

    res = ingest_batch(
        user_id=user.id,
        device_id="dev1",
        points=[
            {"client_point_id": "good", "lat": 10.0, "lng": 20.0, "recorded_at": now},
            {"client_point_id": "future", "lat": 11.0, "lng": 21.0, "recorded_at": future},
        ],
        db=db_session,
    )
    assert res["accepted"] == 1
    assert res["duplicates"] == 0
    assert res["rejected"] == 1
    assert res["rejected_ids"] == ["future"]

    latest = get_latest(user_id=user.id, db=db_session)
    assert latest["point"]["lat"] == 10.0
    assert latest["point"]["lng"] == 20.0


def test_get_settings_does_not_persist_row_and_self_is_visible_in_live(db_session):
    from core.db.models import UserLocationSettingsModel

    user = _user(db_session, "nosettings")
    s = get_settings(user_id=user.id, db=db_session)
    assert s["sharing_enabled"] is False
    assert db_session.query(UserLocationSettingsModel).filter_by(user_id=user.id).first() is None

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    ingest_batch(
        user_id=user.id,
        device_id="d1",
        points=[{"client_point_id": "p1", "lat": 12.0, "lng": 13.0, "recorded_at": now}],
        db=db_session,
    )

    # Self is visible even without a persisted settings row.
    self_items = list_live(current_user_id=user.id, db=db_session)
    assert any(i["user_id"] == user.id and i["lat"] == 12.0 for i in self_items)

    # Private by default -> invisible to another user / anonymous.
    anon_items = list_live(current_user_id=None, db=db_session)
    assert all(i["user_id"] != user.id for i in anon_items)


def test_live_excludes_points_older_than_max_age(db_session):
    user = _user(db_session, "oldlive")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    old = now - timedelta(days=2)

    update_settings(user_id=user.id, sharing_enabled=True, mode="manual", visibility="public", db=db_session)
    ingest_batch(
        user_id=user.id,
        device_id="d1",
        points=[{"client_point_id": "old", "lat": 14.0, "lng": 15.0, "recorded_at": old}],
        db=db_session,
    )

    assert all(i["user_id"] != user.id for i in list_live(current_user_id=user.id, db=db_session))

    # /me/latest still returns the last known point with stale flag.
    latest = get_latest(user_id=user.id, db=db_session)
    assert latest["point"] is not None
    assert latest["point"]["is_stale"] is True
