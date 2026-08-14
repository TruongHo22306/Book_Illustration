# Book Illustration Studio

A local full-stack application that turns book text into character portraits
and a chapter illustration using the Gemini API.

## Status

Implementation in progress.

The project follows the Gradion take-home assessment and Google's Gemini book
illustration reference pipeline.

## Stack

- React + TypeScript (Vite)
- FastAPI + Python
- SQLite
- Local filesystem storage
- Gemini API (`google-genai` SDK)
- Starlette SessionMiddleware (signed cookie)

## Prerequisites

- Python
- Node.js / npm

## Development Commands

Start local development processes:

```bash
python scripts/start.py
```

Run automated tests:

```bash
python scripts/test.py
```

## Configuration

Runtime configuration is read from environment variables. See `.env.example`
for the current local defaults:

- `DATABASE_URL`
- `SESSION_SECRET`
- `STORAGE_ROOT`
- `GENERATION_BACKEND` (`real` for normal Gemini generation, `fake` for
  deterministic local generation in tests)
- `GEMINI_API_KEY` (required when `GENERATION_BACKEND=real`)
- `GEMINI_TEXT_MODEL`
- `GEMINI_IMAGE_MODEL`

Automated tests use deterministic fake generation or injected SDK stubs and do
not call Gemini or consume API quota. At the Phase 2.7A checkpoint, the
production backend uses real Gemini, the real text path has been manually
live-verified, and the real image implementation exists with mocked SDK
verification. Live real-image verification is intentionally pending Phase 2.7B.

## Documentation

- `docs/plan.md` - implementation plan
- `docs/architecture.md` - architecture and schema
- `docs/notebook-research.md` - reference notebook findings
- `DECISIONS.md` - architecture decisions
- `docs/reviews/` - architecture reviews
