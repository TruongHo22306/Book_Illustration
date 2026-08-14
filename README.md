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

## Documentation

- `docs/plan.md` - implementation plan
- `docs/architecture.md` - architecture and schema
- `docs/notebook-research.md` - reference notebook findings
- `DECISIONS.md` - architecture decisions
- `docs/reviews/` - architecture reviews
