from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class UploadedBook:
    name: str
    uri: str
    mime_type: str = "text/plain"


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
    mime_type: str = "image/png"


@dataclass(frozen=True)
class InteractionResult:
    interaction_id: str


class GenerationClient(Protocol):
    def upload_book(self, local_path: Path) -> UploadedBook:
        ...

    def create_book_context(self, uploaded_book: UploadedBook) -> TextResult:
        ...

    def generate_style(
        self,
        previous_interaction_id: str,
        style_hint: str | None,
    ) -> TextResult:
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

    def initialize_image_context(
        self,
        art_style: str | None,
    ) -> InteractionResult:
        ...

    def generate_chapters(
        self,
        previous_interaction_id: str | None,
    ) -> PromptListResult:
        ...

    def prepare_chapter_illustration_context(
        self,
        chapter_name: str,
        chapter_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> InteractionResult:
        ...

    def generate_illustration(
        self,
        chapter_name: str,
        chapter_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        ...


class GenerationConfigurationError(RuntimeError):
    pass


_generation_client: GenerationClient | None = None


def get_generation_client() -> GenerationClient:
    global _generation_client
    if _generation_client is None:
        generation_backend = os.getenv("GENERATION_BACKEND", "real").strip().lower()
        if generation_backend == "fake":
            from app.fake_gemini import FakeGeminiClient

            _generation_client = FakeGeminiClient()
        elif generation_backend == "real":
            from app.real_gemini import RealGeminiClient

            _generation_client = RealGeminiClient()
        else:
            raise GenerationConfigurationError(
                "GENERATION_BACKEND must be one of: real, fake"
            )
    return _generation_client


def set_generation_client(client: GenerationClient | None) -> None:
    global _generation_client
    _generation_client = client
