from __future__ import annotations

import sys
from pathlib import Path

from app.generation import ImageResult, InteractionResult


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import smoke_gemini_image  # noqa: E402


JPEG_BYTES = b"\xff\xd8\xff\xe0test jpeg bytes"


def test_image_smoke_dry_run_does_not_instantiate_client(
    capsys,
    monkeypatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def fail_if_called():
        raise AssertionError("client factory should not be called")

    exit_code = smoke_gemini_image.main([], client_factory=fail_if_called)

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Gemini image model:" in captured.out
    assert "Planned Gemini image-model interactions: 4" in captured.out
    assert "Planned generated-image outputs: 2" in captured.out
    assert "No API request was made." in captured.out


def test_image_smoke_live_missing_api_key_fails_before_client_request(
    capsys,
    monkeypatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def fail_if_called():
        raise AssertionError("client factory should not be called")

    exit_code = smoke_gemini_image.main(["--live"], client_factory=fail_if_called)

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "GEMINI_API_KEY is required" in captured.err


def test_image_smoke_live_uses_expected_operation_order(
    tmp_path,
    capsys,
    monkeypatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    client = RecordingImageClient()

    exit_code = smoke_gemini_image.main(
        ["--live"],
        client_factory=lambda: client,
        output_dir=tmp_path,
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert client.calls == [
        ("seed", None),
        ("portrait", "I0"),
        ("transition", "I1"),
        ("illustration", "I2"),
    ]
    assert (tmp_path / "portrait.jpg").read_bytes() == JPEG_BYTES
    assert (tmp_path / "illustration.jpg").read_bytes() == JPEG_BYTES
    assert "Seed: previous=None returned=I0" in captured.out
    assert "Portrait: previous=I0 returned=I1" in captured.out
    assert "Chapter transition: previous=I1 returned=I2" in captured.out
    assert "Illustration: previous=I2 returned=I3" in captured.out


class RecordingImageClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None]] = []

    def initialize_image_context(self, art_style: str | None) -> InteractionResult:
        assert art_style == smoke_gemini_image.ART_STYLE
        self.calls.append(("seed", None))
        return InteractionResult(interaction_id="I0")

    def generate_portrait(
        self,
        character_name: str,
        image_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        assert character_name == smoke_gemini_image.CHARACTER_NAME
        assert image_prompt == smoke_gemini_image.CHARACTER_PROMPT
        assert art_style == smoke_gemini_image.ART_STYLE
        self.calls.append(("portrait", previous_interaction_id))
        return ImageResult(
            image_bytes=JPEG_BYTES,
            interaction_id="I1",
            mime_type="image/jpeg",
        )

    def prepare_chapter_illustration_context(
        self,
        chapter_name: str,
        chapter_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> InteractionResult:
        assert chapter_name == smoke_gemini_image.CHAPTER_NAME
        assert chapter_prompt == smoke_gemini_image.CHAPTER_PROMPT
        assert art_style == smoke_gemini_image.ART_STYLE
        self.calls.append(("transition", previous_interaction_id))
        return InteractionResult(interaction_id="I2")

    def generate_illustration(
        self,
        chapter_name: str,
        chapter_prompt: str,
        art_style: str | None,
        previous_interaction_id: str | None,
    ) -> ImageResult:
        assert chapter_name == smoke_gemini_image.CHAPTER_NAME
        assert chapter_prompt == smoke_gemini_image.CHAPTER_PROMPT
        assert art_style == smoke_gemini_image.ART_STYLE
        self.calls.append(("illustration", previous_interaction_id))
        return ImageResult(
            image_bytes=JPEG_BYTES,
            interaction_id="I3",
            mime_type="image/jpeg",
        )
