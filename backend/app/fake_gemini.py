from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path

from app.generation import (
    ImageResult,
    InteractionResult,
    NamedPrompt,
    PromptListResult,
    TextResult,
    UploadedBook,
)


PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)


@dataclass(frozen=True)
class UploadBookCall:
    local_path: Path


@dataclass(frozen=True)
class CreateBookContextCall:
    uploaded_book: UploadedBook


@dataclass(frozen=True)
class GenerateStyleCall:
    previous_interaction_id: str
    style_hint: str | None


@dataclass(frozen=True)
class GenerateCharactersCall:
    art_style: str | None
    previous_interaction_id: str | None


@dataclass(frozen=True)
class GeneratePortraitCall:
    character_name: str
    image_prompt: str
    art_style: str | None
    previous_interaction_id: str | None


@dataclass(frozen=True)
class InitializeImageContextCall:
    art_style: str | None


@dataclass(frozen=True)
class GenerateChaptersCall:
    previous_interaction_id: str | None


@dataclass(frozen=True)
class PrepareChapterIllustrationContextCall:
    chapter_name: str
    chapter_prompt: str
    art_style: str | None
    previous_interaction_id: str | None


@dataclass(frozen=True)
class GenerateIllustrationCall:
    chapter_name: str
    chapter_prompt: str
    art_style: str | None
    previous_interaction_id: str | None


class FakeGeminiClient:
    def __init__(self) -> None:
        self.upload_book_calls: list[UploadBookCall] = []
        self.create_book_context_calls: list[CreateBookContextCall] = []
        self.generate_style_calls: list[GenerateStyleCall] = []
        self.generate_characters_calls: list[GenerateCharactersCall] = []
        self.generate_portrait_calls: list[GeneratePortraitCall] = []
        self.initialize_image_context_calls: list[InitializeImageContextCall] = []
        self.generate_chapters_calls: list[GenerateChaptersCall] = []
        self.prepare_chapter_illustration_context_calls: list[
            PrepareChapterIllustrationContextCall
        ] = []
        self.generate_illustration_calls: list[GenerateIllustrationCall] = []
        self._failures: dict[str, dict[int, str]] = {}

    def fail_on_call(
        self,
        method_name: str,
        call_number: int,
        message: str = "fake generation failed",
    ) -> None:
        self._failures.setdefault(method_name, {})[call_number] = message

    @property
    def upload_book_call_count(self) -> int:
        return len(self.upload_book_calls)

    @property
    def create_book_context_call_count(self) -> int:
        return len(self.create_book_context_calls)

    @property
    def generate_style_call_count(self) -> int:
        return len(self.generate_style_calls)

    @property
    def generate_characters_call_count(self) -> int:
        return len(self.generate_characters_calls)

    @property
    def generate_portrait_call_count(self) -> int:
        return len(self.generate_portrait_calls)

    @property
    def initialize_image_context_call_count(self) -> int:
        return len(self.initialize_image_context_calls)

    @property
    def generate_chapters_call_count(self) -> int:
        return len(self.generate_chapters_calls)

    @property
    def prepare_chapter_illustration_context_call_count(self) -> int:
        return len(self.prepare_chapter_illustration_context_calls)

    @property
    def generate_illustration_call_count(self) -> int:
        return len(self.generate_illustration_calls)

    @property
    def total_generation_calls(self) -> int:
        return (
            self.upload_book_call_count
            + self.create_book_context_call_count
            + self.generate_style_call_count
            + self.generate_characters_call_count
            + self.generate_portrait_call_count
            + self.initialize_image_context_call_count
            + self.generate_chapters_call_count
            + self.prepare_chapter_illustration_context_call_count
            + self.generate_illustration_call_count
        )

    def portrait_call_count_for(self, character_name: str) -> int:
        return sum(
            1
            for call in self.generate_portrait_calls
            if call.character_name == character_name
        )

    def upload_book(self, local_path: Path) -> UploadedBook:
        self.upload_book_calls.append(UploadBookCall(local_path=local_path))
        call_number = self.upload_book_call_count
        self._maybe_fail("upload_book", call_number)
        return UploadedBook(
            name=f"fake-book-{call_number}",
            uri=f"fake://books/{call_number}",
        )

    def create_book_context(self, uploaded_book: UploadedBook) -> TextResult:
        self.create_book_context_calls.append(
            CreateBookContextCall(uploaded_book=uploaded_book)
        )
        call_number = self.create_book_context_call_count
        self._maybe_fail("create_book_context", call_number)
        return TextResult(
            text="Fake book context established",
            interaction_id=f"text-book-context-{call_number}",
        )

    def generate_style(
        self,
        previous_interaction_id: str,
        style_hint: str | None,
    ) -> TextResult:
        self.generate_style_calls.append(
            GenerateStyleCall(
                previous_interaction_id=previous_interaction_id,
                style_hint=style_hint,
            )
        )
        call_number = self.generate_style_call_count
        self._maybe_fail("generate_style", call_number)

        style = "Whimsical storybook watercolor with soft natural lighting"
        if style_hint:
            style = f"{style}; {style_hint}"
        return TextResult(text=style, interaction_id=f"text-style-{call_number}")

    def generate_characters(
        self,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> PromptListResult:
        self.generate_characters_calls.append(
            GenerateCharactersCall(
                art_style=art_style,
                previous_interaction_id=previous_interaction_id,
            )
        )
        call_number = self.generate_characters_call_count
        self._maybe_fail("generate_characters", call_number)
        return PromptListResult(
            items=[
                NamedPrompt(name="Mole", prompt="Adult Mole in a neat waistcoat"),
                NamedPrompt(name="Rat", prompt="Adult Rat rowing a small boat"),
                NamedPrompt(name="Toad", prompt="Adult Toad in a driving coat"),
            ],
            interaction_id=f"text-characters-{call_number}",
        )

    def generate_portrait(
        self,
        character_name: str,
        image_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        self.generate_portrait_calls.append(
            GeneratePortraitCall(
                character_name=character_name,
                image_prompt=image_prompt,
                art_style=art_style,
                previous_interaction_id=previous_interaction_id,
            )
        )
        call_number = self.generate_portrait_call_count
        self._maybe_fail("generate_portrait", call_number)
        return ImageResult(
            image_bytes=PNG_BYTES,
            interaction_id=f"image-portrait-{call_number}",
        )

    def initialize_image_context(
        self,
        art_style: str | None,
    ) -> InteractionResult:
        self.initialize_image_context_calls.append(
            InitializeImageContextCall(art_style=art_style)
        )
        call_number = self.initialize_image_context_call_count
        self._maybe_fail("initialize_image_context", call_number)
        return InteractionResult(interaction_id=f"image-style-seed-{call_number}")

    def generate_chapters(
        self,
        previous_interaction_id: str | None,
    ) -> PromptListResult:
        self.generate_chapters_calls.append(
            GenerateChaptersCall(previous_interaction_id=previous_interaction_id)
        )
        call_number = self.generate_chapters_call_count
        self._maybe_fail("generate_chapters", call_number)
        return PromptListResult(
            items=[
                NamedPrompt(
                    name="Riverbank Morning",
                    prompt="A gentle riverbank morning with Mole and Rat",
                ),
                NamedPrompt(
                    name="Wild Wood",
                    prompt="A moonlit path through the wild wood",
                ),
            ],
            interaction_id=f"text-chapters-{call_number}",
        )

    def prepare_chapter_illustration_context(
        self,
        chapter_name: str,
        chapter_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> InteractionResult:
        self.prepare_chapter_illustration_context_calls.append(
            PrepareChapterIllustrationContextCall(
                chapter_name=chapter_name,
                chapter_prompt=chapter_prompt,
                art_style=art_style,
                previous_interaction_id=previous_interaction_id,
            )
        )
        call_number = self.prepare_chapter_illustration_context_call_count
        self._maybe_fail("prepare_chapter_illustration_context", call_number)
        return InteractionResult(
            interaction_id=f"image-chapter-transition-{call_number}"
        )

    def generate_illustration(
        self,
        chapter_name: str,
        chapter_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        self.generate_illustration_calls.append(
            GenerateIllustrationCall(
                chapter_name=chapter_name,
                chapter_prompt=chapter_prompt,
                art_style=art_style,
                previous_interaction_id=previous_interaction_id,
            )
        )
        call_number = self.generate_illustration_call_count
        self._maybe_fail("generate_illustration", call_number)
        return ImageResult(
            image_bytes=PNG_BYTES,
            interaction_id=f"image-illustration-{call_number}",
        )

    def _maybe_fail(self, method_name: str, call_number: int) -> None:
        failure = self._failures.get(method_name, {}).pop(call_number, None)
        if failure is not None:
            raise RuntimeError(failure)
