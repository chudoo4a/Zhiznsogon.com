#!/usr/bin/env python3
"""Safe orphan-upload report/move tool.

Dry-run by default. Refuses to run against a missing SQLite DB.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from core.database import init_engine, SessionLocal, MediaModel, UserModel
from media.storage import get_upload_dir, resolve_stored_path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_DB_URL = f"sqlite:///{_PROJECT_ROOT / 'travel_website.db'}"


def _sqlite_path_from_url(url: str) -> Path | None:
    if not url.startswith("sqlite:///"):
        return None
    p = url.replace("sqlite:///", "", 1)
    if p == ":memory:":
        return None
    return Path(p).expanduser().resolve()


def _collect_referenced(session) -> set[Path]:
    referenced: set[Path] = set()
    for (p,) in session.query(MediaModel.file_path).all():
        if p:
            rp = resolve_stored_path(str(p))
            if rp:
                referenced.add(rp.resolve())
    for (p,) in session.query(UserModel.avatar_path).filter(UserModel.avatar_path.isnot(None)).all():
        if p:
            rp = resolve_stored_path(str(p))
            if rp:
                referenced.add(rp.resolve())
    return referenced


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Move orphan files to trash")
    parser.add_argument("--yes", action="store_true", help="Required with --apply")
    parser.add_argument("--db", default=os.getenv("TRAVEL_DATABASE_URL", _DEFAULT_DB_URL), help="DB URL (must exist for sqlite)")
    parser.add_argument("--uploads-dir", default=os.getenv("TRAVEL_UPLOAD_DIR"), help="Uploads dir (default: env/config)")
    parser.add_argument("--min-age-seconds", type=int, default=3600, help="Skip files newer than this")
    args = parser.parse_args()

    if args.apply and not args.yes:
        print("Refusing --apply without --yes")
        return 2

    db_path = _sqlite_path_from_url(args.db)
    if db_path is not None and not db_path.exists():
        print(f"Refusing to run: SQLite DB does not exist: {db_path}")
        return 2

    # Connect to existing DB without creating schema.
    init_engine(args.db, preflight=False)
    session = SessionLocal()
    try:
        referenced = _collect_referenced(session)

        upload_dir = Path(args.uploads_dir).expanduser().resolve() if args.uploads_dir else get_upload_dir().resolve()
        if not upload_dir.exists():
            print(f"Uploads dir not found: {upload_dir}")
            return 2

        now = time.time()
        orphans: list[Path] = []
        for path in upload_dir.rglob('*'):
            if not path.is_file():
                continue
            if 'trash' in path.parts:
                continue
            try:
                age = now - path.stat().st_mtime
            except OSError:
                continue
            if age < args.min_age_seconds:
                continue
            rp = path.resolve()
            if rp not in referenced:
                # for .thumb.jpg, keep if original is referenced
                if rp.name.endswith('.thumb.jpg'):
                    orig = Path(str(rp)[:-len('.thumb.jpg')])
                    if orig in referenced:
                        continue
                orphans.append(rp)

        print(f"DB: {args.db}")
        print(f"Uploads: {upload_dir}")
        print(f"Referenced files: {len(referenced)}")
        print(f"Candidate orphan files: {len(orphans)}")
        for p in orphans[:200]:
            print("ORPHAN:", p)

        if not args.apply:
            print("Dry-run only. Re-run with --apply --yes to move candidates to uploads/trash.")
            return 0

        # Re-query DB before destructive move to reduce race window.
        referenced = _collect_referenced(session)

        trash = upload_dir / 'trash'
        trash.mkdir(parents=True, exist_ok=True)
        moved = 0
        for p in orphans:
            rp = p.resolve()
            # Recheck stale snapshot and fresh DB refs.
            if rp in referenced:
                continue
            if rp.name.endswith('.thumb.jpg'):
                orig = Path(str(rp)[:-len('.thumb.jpg')])
                if orig in referenced:
                    continue
            # Skip files that became young/recent (race safety).
            try:
                age = time.time() - rp.stat().st_mtime
            except OSError:
                continue
            if age < args.min_age_seconds:
                continue
            target = trash / p.name
            if target.exists():
                target = trash / f"{int(time.time())}_{p.name}"
            try:
                rp.replace(target)
                moved += 1
            except Exception as e:
                print("FAILED:", rp, e)
        print(f"Moved {moved} files to trash")
        return 0
    finally:
        session.close()


if __name__ == '__main__':
    raise SystemExit(main())
