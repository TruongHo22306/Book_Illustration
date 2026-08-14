import pytest

from app.storage import (
    media_type_for_storage_path,
    read_book_text,
    write_book_text,
    write_generated_image,
)


def test_write_and_read_book_text_preserves_exact_utf8_content(
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    content = "  Exact UTF-8\nCafé\n"

    stored_path = write_book_text(user_id=42, book_text=content)

    assert stored_path.startswith("books/42/")
    assert stored_path.endswith(".txt")
    assert read_book_text(stored_path) == content


def test_read_book_text_rejects_path_traversal(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))

    with pytest.raises(ValueError, match="Invalid storage path"):
        read_book_text("../outside.txt")


def test_write_generated_image_uses_extension_for_mime_type(
    tmp_path,
    monkeypatch,
) -> None:
    storage_root = tmp_path / "storage"
    monkeypatch.setenv("STORAGE_ROOT", str(storage_root))

    jpeg_path = write_generated_image(
        project_id=1,
        category="portraits",
        image_bytes=b"\xff\xd8\xff\xe0jpeg",
        mime_type="image/jpeg",
    )
    png_path = write_generated_image(
        project_id=1,
        category="illustrations",
        image_bytes=b"\x89PNG\r\n\x1a\npng",
        mime_type="image/png",
    )

    assert jpeg_path.endswith(".jpg")
    assert png_path.endswith(".png")
    assert media_type_for_storage_path(jpeg_path) == "image/jpeg"
    assert media_type_for_storage_path(png_path) == "image/png"
    assert (storage_root / jpeg_path).read_bytes().startswith(b"\xff\xd8\xff")
    assert (storage_root / png_path).read_bytes().startswith(b"\x89PNG")
