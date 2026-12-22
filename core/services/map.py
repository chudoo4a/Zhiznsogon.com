import json

from core.database import TripModel, UserModel, list_users_with_home_location


def get_user_locations(current_user_id: str, db=None) -> list[dict]:
    # Privacy (P1 #11): expose only current user's location by default.
    users = list_users_with_home_location(db=db)
    items = []
    for u in users:
        if u.id != current_user_id:
            continue
        items.append({
            "id": u.id,
            "display_name": u.display_name,
            "username": u.username,
            "avatar_url": f"/auth/avatar?uid={u.id}" if getattr(u, "avatar_path", None) else None,
            "home_lat": u.home_lat,
            "home_lng": u.home_lng,
            "is_me": True,
        })
    return items


def _trip_map_item(t, current_user_id: str, owner_name: str) -> dict:
    pts = []
    try:
        parsed = json.loads(t.route_json or "[]")
        if isinstance(parsed, list):
            if len(parsed) > 300:
                step = max(1, len(parsed)//300)
                parsed = parsed[::step]
            for p in parsed:
                lat = p.get("lat"); lng = p.get("lng")
                if lat is None or lng is None:
                    continue
                lat=float(lat); lng=float(lng)
                if -90 <= lat <= 90 and -180 <= lng <= 180:
                    pts.append({"lat": lat, "lng": lng})
    except Exception:
        pts = []
    return {
        "id": t.id,
        "name": t.name,
        "user_id": t.user_id,
        "owner_name": owner_name,
        "is_owner": t.user_id == current_user_id,
        "route_points": pts,
    }


def get_map_trips(*, limit: int = 100, current_user_id: str, db) -> list[dict]:
    safe_limit = max(1, min(int(limit), 200))
    session = db
    # Visibility policy: own trips + public trips from others.
    from sqlalchemy import or_
    rows = (
        session.query(TripModel)
        .filter(or_(TripModel.user_id == current_user_id, TripModel.visibility == "public"))
        .order_by(TripModel.created_at.desc())
        .limit(safe_limit)
        .all()
    )
    user_ids = list({t.user_id for t in rows})
    names = {}
    if user_ids:
        users = session.query(UserModel).filter(UserModel.id.in_(user_ids)).all()
        names = {u.id: (u.display_name or u.username) for u in users}
    return [_trip_map_item(t, current_user_id, names.get(t.user_id, "Пользователь")) for t in rows]


def get_map_trip(*, trip, current_user_id: str, db) -> dict:
    owner = db.query(UserModel).filter(UserModel.id == trip.user_id).first()
    owner_name = (owner.display_name or owner.username) if owner else "Пользователь"
    return _trip_map_item(trip, current_user_id, owner_name)
