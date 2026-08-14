from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class UploadedBook:
    name: str
    uri: str


@dataclass(frozen=True)
class TextResult:
    text: str
    interaction_id: str


@dataclass(frozen=True)
class NamedPrompt:
    name: str
    prompt: str


@dataclass(frozen=True)
class PromptListResult:
    items: list[NamedPrompt]
    interaction_id: str


@dataclass(frozen=True)
class ImageResult:
    image_bytes: bytes
    interaction_id: str


class GenerationClient(Protocol):
    def upload_book(self, title: str, book_text: str) -> UploadedBook:
        ...

    def generate_style(self, book_uri: str, style_hint: str | None) -> TextResult:
        ...

    def generate_characters(
        self,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> PromptListResult:
        ...

    def generate_portrait(
        self,
        character_name: str,
        image_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        ...

    def generate_chapters(
        self,
        previous_interaction_id: str | None,
    ) -> PromptListResult:
        ...

    def generate_illustration(
        self,
        chapter_name: str,
        chapter_prompt: str,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        ...


_generation_client: GenerationClient | None = None


def get_generation_client() -> GenerationClient:
    global _generation_client
    if _generation_client is None:
        from app.fake_gemini import FakeGeminiClient

        _generation_client = FakeGeminiClient()
    return _generation_client


def set_generation_client(client: GenerationClient | None) -> None:
    global _generation_client
    _generation_client = client
