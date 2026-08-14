import pytest

from app.storage import read_book_text, write_book_text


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
