"""Тесты защищённого файлового хранилища медиа."""

from pathlib import Path

import pytest

from core.error_handling import ErrorCodes, MediaError
from media import storage
from media.storage import (
    delete_stored_file,
    infer_media_type,
    resolve_stored_path,
    sanitize_filename,
    save_upload,
    validate_image_magic_bytes,
    validate_media_type,
)


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAVEL_UPLOAD_DIR", str(tmp_path))
    return tmp_path


def test_save_upload_writes_unique_files(upload_dir):
    first = save_upload(b"jpeg-bytes-1", "photo.jpg")
    second = save_upload(b"jpeg-bytes-2", "photo.jpg")

    assert first.startswith("uploads/")
    assert second.startswith("uploads/")
    assert first != second
    assert Path(first).name.endswith("_photo.jpg")

    path1 = resolve_stored_path(first)
    path2 = resolve_stored_path(second)
    assert path1 is not None and path1.is_file()
    assert path2 is not None and path2.is_file()
    assert path1.parent == upload_dir.resolve()
    assert path1.read_bytes() == b"jpeg-bytes-1"
    assert path2.read_bytes() == b"jpeg-bytes-2"


def test_sanitize_filename_strips_directories_and_specials():
    assert sanitize_filename("../../evil.jpg") == "evil.jpg"
    assert sanitize_filename("..\\..\\evil.jpg") == "evil.jpg"
    assert sanitize_filename("dir/photo 1.jpg") == "photo 1.jpg"
    assert sanitize_filename("bad<>|name?.png") == "bad_name_.png"


@pytest.mark.parametrize("bad_name", ["", "   ", None, "..", "/", "///", "\x00"])
def test_sanitize_filename_rejects_invalid(bad_name):
    with pytest.raises(MediaError) as exc_info:
        sanitize_filename(bad_name)
    assert exc_info.value.code == ErrorCodes.INVALID_FORMAT


def test_save_upload_never_escapes_upload_dir(upload_dir):
    stored = save_upload(b"data", "../../evil.jpg")
    path = resolve_stored_path(stored)
    assert path is not None
    assert path.parent == upload_dir.resolve()
    assert ".." not in Path(stored).parts
    assert path.name.endswith("_evil.jpg")


def test_save_upload_rejects_empty_file(upload_dir):
    with pytest.raises(MediaError) as exc_info:
        save_upload(b"", "photo.jpg")
    assert exc_info.value.code == ErrorCodes.UPLOAD_FAILED


def test_save_upload_respects_size_limit(upload_dir, monkeypatch):
    monkeypatch.setenv("TRAVEL_MAX_UPLOAD_BYTES", "4")
    assert save_upload(b"1234", "ok.bin").startswith("uploads/")
    with pytest.raises(MediaError) as exc_info:
        save_upload(b"12345", "too_big.bin")
    assert exc_info.value.code == ErrorCodes.UPLOAD_FAILED
    assert exc_info.value.status == 400


def test_delete_stored_file(upload_dir):
    stored = save_upload(b"data", "photo.jpg")
    path = resolve_stored_path(stored)
    assert path is not None and path.exists()

    assert delete_stored_file(stored) is True
    assert not path.exists()
    assert delete_stored_file(stored) is False


def test_resolve_stored_path_blocks_traversal(upload_dir):
    assert resolve_stored_path("../../etc/passwd") is None
    assert resolve_stored_path("/etc/passwd") is None
    assert resolve_stored_path("") is None
    assert delete_stored_file("../../etc/passwd") is False


@pytest.mark.parametrize(
    "file_name,expected",
    [
        ("photo.jpg", "photo"),
        ("photo.JPEG", "photo"),
        ("clip.mp4", "video"),
        ("clip.MOV", "video"),
    ],
)
def test_infer_media_type_from_extension(file_name, expected):
    assert infer_media_type(file_name) == expected


def test_infer_media_type_prefers_content_type():
    assert infer_media_type("blob.bin", "image/png") == "photo"
    assert infer_media_type("blob.bin", "video/mp4") == "video"


def test_infer_media_type_rejects_unknown():
    with pytest.raises(MediaError) as exc_info:
        infer_media_type("notes.txt", "text/plain")
    assert exc_info.value.code == ErrorCodes.INVALID_FORMAT


def test_validate_media_type():
    assert validate_media_type("photo") == "photo"
    assert validate_media_type("video") == "video"
    assert validate_media_type("gopro") == "gopro"
    with pytest.raises(MediaError):
        validate_media_type("exe")


def test_validate_image_magic_bytes():
    # JPEG magic
    validate_image_magic_bytes(b"\xff\xd8\xff\xe0rest")
    # PNG magic
    validate_image_magic_bytes(b"\x89PNG\r\n\x1a\nrest")
    with pytest.raises(MediaError):
        validate_image_magic_bytes(b"notanimage")
