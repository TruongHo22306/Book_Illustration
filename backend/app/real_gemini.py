from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.generation import (
    GenerationConfigurationError,
    ImageResult,
    NamedPrompt,
    PromptListResult,
    TextResult,
    UploadedBook,
)


DEFAULT_TEXT_MODEL = "gemini-3.6-flash"
TEXT_MIME_TYPE = "text/plain"
JSON_RESPONSE_FORMAT = {
    "mime_type": "application/json",
    "schema": {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "prompt": {"type": "string"},
                    },
                    "required": ["name", "prompt"],
                },
            }
        },
        "required": ["items"],
    },
}


class RealGeminiGenerationError(RuntimeError):
    pass


class RealGeminiClient:
    def __init__(
        self,
        client: Any | None = None,
        text_model: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self.text_model = (text_model or os.getenv("GEMINI_TEXT_MODEL") or DEFAULT_TEXT_MODEL).strip()
        if not self.text_model:
            self.text_model = DEFAULT_TEXT_MODEL

    def upload_book(self, local_path: Path) -> UploadedBook:
        uploaded_file = self._sdk_client.files.upload(file=local_path)
        name = _required_text_attr(uploaded_file, "name", "uploaded file name")
        uri = _required_text_attr(uploaded_file, "uri", "uploaded file URI")
        mime_type = str(getattr(uploaded_file, "mime_type", "") or TEXT_MIME_TYPE)
        return UploadedBook(name=name, uri=uri, mime_type=mime_type)

    def create_book_context(
        self,
        uploaded_book: UploadedBook | None = None,
        *,
        name: str | None = None,
        uri: str | None = None,
        mime_type: str | None = None,
    ) -> TextResult:
        book = uploaded_book or UploadedBook(
            name=name or "",
            uri=uri or "",
            mime_type=mime_type or TEXT_MIME_TYPE,
        )
        if not book.uri:
            raise RealGeminiGenerationError("Uploaded book URI is required")

        interaction = self._sdk_client.interactions.create(
            model=self.text_model,
            input=[
                {
                    "type": "text",
                    "text": (
                        "This document is the book being illustrated. Use it as "
                        "the source context for later style, character, and "
                        "chapter illustration planning."
                    ),
                },
                {
                    "type": "document",
                    "uri": book.uri,
                    "mime_type": book.mime_type or TEXT_MIME_TYPE,
                },
            ],
        )
        return TextResult(
            text=_response_text(interaction, allow_empty=True),
            interaction_id=_response_interaction_id(interaction),
        )

    def generate_style(
        self,
        previous_interaction_id: str,
        style_hint: str | None,
    ) -> TextResult:
        prompt = (
            "Derive one concise illustration art style suitable for this book. "
            "Return only the final style description."
        )
        if style_hint:
            prompt += (
                f" Use this user style guidance while still grounding the final "
                f"style in the book: {style_hint}"
            )

        interaction = self._sdk_client.interactions.create(
            model=self.text_model,
            previous_interaction_id=previous_interaction_id,
            input=prompt,
        )
        text = _validated_text_response(interaction, "style")
        return TextResult(
            text=text,
            interaction_id=_response_interaction_id(interaction),
        )

    def generate_characters(
        self,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> PromptListResult:
        prompt = (
            "Identify the main adult characters only from the book. Return "
            "structured items with each character's name and a portrait prompt "
            "that will be useful for later image generation."
        )
        if art_style:
            prompt += f" Keep prompts consistent with this style: {art_style}"

        interaction = self._sdk_client.interactions.create(
            model=self.text_model,
            previous_interaction_id=previous_interaction_id,
            input=prompt,
            response_format=JSON_RESPONSE_FORMAT,
        )
        return PromptListResult(
            items=_validated_prompt_items(interaction, "character"),
            interaction_id=_response_interaction_id(interaction),
        )

    def generate_chapters(
        self,
        previous_interaction_id: str | None,
    ) -> PromptListResult:
        interaction = self._sdk_client.interactions.create(
            model=self.text_model,
            previous_interaction_id=previous_interaction_id,
            input=(
                "Identify illustration-worthy chapter or scene content from the "
                "book. Return structured items with a name and a detailed scene "
                "illustration prompt."
            ),
            response_format=JSON_RESPONSE_FORMAT,
        )
        return PromptListResult(
            items=_validated_prompt_items(interaction, "chapter"),
            interaction_id=_response_interaction_id(interaction),
        )

    def generate_portrait(
        self,
        character_name: str,
        image_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        raise RealGeminiGenerationError(
            "Real image generation is not implemented until Phase 2.7"
        )

    def generate_illustration(
        self,
        chapter_name: str,
        chapter_prompt: str,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        raise RealGeminiGenerationError(
            "Real image generation is not implemented until Phase 2.7"
        )

    @property
    def _sdk_client(self):
        if self._client is None:
            api_key = (self._api_key or os.getenv("GEMINI_API_KEY") or "").strip()
            if not api_key:
                raise GenerationConfigurationError(
                    "GEMINI_API_KEY is required when GENERATION_BACKEND=real"
                )
            from google import genai

            self._client = genai.Client(api_key=api_key)
        return self._client


def _validated_text_response(interaction: Any, label: str) -> str:
    text = _response_text(interaction, allow_empty=True).strip()
    if not text:
        raise RealGeminiGenerationError(f"Gemini returned an empty {label} response")
    return text


def _response_text(interaction: Any, allow_empty: bool) -> str:
    text = getattr(interaction, "output_text", None)
    if text is None:
        text = getattr(interaction, "text", None)
    if text is None:
        text = ""

    if not allow_empty and not str(text).strip():
        raise RealGeminiGenerationError("Gemini returned an empty text response")
    return str(text)


def _response_interaction_id(interaction: Any) -> str:
    return _required_text_attr(interaction, "id", "interaction id")


def _required_text_attr(source: Any, attr_name: str, label: str) -> str:
    value = getattr(source, attr_name, None)
    if not isinstance(value, str) or not value.strip():
        raise RealGeminiGenerationError(f"Gemini response missing {label}")
    return value


def _validated_prompt_items(interaction: Any, label: str) -> list[NamedPrompt]:
    text = _validated_text_response(interaction, label)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RealGeminiGenerationError(
            f"Gemini returned invalid structured {label} output"
        ) from exc

    raw_items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(raw_items, list) or not raw_items:
        raise RealGeminiGenerationError(
            f"Gemini returned no usable structured {label} items"
        )

    items: list[NamedPrompt] = []
    for raw_item in raw_items:
        if not isinstance(raw_item, dict):
            raise RealGeminiGenerationError(
                f"Gemini returned invalid structured {label} item"
            )
        name = str(raw_item.get("name", "")).strip()
        prompt = str(raw_item.get("prompt", "")).strip()
        if not name or not prompt:
            raise RealGeminiGenerationError(
                f"Gemini returned invalid structured {label} item"
            )
        items.append(NamedPrompt(name=name, prompt=prompt))

    return items
