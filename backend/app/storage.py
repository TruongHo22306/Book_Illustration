from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4


DEFAULT_STORAGE_ROOT = "./storage"
IMAGE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
}
IMAGE_MEDIA_TYPES_BY_SUFFIX = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


def get_storage_root() -> Path:
    return Path(os.getenv("STORAGE_ROOT", DEFAULT_STORAGE_ROOT))


def _resolve_relative_path(relative_path: str) -> Path:
    path = Path(relative_path)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Invalid storage path")

    root = get_storage_root().resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Invalid storage path")

    return target


def write_book_text(user_id: int, book_text: str) -> str:
    relative_path = Path("books") / str(user_id) / f"{uuid4()}.txt"
    target = _resolve_relative_path(relative_path.as_posix())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(book_text, encoding="utf-8")
    return relative_path.as_posix()


def read_book_text(relative_path: str) -> str:
    return _resolve_relative_path(relative_path).read_text(encoding="utf-8")


def resolve_storage_path(relative_path: str) -> Path:
    return _resolve_relative_path(relative_path)


def read_storage_bytes(relative_path: str) -> bytes:
    return _resolve_relative_path(relative_path).read_bytes()


def delete_book_text(relative_path: str) -> None:
    try:
        _resolve_relative_path(relative_path).unlink(missing_ok=True)
    except ValueError:
        return


def write_generated_image(
    project_id: int,
    category: str,
    image_bytes: bytes,
    mime_type: str = "image/png",
) -> str:
    if category not in {"portraits", "illustrations"}:
        raise ValueError("Invalid image category")
    extension = IMAGE_EXTENSIONS.get(mime_type)
    if extension is None:
        raise ValueError("Invalid image MIME type")

    relative_path = Path("images") / str(project_id) / category / f"{uuid4()}{extension}"
    target = _resolve_relative_path(relative_path.as_posix())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(image_bytes)
    return relative_path.as_posix()


def media_type_for_storage_path(relative_path: str) -> str:
    suffix = Path(relative_path).suffix.lower()
    media_type = IMAGE_MEDIA_TYPES_BY_SUFFIX.get(suffix)
    if media_type is None:
        raise ValueError("Invalid image file type")
    return media_type


def delete_generated_file(relative_path: str | None) -> None:
    if not relative_path:
        return

    try:
        _resolve_relative_path(relative_path).unlink(missing_ok=True)
    except ValueError:
        return
