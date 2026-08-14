from __future__ import annotations

import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.real_gemini import RealGeminiClient  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/smoke_gemini_text.py path/to/book.txt", file=sys.stderr)
        return 2

    book_path = Path(sys.argv[1])
    if not book_path.is_file():
        print(f"Book file does not exist: {book_path}", file=sys.stderr)
        return 2

    if not (os.getenv("GEMINI_API_KEY") or "").strip():
        print("GEMINI_API_KEY is required for the real Gemini text smoke.", file=sys.stderr)
        return 2

    client = RealGeminiClient()
    try:
        uploaded_book = client.upload_book(book_path)
        book_context = client.create_book_context(uploaded_book)
        style = client.generate_style(book_context.interaction_id, style_hint=None)
        characters = client.generate_characters(style.text, style.interaction_id)
        chapters = client.generate_chapters(characters.interaction_id)
    except Exception as exc:
        print(f"Real Gemini text smoke failed: {exc}", file=sys.stderr)
        return 1

    style_summary = style.text.replace("\n", " ")[:160]
    print(f"Uploaded file name: {uploaded_book.name}")
    print(f"Uploaded file URI present: {bool(uploaded_book.uri)}")
    print(f"Book context interaction id: {book_context.interaction_id}")
    print(f"Style interaction id: {style.interaction_id}")
    print(f"Style summary: {style_summary}")
    print(f"Character interaction id: {characters.interaction_id}")
    print(f"Structured character items: {len(characters.items)}")
    print(f"Chapter interaction id: {chapters.interaction_id}")
    print(f"Structured chapter items: {len(chapters.items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
