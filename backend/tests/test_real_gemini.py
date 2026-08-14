from __future__ import annotations

import base64
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.fake_gemini import FakeGeminiClient
from app.generation import (
    GenerationConfigurationError,
    get_generation_client,
    set_generation_client,
)
from app.real_gemini import RealGeminiClient, RealGeminiGenerationError


JPEG_BYTES = b"\xff\xd8\xff\xe0test jpeg bytes"


class StubFiles:
    def __init__(self) -> None:
        self.upload_calls: list[dict] = []

    def upload(self, **kwargs):
        self.upload_calls.append(kwargs)
        return SimpleNamespace(
            name="files/book-1",
            uri="https://generativelanguage.googleapis.com/v1beta/files/book-1",
            mime_type="text/plain",
        )


class StubInteractions:
    def __init__(self) -> None:
        self.create_calls: list[dict] = []
        self.responses: list[SimpleNamespace | Exception] = []

    def create(self, **kwargs):
        self.create_calls.append(kwargs)
        if not self.responses:
            raise AssertionError("No stub interaction response configured")

        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class StubGoogleClient:
    def __init__(self) -> None:
        self.files = StubFiles()
        self.interactions = StubInteractions()


def response(interaction_id: str, output_text: str) -> SimpleNamespace:
    return SimpleNamespace(id=interaction_id, output_text=output_text)


def image_response(interaction_id: str, image_data: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=interaction_id,
        output_image=SimpleNamespace(data=image_data),
    )


def encoded_jpeg() -> str:
    return base64.b64encode(JPEG_BYTES).decode("ascii")


@pytest.fixture(autouse=True)
def reset_generation_provider():
    set_generation_client(None)
    try:
        yield
    finally:
        set_generation_client(None)


def test_provider_selection_uses_fake_real_and_rejects_unknown(monkeypatch) -> None:
    monkeypatch.setenv("GENERATION_BACKEND", "fake")
    assert isinstance(get_generation_client(), FakeGeminiClient)

    set_generation_client(None)
    monkeypatch.setenv("GENERATION_BACKEND", "real")
    assert isinstance(get_generation_client(), RealGeminiClient)

    set_generation_client(None)
    monkeypatch.setenv("GENERATION_BACKEND", "typo")
    with pytest.raises(GenerationConfigurationError, match="GENERATION_BACKEND"):
        get_generation_client()


def test_missing_real_gemini_api_key_fails_when_client_is_needed(
    monkeypatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("GENERATION_BACKEND", "real")
    monkeypatch.setenv("GEMINI_API_KEY", " ")
    client = RealGeminiClient(text_model="test-model")

    with pytest.raises(GenerationConfigurationError, match="GEMINI_API_KEY"):
        client.upload_book(tmp_path / "book.txt")


def test_upload_book_calls_files_api_and_maps_file_result(tmp_path: Path) -> None:
    sdk = StubGoogleClient()
    local_book = tmp_path / "book.txt"
    local_book.write_text("Book text", encoding="utf-8")
    client = RealGeminiClient(client=sdk, text_model="test-model")

    result = client.upload_book(local_book)

    assert sdk.files.upload_calls == [{"file": local_book}]
    assert result.name == "files/book-1"
    assert result.uri == "https://generativelanguage.googleapis.com/v1beta/files/book-1"
    assert result.mime_type == "text/plain"


def test_book_context_interaction_uses_document_uri_and_no_previous_id() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(response("book-context-1", "Book context established"))
    client = RealGeminiClient(client=sdk, text_model="test-model")

    result = client.create_book_context(
        name="files/book-1",
        uri="gemini://book",
        mime_type="text/plain",
    )

    call = sdk.interactions.create_calls[0]
    assert call["model"] == "test-model"
    assert "previous_interaction_id" not in call
    assert {"type": "document", "uri": "gemini://book", "mime_type": "text/plain"} in call["input"]
    assert any(part["type"] == "text" and "book being illustrated" in part["text"].lower() for part in call["input"])
    assert result.interaction_id == "book-context-1"


def test_style_uses_previous_id_hint_and_maps_output() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(response("style-1", "  Ink watercolor style  "))
    client = RealGeminiClient(client=sdk, text_model="test-model")

    result = client.generate_style(
        previous_interaction_id="book-context-1",
        style_hint="watercolor",
    )

    call = sdk.interactions.create_calls[0]
    assert call["model"] == "test-model"
    assert call["previous_interaction_id"] == "book-context-1"
    assert "watercolor" in call["input"]
    assert result.text == "Ink watercolor style"
    assert result.interaction_id == "style-1"


def test_empty_style_output_is_rejected() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(response("style-empty", "  "))
    client = RealGeminiClient(client=sdk, text_model="test-model")

    with pytest.raises(RealGeminiGenerationError, match="style"):
        client.generate_style("book-context-1", None)


def test_characters_request_and_structured_output_validation() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(
        response(
            "characters-1",
            '{"items":[{"name":"Mole","prompt":"Adult Mole portrait prompt"}]}',
        )
    )
    client = RealGeminiClient(client=sdk, text_model="test-model")

    result = client.generate_characters("storybook style", "style-1")

    call = sdk.interactions.create_calls[0]
    assert call["model"] == "test-model"
    assert call["previous_interaction_id"] == "style-1"
    assert "adult" in call["input"].lower()
    assert "main" in call["input"].lower()
    assert call["response_format"]["mime_type"] == "application/json"
    assert "schema" in call["response_format"]
    assert result.interaction_id == "characters-1"
    assert result.items[0].name == "Mole"
    assert result.items[0].prompt == "Adult Mole portrait prompt"


@pytest.mark.parametrize(
    "output_text",
    [
        "not json",
        '{"items":[]}',
        '{"items":[{"name":"","prompt":"prompt"}]}',
        '{"items":[{"name":"Mole","prompt":""}]}',
    ],
)
def test_invalid_character_structured_output_is_rejected(output_text: str) -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(response("characters-bad", output_text))
    client = RealGeminiClient(client=sdk, text_model="test-model")

    with pytest.raises(RealGeminiGenerationError, match="character"):
        client.generate_characters("style", "style-1")


def test_chapters_request_and_structured_output_validation() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(
        response(
            "chapters-1",
            '{"items":[{"name":"Riverbank","prompt":"Illustrate the riverbank"}]}',
        )
    )
    client = RealGeminiClient(client=sdk, text_model="test-model")

    result = client.generate_chapters("characters-1")

    call = sdk.interactions.create_calls[0]
    assert call["model"] == "test-model"
    assert call["previous_interaction_id"] == "characters-1"
    assert call["response_format"]["mime_type"] == "application/json"
    assert "schema" in call["response_format"]
    assert result.interaction_id == "chapters-1"
    assert result.items[0].name == "Riverbank"
    assert result.items[0].prompt == "Illustrate the riverbank"


@pytest.mark.parametrize(
    "output_text",
    [
        "not json",
        '{"items":[]}',
        '{"items":[{"name":"","prompt":"prompt"}]}',
        '{"items":[{"name":"Chapter","prompt":""}]}',
    ],
)
def test_invalid_chapter_structured_output_is_rejected(output_text: str) -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(response("chapters-bad", output_text))
    client = RealGeminiClient(client=sdk, text_model="test-model")

    with pytest.raises(RealGeminiGenerationError, match="chapter"):
        client.generate_chapters("characters-1")


def test_real_portrait_uses_image_model_prompt_config_and_decodes_output() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(image_response("image-portrait-1", encoded_jpeg()))
    client = RealGeminiClient(
        client=sdk,
        text_model="test-text-model",
        image_model="test-image-model",
    )

    result = client.generate_portrait(
        character_name="Mole",
        image_prompt="Adult Mole in a neat waistcoat",
        art_style="storybook watercolor",
        previous_interaction_id=None,
    )

    call = sdk.interactions.create_calls[0]
    prompt = str(call["input"]).lower()
    system_instruction = call["system_instruction"].lower()
    response_format = call["response_format"]

    assert call["model"] == "test-image-model"
    assert "previous_interaction_id" not in call
    assert "mole" in prompt
    assert "neat waistcoat" in prompt
    assert "storybook watercolor" in prompt
    assert "character portrait" in prompt
    assert "consistent" in system_instruction
    assert "title" in system_instruction
    assert "caption" in system_instruction
    assert "border" in system_instruction
    assert response_format["type"] == "image"
    assert response_format["mime_type"] == "image/jpeg"
    assert response_format["image_size"] == "1K"
    assert response_format["image_size"] not in {"2K", "4K"}
    assert result.image_bytes == JPEG_BYTES
    assert result.mime_type == "image/jpeg"
    assert result.interaction_id == "image-portrait-1"


def test_image_context_seed_uses_image_model_style_and_shared_instructions() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(response("image-seed-1", "context ready"))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    result = client.initialize_image_context("storybook watercolor")

    call = sdk.interactions.create_calls[0]
    prompt = call["input"].lower()
    assert call["model"] == "test-image"
    assert "previous_interaction_id" not in call
    assert "response_format" not in call
    assert "storybook watercolor" in prompt
    assert "shared image instructions" in prompt
    assert "consistent character appearance" in prompt
    assert "title" in prompt
    assert call["system_instruction"]
    assert result.interaction_id == "image-seed-1"


def test_subsequent_portrait_forwards_previous_image_interaction() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(image_response("image-portrait-2", encoded_jpeg()))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    result = client.generate_portrait(
        character_name="Rat",
        image_prompt="Adult Rat rowing a small boat",
        art_style="storybook watercolor",
        previous_interaction_id="image-portrait-1",
    )

    call = sdk.interactions.create_calls[0]
    assert call["previous_interaction_id"] == "image-portrait-1"
    assert result.interaction_id == "image-portrait-2"


def test_chapter_transition_uses_previous_cursor_and_consistency_instruction() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(response("image-transition-1", "ready"))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    result = client.prepare_chapter_illustration_context(
        chapter_name="Riverbank Morning",
        chapter_prompt="Mole and Rat beside a quiet river",
        art_style="storybook watercolor",
        previous_interaction_id="image-portrait-2",
    )

    call = sdk.interactions.create_calls[0]
    prompt = call["input"].lower()
    assert call["model"] == "test-image"
    assert call["previous_interaction_id"] == "image-portrait-2"
    assert "response_format" not in call
    assert "chapter illustration phase" in prompt
    assert "previously generated character illustrations" in prompt
    assert "preserve character consistency" in prompt
    assert "riverbank morning" in prompt
    assert "storybook watercolor" in prompt
    assert call["system_instruction"]
    assert result.interaction_id == "image-transition-1"


def test_illustration_uses_chapter_style_previous_and_consistency_prompt() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(image_response("image-illustration-1", encoded_jpeg()))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    result = client.generate_illustration(
        chapter_name="Riverbank Morning",
        chapter_prompt="Mole and Rat beside a quiet river",
        art_style="storybook watercolor",
        previous_interaction_id="image-portrait-2",
    )

    call = sdk.interactions.create_calls[0]
    prompt = str(call["input"]).lower()

    assert call["model"] == "test-image"
    assert call["previous_interaction_id"] == "image-portrait-2"
    assert "riverbank morning" in prompt
    assert "mole and rat" in prompt
    assert "storybook watercolor" in prompt
    assert "character" in prompt
    assert "consistency" in prompt
    assert call["response_format"]["mime_type"] == "image/jpeg"
    assert call["response_format"]["image_size"] == "1K"
    assert result.image_bytes == JPEG_BYTES
    assert result.mime_type == "image/jpeg"
    assert result.interaction_id == "image-illustration-1"


def test_illustration_without_prior_image_cursor_still_uses_style() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(image_response("image-illustration-1", encoded_jpeg()))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    client.generate_illustration(
        chapter_name="Riverbank Morning",
        chapter_prompt="Mole and Rat beside a quiet river",
        art_style="storybook watercolor",
        previous_interaction_id=None,
    )

    call = sdk.interactions.create_calls[0]
    prompt = str(call["input"]).lower()
    assert "previous_interaction_id" not in call
    assert "storybook watercolor" in prompt


def test_image_system_instruction_is_sent_on_each_image_interaction() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.extend(
        [
            response("image-seed-1", "context ready"),
            image_response("image-portrait-1", encoded_jpeg()),
            response("image-transition-1", "transition ready"),
            image_response("image-illustration-1", encoded_jpeg()),
        ]
    )
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    client.initialize_image_context("style")
    client.generate_portrait("Mole", "portrait prompt", "style", None)
    client.prepare_chapter_illustration_context(
        "Chapter",
        "scene prompt",
        "style",
        "image-portrait-1",
    )
    client.generate_illustration("Chapter", "scene prompt", "style", "image-transition-1")

    first_instruction = sdk.interactions.create_calls[0]["system_instruction"]
    assert all(
        call["system_instruction"] == first_instruction
        for call in sdk.interactions.create_calls
    )
    assert "consistent character appearance" in first_instruction.lower()


def test_image_methods_never_call_fake_client() -> None:
    sdk = StubGoogleClient()
    fake = FakeGeminiClient()
    sdk.interactions.responses.append(image_response("image-portrait-1", encoded_jpeg()))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    client.generate_portrait("Mole", "portrait prompt", "style", None)

    assert fake.generate_portrait_call_count == 0
    assert len(sdk.interactions.create_calls) == 1


def test_missing_image_output_is_rejected() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(SimpleNamespace(id="image-missing"))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    with pytest.raises(RealGeminiGenerationError, match="image output"):
        client.generate_portrait("Mole", "portrait prompt", "style", None)


def test_invalid_image_data_is_rejected() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(image_response("image-invalid", "not valid base64"))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    with pytest.raises(RealGeminiGenerationError, match="image data"):
        client.generate_portrait("Mole", "portrait prompt", "style", None)


def test_decodable_non_jpeg_image_data_is_rejected() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(
        image_response(
            "image-invalid",
            base64.b64encode(b"\x89PNG\r\n\x1a\nnot jpeg").decode("ascii"),
        )
    )
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    with pytest.raises(RealGeminiGenerationError, match="JPEG"):
        client.generate_portrait("Mole", "portrait prompt", "style", None)


def test_image_sdk_errors_are_not_retried_by_application() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(RuntimeError("quota exhausted"))
    client = RealGeminiClient(client=sdk, text_model="test-text", image_model="test-image")

    with pytest.raises(RuntimeError, match="quota exhausted"):
        client.generate_portrait("Mole", "portrait prompt", "style", None)

    assert len(sdk.interactions.create_calls) == 1


def test_sdk_errors_are_not_retried_by_application() -> None:
    sdk = StubGoogleClient()
    sdk.interactions.responses.append(RuntimeError("quota exhausted"))
    client = RealGeminiClient(client=sdk, text_model="test-model")

    with pytest.raises(RuntimeError, match="quota exhausted"):
        client.generate_style("book-context-1", None)

    assert len(sdk.interactions.create_calls) == 1
