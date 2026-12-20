from core.database import get_trip_by_id, get_user_by_id, list_trip_events


def list_collapsed_trip_events(*, q: str | None, limit: int, current_user_id: str | None, db=None) -> list[dict]:
    """List trip events collapsed by same user+trip+type within a 15-minute window."""
    safe_limit = max(1, min(int(limit), 200))
    # Filter visibility in SQL before limit to avoid private-event starvation (#36).
    raw = list_trip_events(limit=max(safe_limit * 3, 50), q=q, db=db, current_user_id=current_user_id)
    window_sec = 15 * 60
    collapsed = []
    for e in raw:
        if collapsed:
            last, count = collapsed[-1]
            same = (
                last.user_id == e.user_id
                and last.trip_id == e.trip_id
                and last.event_type == e.event_type
                and last.created_at is not None
                and e.created_at is not None
                and abs((last.created_at - e.created_at).total_seconds()) <= window_sec
            )
            if same:
                collapsed[-1] = (last, count + 1)
                continue
        collapsed.append((e, 1))

    user_cache: dict[str, str] = {}
    trip_cache: dict[str, object] = {}
    items = []
    for e, count in collapsed[:safe_limit]:
        trip = trip_cache.get(e.trip_id)
        if e.trip_id not in trip_cache:
            trip = get_trip_by_id(e.trip_id, db=db)
            trip_cache[e.trip_id] = trip
        if trip is None:
            continue
        visibility = getattr(trip, "visibility", "private") or "private"
        if not (current_user_id and trip.user_id == current_user_id) and visibility != "public":
            continue
        uid = e.user_id
        if uid not in user_cache:
            u = get_user_by_id(uid, db=db)
            user_cache[uid] = (u.display_name or u.username) if u else "Пользователь"
        msg = e.message or ""
        if count > 1:
            if e.event_type == "media_added":
                msg = f"добавил(а) новые фото в «{e.trip_name}» ({count} обновления) — зацените! 📸"
            elif e.event_type == "updated":
                msg = f"обновил(а) поездку «{e.trip_name}» несколько раз ({count}) — там явно что-то интересное! ✨"
            elif e.event_type == "created":
                msg = f"добавил(а) новую поездку «{e.trip_name}»!"
            else:
                msg = (msg or f"обновил(а) «{e.trip_name}»") + f" (x{count})"
        items.append({
            "id": e.id,
            "trip_id": e.trip_id,
            "user_id": e.user_id,
            "user_name": user_cache[uid],
            "event_type": e.event_type,
            "trip_name": e.trip_name,
            "message": msg,
            "created_at": e.created_at.isoformat() if e.created_at else None,
            "is_mine": bool(current_user_id and uid == current_user_id),
        })
    return items
