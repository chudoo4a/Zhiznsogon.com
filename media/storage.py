"""Secure local file storage for uploaded media.

Design:
- Upload directory comes from ``TRAVEL_UPLOAD_DIR`` (default: ``uploads/``
  in the project root) and is created on demand.
- Uploaded names are sanitised (no path components, no traversal) and
  prefixed with a random token so equal names do not overwrite each other.
- ``file_path`` stored in the DB is relative (``uploads/<stored-name>``)
  and resolved back to the upload directory by ``resolve_stored_path``.
- Size limit comes from ``TRAVEL_MAX_UPLOAD_BYTES`` (default 25 MiB).
"""

from __future__ import annotations

import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Optional

from core.error_handling import ErrorCodes, MediaError

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_STORAGE_PREFIX = "uploads"
_TRASH_PREFIX = "uploads/trash"
DEFAULT_MAX_UPLOAD_BYTES = 25 * 1024 * 1024

_ALLOWED_MEDIA_TYPES = {"photo", "video", "gopro"}
_PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".heif", ".tiff"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".3gp"}


def get_upload_dir() -> Path:
    """Return the configured upload directory (created lazily on save)."""
    raw = os.getenv("TRAVEL_UPLOAD_DIR")
    if raw:
        return Path(raw).expanduser().resolve()
    return _PROJECT_ROOT / _STORAGE_PREFIX


def get_max_upload_bytes() -> int:
    raw = os.getenv("TRAVEL_MAX_UPLOAD_BYTES")
    if raw:
        try:
            value = int(raw)
            if value > 0:
                return value
        except ValueError:
            pass
    return DEFAULT_MAX_UPLOAD_BYTES


def sanitize_filename(file_name: Optional[str]) -> str:
    """Strip directories and unsafe characters from an uploaded name."""
    if not file_name:
        raise MediaError(ErrorCodes.INVALID_FORMAT, "Имя файла не указано")
    base = Path(str(file_name).replace("\\", "/")).name.strip()
    base = base.replace("\x00", "")
    if not base or base in (".", ".."):
        raise MediaError(ErrorCodes.INVALID_FORMAT, "Некорректное имя файла")
    base = re.sub(r"[^\w.\- ]+", "_", base, flags=re.UNICODE)
    base = base.strip(" .")
    if not base:
        raise MediaError(ErrorCodes.INVALID_FORMAT, "Некорректное имя файла")
    if len(base) > 120:
        suffix = Path(base).suffix[:16]
        base = base[: 120 - len(suffix)] + suffix
    return base


def infer_media_type(file_name: Optional[str], content_type: Optional[str] = None) -> str:
    """Infer ``photo``/``video`` from MIME type or file extension."""
    if content_type:
        ctype = content_type.lower()
        if ctype.startswith("image/"):
            return "photo"
        if ctype.startswith("video/"):
            return "video"
    suffix = Path(str(file_name or "")).suffix.lower()
    if suffix in _PHOTO_EXTENSIONS:
        return "photo"
    if suffix in _VIDEO_EXTENSIONS:
        return "video"
    raise MediaError(
        ErrorCodes.INVALID_FORMAT,
        "Неподдерживаемый тип файла: ожидается фото или видео",
        metadata={"file_name": file_name, "content_type": content_type},
    )


def validate_media_type(media_type: str) -> str:
    if media_type not in _ALLOWED_MEDIA_TYPES:
        raise MediaError(
            ErrorCodes.INVALID_FORMAT,
            f"Недопустимый media_type: {media_type!r}",
            metadata={"media_type": media_type},
        )
    return media_type


def validate_file_bytes(file_bytes: bytes) -> None:
    if not file_bytes:
        raise MediaError(ErrorCodes.UPLOAD_FAILED, "Пустой файл")
    limit = get_max_upload_bytes()
    if len(file_bytes) > limit:
        raise MediaError(
            ErrorCodes.UPLOAD_FAILED,
            f"Файл слишком большой (максимум {limit} байт)",
            metadata={"size": len(file_bytes), "limit": limit},
        )


def validate_image_magic_bytes(file_bytes: bytes) -> None:
    """Basic magic bytes check for common image formats (JPEG, PNG, GIF, WebP)."""
    if not file_bytes:
        raise MediaError(ErrorCodes.INVALID_FORMAT, "Файл слишком мал для изображения")
    # JPEG
    if len(file_bytes) >= 3 and file_bytes[:3] == b"\xff\xd8\xff":
        return
    # PNG
    if len(file_bytes) >= 8 and file_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return
    # GIF
    if len(file_bytes) >= 6 and file_bytes[:6] in (b"GIF87a", b"GIF89a"):
        return
    # WebP: RIFF....WEBP
    if len(file_bytes) >= 12 and file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP":
        return
    raise MediaError(ErrorCodes.INVALID_FORMAT, "Файл не является поддерживаемым изображением (JPEG/PNG/GIF/WebP)")


def save_upload(file_bytes: bytes, file_name: str, subdir: Optional[str] = None) -> str:
    """Save bytes to the upload directory and return the stored relative path."""
    validate_file_bytes(file_bytes)
    safe_name = sanitize_filename(file_name)
    unique_name = f"{uuid.uuid4().hex[:12]}_{safe_name}"

    directory = get_upload_dir()
    if subdir:
        parts = [p for p in Path(subdir).parts if p not in ("", ".")]
        if any(p == ".." for p in parts):
            raise MediaError(ErrorCodes.STORAGE_FAILED, "Некорректная директория хранения")
        directory = directory.joinpath(*parts)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / unique_name
        with open(target, "xb") as handle:
            handle.write(file_bytes)
    except FileExistsError:
        raise MediaError(ErrorCodes.STORAGE_FAILED, "Не удалось сохранить файл: имя уже занято")
    except OSError as exc:
        raise MediaError(ErrorCodes.STORAGE_FAILED, f"Не удалось сохранить файл: {exc}")

    relative = Path(_STORAGE_PREFIX)
    if subdir:
        relative = relative.joinpath(*[p for p in Path(subdir).parts if p not in ("", ".")])
    relative = relative / unique_name
    return relative.as_posix()


def resolve_stored_path(file_path: str) -> Optional[Path]:
    """Map a stored ``uploads/...`` path back to a file inside the upload dir."""
    if not file_path:
        return None
    raw = str(file_path).replace("\\", "/")
    prefixes = (f"{_STORAGE_PREFIX}/", f"/{_STORAGE_PREFIX}/")
    for prefix in prefixes:
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
            break
    else:
        if raw.startswith("/"):
            return None
    candidate = (get_upload_dir() / raw).resolve()
    upload_dir = get_upload_dir().resolve()
    try:
        candidate.relative_to(upload_dir)
    except ValueError:
        return None
    return candidate


def delete_stored_file(file_path: str) -> bool:
    """Delete a stored upload if it exists inside the upload directory."""
    path = resolve_stored_path(file_path)
    if path is None or not path.is_file():
        return False
    try:
        path.unlink()
        return True
    except OSError:
        return False


def move_to_trash(file_path: str) -> bool:
    """Move a stored upload into uploads/trash (keeps file, not deleted)."""
    path = resolve_stored_path(file_path)
    if path is None or not path.is_file():
        return False
    try:
        trash_dir = get_upload_dir() / "trash"
        trash_dir.mkdir(parents=True, exist_ok=True)
        dest = trash_dir / path.name
        if dest.exists():
            dest = trash_dir / f"{uuid.uuid4().hex[:8]}_{path.name}"
        shutil.move(str(path), str(dest))
        return True
    except OSError:
        return False

class StorageBackend:
    """Minimal storage interface (Stage 2)."""

    def save(self, file_bytes: bytes, file_name: str, subdir: Optional[str] = None) -> str:
        raise NotImplementedError

    def resolve(self, file_path: str) -> Optional[Path]:
        raise NotImplementedError

    def delete(self, file_path: str) -> bool:
        raise NotImplementedError


class LocalStorage(StorageBackend):
    def save(self, file_bytes: bytes, file_name: str, subdir: Optional[str] = None) -> str:
        return save_upload(file_bytes, file_name, subdir=subdir)

    def resolve(self, file_path: str) -> Optional[Path]:
        return resolve_stored_path(file_path)

    def delete(self, file_path: str) -> bool:
        return delete_stored_file(file_path)


default_storage = LocalStorage()
