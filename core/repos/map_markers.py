from __future__ import annotations

import uuid

from core.db.models import MediaModel, TripMapMarkerMediaModel, TripMapMarkerModel, _utcnow
from core.db.session import _managed_session
from core.error_handling import NotFoundError, ValidationError

ALLOWED_MARKER_TYPES = {"note", "photo", "album"}


def _normalize_type(marker_type: str) -> str:
    t = (marker_type or "").strip().lower()
    if t not in ALLOWED_MARKER_TYPES:
        raise ValidationError("Некорректный тип маркера", field="type")
    return t


def _ensure_finite_number(value: float | None, field: str) -> float | None:
    if value is None:
        return None
    try:
        v = float(value)
    except Exception:
        raise ValidationError(f"Некорректное значение {field}", field=field)
    if not (v == v and abs(v) != float("inf")):
        raise ValidationError(f"Некорректное значение {field}", field=field)
    return v


def _marker_to_dict(row: TripMapMarkerModel, media_rows: list[dict] | None = None) -> dict:
    return {
        "id": row.id,
        "trip_id": row.trip_id,
        "type": row.type,
        "lat": float(row.lat),
        "lng": float(row.lng),
        "text": row.text,
        "sort_order": float(row.sort_order or 0),
        "created_by": row.created_by,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "media_items": media_rows or [],
    }


def list_trip_map_markers(trip_id: str, db=None) -> list[dict]:
    with _managed_session(db) as session:
        rows = (
            session.query(TripMapMarkerModel)
            .filter_by(trip_id=trip_id)
            .order_by(TripMapMarkerModel.sort_order.asc(), TripMapMarkerModel.created_at.desc())
            .all()
        )
        marker_ids = [r.id for r in rows]
        media_by_marker: dict[str, list[dict]] = {mid: [] for mid in marker_ids}
        if marker_ids:
            links = (
                session.query(TripMapMarkerMediaModel, MediaModel)
                .join(MediaModel, MediaModel.id == TripMapMarkerMediaModel.media_id)
                .filter(TripMapMarkerMediaModel.marker_id.in_(marker_ids))
                .order_by(TripMapMarkerMediaModel.sort_order.asc(), TripMapMarkerMediaModel.created_at.asc())
                .all()
            )
            for link, media in links:
                media_by_marker.setdefault(link.marker_id, []).append({
                    "id": media.id,
                    "file_name": media.file_name,
                    "file_path": media.file_path,
                    "media_type": media.media_type,
                    "coordinate_lat": media.coordinate_lat,
                    "coordinate_lng": media.coordinate_lng,
                    "file_url": f"/media/{media.id}/file",
                    "thumb_url": f"/media/{media.id}/thumb",
                    "sort_order": float(link.sort_order or 0),
                })
        return [_marker_to_dict(r, media_by_marker.get(r.id, [])) for r in rows]


def create_trip_map_marker(*, trip_id: str, marker_type: str, lat: float, lng: float, text: str | None = None, sort_order: float | None = None, created_by: str | None = None, db=None) -> dict:
    with _managed_session(db) as session:
        mtype = _normalize_type(marker_type)
        if not (float(lat) == float(lat) and -90 <= float(lat) <= 90):
            raise ValidationError("Некорректная широта", field="lat")
        if not (float(lng) == float(lng) and -180 <= float(lng) <= 180):
            raise ValidationError("Некорректная долгота", field="lng")
        if mtype == "note":
            text = (text or "").strip() or None
        else:
            text = None
        sort_order = _ensure_finite_number(sort_order, "sort_order")
        if sort_order is None:
            # put new markers at end (max+1)
            max_row = session.query(TripMapMarkerModel.sort_order).filter_by(trip_id=trip_id).order_by(TripMapMarkerModel.sort_order.desc()).first()
            sort_order = float(max_row[0] + 1) if max_row and max_row[0] is not None else 0.0
        row = TripMapMarkerModel(
            id=str(uuid.uuid4()),
            trip_id=trip_id,
            type=mtype,
            lat=float(lat),
            lng=float(lng),
            text=text,
            sort_order=float(sort_order),
            created_by=created_by,
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        session.add(row)
        session.flush()
        return _marker_to_dict(row, [])


def update_trip_map_marker(*, trip_id: str, marker_id: str, lat: float | None = None, lng: float | None = None, text: str | None = None, sort_order: float | None = None, db=None) -> dict:
    with _managed_session(db) as session:
        row = session.query(TripMapMarkerModel).filter_by(trip_id=trip_id, id=marker_id).first()
        if row is None:
            raise NotFoundError("MapMarker", marker_id)
        if lat is not None:
            if not (-90 <= float(lat) <= 90):
                raise ValidationError("Некорректная широта", field="lat")
            row.lat = float(lat)
        if lng is not None:
            if not (-180 <= float(lng) <= 180):
                raise ValidationError("Некорректная долгота", field="lng")
            row.lng = float(lng)
        if text is not None:
            if row.type != "note":
                raise ValidationError("Текст поддерживается только для заметок", field="text")
            row.text = (text or "").strip() or None
        sort_order = _ensure_finite_number(sort_order, "sort_order")
        if sort_order is not None:
            row.sort_order = float(sort_order)
        row.updated_at = _utcnow()
        session.flush()

        # if marker moved, keep attached media coords in sync
        if lat is not None or lng is not None:
            links = session.query(TripMapMarkerMediaModel).filter_by(marker_id=row.id).all()
            if links:
                media_ids = [l.media_id for l in links]
                session.query(MediaModel).filter(MediaModel.id.in_(media_ids), MediaModel.trip_id == trip_id).update(
                    {MediaModel.coordinate_lat: row.lat, MediaModel.coordinate_lng: row.lng}, synchronize_session=False
                )
                session.flush()

        media_rows = _media_rows_for_marker(session, trip_id, row.id)
        return _marker_to_dict(row, media_rows)


def delete_trip_map_marker(*, trip_id: str, marker_id: str, db=None) -> dict:
    with _managed_session(db) as session:
        row = session.query(TripMapMarkerModel).filter_by(trip_id=trip_id, id=marker_id).first()
        if row is None:
            raise NotFoundError("MapMarker", marker_id)
        # links will cascade; media coords are kept (explicit policy)
        session.delete(row)
        session.flush()
        return {"deleted_marker_id": marker_id}


def _media_rows_for_marker(session, trip_id: str, marker_id: str) -> list[dict]:
    links = (
        session.query(TripMapMarkerMediaModel, MediaModel)
        .join(MediaModel, MediaModel.id == TripMapMarkerMediaModel.media_id)
        .filter(TripMapMarkerMediaModel.marker_id == marker_id, MediaModel.trip_id == trip_id)
        .order_by(TripMapMarkerMediaModel.sort_order.asc(), TripMapMarkerMediaModel.created_at.asc())
        .all()
    )
    out = []
    for link, media in links:
        out.append({
            "id": media.id,
            "file_name": media.file_name,
            "file_path": media.file_path,
            "media_type": media.media_type,
            "coordinate_lat": media.coordinate_lat,
            "coordinate_lng": media.coordinate_lng,
            "file_url": f"/media/{media.id}/file",
            "thumb_url": f"/media/{media.id}/thumb",
            "sort_order": float(link.sort_order or 0),
        })
    return out


def attach_media_to_marker(*, trip_id: str, marker_id: str, media_ids: list[str], db=None) -> dict:
    with _managed_session(db) as session:
        marker = session.query(TripMapMarkerModel).filter_by(trip_id=trip_id, id=marker_id).first()
        if marker is None:
            raise NotFoundError("MapMarker", marker_id)
        if marker.type not in {"photo", "album"}:
            raise ValidationError("К этому типу маркера нельзя привязать фото", field="type")

        clean_ids: list[str] = []
        seen: set[str] = set()
        for mid in media_ids or []:
            if isinstance(mid, str) and mid and mid not in seen:
                clean_ids.append(mid)
                seen.add(mid)
        if not clean_ids:
            raise ValidationError("Нужно выбрать хотя бы одно фото", field="media_ids")

        if marker.type == "photo" and len(clean_ids) != 1:
            raise ValidationError("Маркер фото поддерживает только одно фото", field="media_ids")
        if marker.type == "photo":
            existing_count = session.query(TripMapMarkerMediaModel).filter_by(marker_id=marker.id).count()
            # allow replacing the single photo
            if existing_count > 0:
                session.query(TripMapMarkerMediaModel).filter_by(marker_id=marker.id).delete(synchronize_session=False)

        # validate media belong to same trip
        medias = session.query(MediaModel).filter(MediaModel.id.in_(clean_ids), MediaModel.trip_id == trip_id).all()
        found = {m.id for m in medias}
        missing = [mid for mid in clean_ids if mid not in found]
        if missing:
            raise ValidationError("Некоторые фото не найдены в этой поездке", field="media_ids")

        # Policy (Option A): media coordinates follow marker coords on attach/move.
        # A media item can belong to only one map marker entity. Rebind moves it.
        previous_links = session.query(TripMapMarkerMediaModel).filter(
            TripMapMarkerMediaModel.media_id.in_(clean_ids),
            TripMapMarkerMediaModel.marker_id != marker.id,
        ).all()
        displaced_marker_ids = {l.marker_id for l in previous_links}
        if previous_links:
            session.query(TripMapMarkerMediaModel).filter(
                TripMapMarkerMediaModel.media_id.in_(clean_ids),
                TripMapMarkerMediaModel.marker_id != marker.id,
            ).delete(synchronize_session=False)
            session.flush()
            # Clean up empty photo markers left after move (avoid orphan markers).
            if displaced_marker_ids:
                for dm_id in displaced_marker_ids:
                    dm = session.query(TripMapMarkerModel).filter_by(trip_id=trip_id, id=dm_id).first()
                    if dm is None:
                        continue
                    remaining = session.query(TripMapMarkerMediaModel.id).filter_by(marker_id=dm_id).first()
                    if remaining is None and dm.type == "photo":
                        session.delete(dm)

        # determine next sort order
        max_row = (
            session.query(TripMapMarkerMediaModel.sort_order)
            .filter_by(marker_id=marker.id)
            .order_by(TripMapMarkerMediaModel.sort_order.desc())
            .first()
        )
        next_order = float(max_row[0] + 1) if max_row and max_row[0] is not None else 0.0

        existing_links = {
            row.media_id
            for row in session.query(TripMapMarkerMediaModel).filter_by(marker_id=marker.id).all()
        }
        for mid in clean_ids:
            if mid in existing_links:
                continue
            session.add(TripMapMarkerMediaModel(
                id=str(uuid.uuid4()),
                marker_id=marker.id,
                media_id=mid,
                sort_order=next_order,
                created_at=_utcnow(),
            ))
            next_order += 1.0

        # bind coords of attached media to marker coords
        session.query(MediaModel).filter(MediaModel.id.in_(clean_ids), MediaModel.trip_id == trip_id).update(
            {MediaModel.coordinate_lat: marker.lat, MediaModel.coordinate_lng: marker.lng},
            synchronize_session=False,
        )

        marker.updated_at = _utcnow()
        session.flush()
        return _marker_to_dict(marker, _media_rows_for_marker(session, trip_id, marker.id))


def detach_media_from_marker(*, trip_id: str, marker_id: str, media_id: str, db=None) -> dict:
    with _managed_session(db) as session:
        marker = session.query(TripMapMarkerModel).filter_by(trip_id=trip_id, id=marker_id).first()
        if marker is None:
            raise NotFoundError("MapMarker", marker_id)
        link = session.query(TripMapMarkerMediaModel).filter_by(marker_id=marker.id, media_id=media_id).first()
        if link is None:
            raise NotFoundError("MapMarkerMedia", media_id)
        session.delete(link)
        session.flush()
        remaining = session.query(TripMapMarkerMediaModel.id).filter_by(marker_id=marker.id).first()
        if remaining is None and marker.type == "photo":
            # Policy A: empty photo marker is not useful; auto-remove.
            payload = _marker_to_dict(marker, [])
            payload["deleted"] = True
            session.delete(marker)
            session.flush()
            return payload
        marker.updated_at = _utcnow()
        session.flush()
        return _marker_to_dict(marker, _media_rows_for_marker(session, trip_id, marker.id))


def reorder_trip_map_markers(*, trip_id: str, ordered_ids: list[str], db=None) -> list[dict]:
    with _managed_session(db) as session:
        rows = session.query(TripMapMarkerModel).filter_by(trip_id=trip_id).all()
        by_id = {r.id: r for r in rows}
        seen: set[str] = set()
        order = 0.0
        for mid in ordered_ids or []:
            if not isinstance(mid, str) or mid in seen:
                continue
            row = by_id.get(mid)
            if row is None:
                raise ValidationError("Маркер для сортировки не найден", field="ordered_ids")
            row.sort_order = order
            row.updated_at = _utcnow()
            seen.add(mid)
            order += 1.0
        # keep any missing markers at end in stable order
        remaining = [r for r in rows if r.id not in seen]
        remaining.sort(key=lambda r: (float(r.sort_order or 0), r.created_at))
        for row in remaining:
            row.sort_order = order
            order += 1.0
        session.flush()
        return list_trip_map_markers(trip_id, db=session)
