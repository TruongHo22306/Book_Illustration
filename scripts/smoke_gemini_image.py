from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.real_gemini import DEFAULT_IMAGE_MODEL, RealGeminiClient  # noqa: E402


ART_STYLE = "Warm storybook watercolor with soft winter lighting and textured paper."
CHARACTER_NAME = "The Old Librarian"
CHARACTER_PROMPT = (
    "An elderly librarian with kind eyes, silver hair, a wool shawl, "
    "carrying a small glowing book."
)
CHAPTER_NAME = "The Glowing Book"
CHAPTER_PROMPT = (
    "On a quiet winter night, the old librarian discovers a mysterious glowing "
    "book beside the silent forest."
)
JPEG_SIGNATURE = b"\xff\xd8\xff"
SMOKE_OUTPUT_DIR = ROOT / "storage" / "smoke"
PORTRAIT_OUTPUT = "portrait.jpg"
ILLUSTRATION_OUTPUT = "illustration.jpg"


class SmokeFailure(RuntimeError):
    pass


def main(
    argv: list[str] | None = None,
    *,
    client_factory: Callable[[], Any] = RealGeminiClient,
    output_dir: Path = SMOKE_OUTPUT_DIR,
) -> int:
    parser = argparse.ArgumentParser(
        description="Controlled manual RealGeminiClient image smoke."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Actually execute the four Gemini image-model interactions.",
    )
    args = parser.parse_args(argv)

    model = _configured_image_model()
    _print_plan(model, output_dir)
    if not args.live:
        print("No API request was made.")
        print("Run with --live only after paid/quota-controlled image access is ready.")
        return 0

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("GEMINI_API_KEY is required for --live image smoke.", file=sys.stderr)
        return 2

    try:
        _run_live_smoke(client_factory(), output_dir)
    except Exception as exc:
        print(f"Real Gemini image smoke failed: {_sanitized_error(exc)}", file=sys.stderr)
        print("No automatic retry was attempted.", file=sys.stderr)
        return 1

    return 0


def _print_plan(model: str, output_dir: Path) -> None:
    print(f"Gemini image model: {model}")
    print("Planned Gemini image-model interactions: 4")
    print("Expected interaction count: 4")
    print("Planned generated-image outputs: 2")
    print("Expected generated-image count: 2")
    print("Planned sequence:")
    print("  1. Image style seed: previous=None -> returns I0")
    print("  2. Portrait: previous=I0 -> returns I1 and portrait JPEG")
    print("  3. Chapter transition: previous=I1 -> returns I2")
    print("  4. Illustration: previous=I2 -> returns I3 and illustration JPEG")
    print(f"Portrait output: {output_dir / PORTRAIT_OUTPUT}")
    print(f"Illustration output: {output_dir / ILLUSTRATION_OUTPUT}")


def _run_live_smoke(client: Any, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    portrait_path = output_dir / PORTRAIT_OUTPUT
    illustration_path = output_dir / ILLUSTRATION_OUTPUT

    seed = client.initialize_image_context(ART_STYLE)
    seed_id = _required_interaction_id("Seed", seed.interaction_id)

    portrait = client.generate_portrait(
        character_name=CHARACTER_NAME,
        image_prompt=CHARACTER_PROMPT,
        art_style=ART_STYLE,
        previous_interaction_id=seed_id,
    )
    portrait_id = _required_interaction_id("Portrait", portrait.interaction_id)
    _write_jpeg("Portrait", portrait.image_bytes, portrait_path)

    transition = client.prepare_chapter_illustration_context(
        chapter_name=CHAPTER_NAME,
        chapter_prompt=CHAPTER_PROMPT,
        art_style=ART_STYLE,
        previous_interaction_id=portrait_id,
    )
    transition_id = _required_interaction_id(
        "Chapter transition",
        transition.interaction_id,
    )

    illustration = client.generate_illustration(
        chapter_name=CHAPTER_NAME,
        chapter_prompt=CHAPTER_PROMPT,
        art_style=ART_STYLE,
        previous_interaction_id=transition_id,
    )
    illustration_id = _required_interaction_id(
        "Illustration",
        illustration.interaction_id,
    )
    _write_jpeg("Illustration", illustration.image_bytes, illustration_path)

    print("Verification summary:")
    print(f"  Seed: previous=None returned={_short_id(seed_id)}")
    print(
        "  Portrait: "
        f"previous={_short_id(seed_id)} returned={_short_id(portrait_id)}"
    )
    print(
        "  Chapter transition: "
        f"previous={_short_id(portrait_id)} returned={_short_id(transition_id)}"
    )
    print(
        "  Illustration: "
        f"previous={_short_id(transition_id)} returned={_short_id(illustration_id)}"
    )
    print(f"Portrait JPEG written: {portrait_path}")
    print(f"Illustration JPEG written: {illustration_path}")


def _configured_image_model() -> str:
    model = (os.getenv("GEMINI_IMAGE_MODEL") or DEFAULT_IMAGE_MODEL).strip()
    return model or DEFAULT_IMAGE_MODEL


def _required_interaction_id(label: str, interaction_id: str | None) -> str:
    if not isinstance(interaction_id, str) or not interaction_id.strip():
        raise SmokeFailure(f"{label} returned an empty interaction id")
    return interaction_id.strip()


def _write_jpeg(label: str, image_bytes: bytes, path: Path) -> None:
    if not image_bytes:
        raise SmokeFailure(f"{label} returned empty image bytes")
    if not image_bytes.startswith(JPEG_SIGNATURE):
        raise SmokeFailure(f"{label} returned non-JPEG image bytes")
    path.write_bytes(image_bytes)


def _short_id(interaction_id: str) -> str:
    if len(interaction_id) <= 18:
        return interaction_id
    return f"{interaction_id[:8]}...{interaction_id[-6:]}"


def _sanitized_error(exc: Exception) -> str:
    message = str(exc).strip() or exc.__class__.__name__
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if api_key:
        message = message.replace(api_key, "[redacted-api-key]")
    return message[:500]


if __name__ == "__main__":
    raise SystemExit(main())
