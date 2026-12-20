#!/usr/bin/env python3
"""Dry-run cleanup for orphan upload files.

Usage:
  python scripts/cleanup_orphan_uploads.py          # dry-run
  python scripts/cleanup_orphan_uploads.py --apply  # move orphans to trash
"""
from __future__ import annotations

import argparse
from pathlib import Path

from core.database import init_db, SessionLocal, MediaModel, UserModel
from media.storage import get_upload_dir, move_to_trash


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Move orphan files to trash")
    args = parser.parse_args()

    init_db()
    session = SessionLocal()
    upload_dir = get_upload_dir()
    referenced = set()
    for (p,) in session.query(MediaModel.file_path).all():
        if p:
            referenced.add(str(Path(p)).replace('\\','/'))
    for (p,) in session.query(UserModel.avatar_path).filter(UserModel.avatar_path.isnot(None)).all():
        if p:
            referenced.add(str(Path(p)).replace('\\','/'))

    orphans = []
    for path in upload_dir.rglob('*'):
        if not path.is_file():
            continue
        # skip trash
        if 'trash' in path.parts:
            continue
        rel = str(path.relative_to(upload_dir.parent)).replace('\\','/') if upload_dir.parent in path.parents else str(path)
        # also compare by absolute/relative stored forms
        if rel not in referenced and str(path) not in referenced and path.name not in {Path(x).name for x in referenced}:
            # conservative: only mark as orphan when exact stored path not referenced
            if not any(str(path).endswith(str(ref).lstrip('./')) or str(ref).endswith(path.name) and str(ref) in str(path) for ref in referenced):
                orphans.append(path)

    print(f"Found {len(orphans)} candidate orphan files")
    for p in orphans[:200]:
        print("ORPHAN:", p)
    if args.apply:
        moved = 0
        for p in orphans:
            try:
                # move_to_trash expects stored path; use absolute move manually
                trash = upload_dir / 'trash'
                trash.mkdir(parents=True, exist_ok=True)
                target = trash / p.name
                p.rename(target)
                moved += 1
            except Exception as e:
                print("FAILED:", p, e)
        print(f"Moved {moved} files to trash")
        session.close()
        return 0
    else:
        print("Dry-run only. Re-run with --apply to move candidates to uploads/trash.")
    session.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
