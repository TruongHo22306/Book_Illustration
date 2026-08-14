from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4


DEFAULT_STORAGE_ROOT = "./storage"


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


def delete_book_text(relative_path: str) -> None:
    try:
        _resolve_relative_path(relative_path).unlink(missing_ok=True)
    except ValueError:
        return
