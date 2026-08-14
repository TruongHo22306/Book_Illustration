# Architecture

## Goals

The architecture must be:

- local-first
- simple to run
- persistent across refresh, sign-out, and backend restart
- safe against duplicate step execution
- testable without Gemini quota
- small enough for the assessment scope

## Stack

Frontend:

- React
- TypeScript
- Vite

Backend:

- FastAPI
- Python

Persistence:

- SQLite for structured application state
- local filesystem for book text and generated images

Identity:

- Starlette SessionMiddleware with a signed cookie
- no password, OAuth, JWT, or sessions table

Gemini:

- official `google-genai` Python SDK
- real implementation for the application
- fake deterministic implementation for automated tests

## High-level design

```text
Browser
  |
  | HTTP (REST + polling)
  v
React frontend
  |
  | REST API
  v
FastAPI backend
  |
  +---- Starlette SessionMiddleware (signed cookie)
  |
  +---- SQLite
  |       users
  |       projects
  |       characters
  |
  +---- Local filesystem
  |       books/
  |       portraits/
  |       illustrations/
  |
  +---- Gemini client (protocol with two implementations)
          |
          +---- Real: google-genai SDK
          |
          +---- Fake: deterministic test double
```

## Gemini interaction chains

The application maintains two separate Gemini interaction chains per project:

| Chain | Column | Steps that extend it |
|-------|--------|----------------------|
| Text  | `text_interaction_id` | Style, Characters, Chapters |
| Image | `image_interaction_id` | Portraits, Illustrations |

Each column stores the most recent `previous_interaction_id` for that chain.
Subsequent steps pass the stored cursor to continue the conversation.

The book is uploaded to Gemini via the Files API (`client.files.upload`) when
the user starts the Style step. The returned `gemini_file_name` and
`gemini_file_uri` are persisted on the project for reuse.

## Pipeline state model

Each project tracks its pipeline position and current step execution with:

- `pipeline_progress` — how far the pipeline has completed:
  CREATED → STYLE_SET → CHARACTERS_GENERATED → PORTRAITS_GENERATED →
  CHAPTERS_GENERATED → DONE

- `current_step` — the step being worked on:
  STYLE | CHARACTERS | PORTRAITS | CHAPTERS | ILLUSTRATIONS | null (when DONE)

- `step_state` — execution state of the current step:
  IDLE | RUNNING | FAILED | STRANDED

- `step_started_at` — timestamp when the current step entered RUNNING

- `last_error` — error message from the most recent failure

### State transitions

```text
User clicks "Run Step"
  → Backend atomic UPDATE: step_state = RUNNING (only if IDLE or FAILED or STRANDED)
  → If claim succeeds: return 202, execute Gemini in background
  → If claim fails: return 409 (already running or completed)

Gemini succeeds:
  → Update results (art_style, characters, portraits, etc.)
  → Advance pipeline_progress
  → Set step_state = IDLE, current_step = next step (or null if DONE)

Gemini fails:
  → Set step_state = FAILED, last_error = error message
  → pipeline_progress unchanged

Backend crash while RUNNING:
  → On next startup: step_state RUNNING → STRANDED
  → User must explicitly trigger recovery
```

## Duplicate prevention

Duplicate Gemini calls are prevented at the database level.

The "run step" handler executes:

```sql
UPDATE projects
SET step_state = 'RUNNING', step_started_at = NOW()
WHERE id = ? AND step_state IN ('IDLE', 'FAILED', 'STRANDED')
  AND current_step = ?
```

Only the request where `rows_affected == 1` proceeds to call Gemini.

React button disabling is a UX convenience only.

## Background execution

Gemini calls execute in the background, not synchronously within the HTTP
request:

1. Atomically claim the step (RUNNING).
2. Persist RUNNING state to SQLite.
3. Return HTTP 202 Accepted immediately.
4. Execute Gemini work in a background task.
5. On completion, update SQLite with results or error.

No Celery, Redis, or external task queue. FastAPI background tasks with
SQLite-backed state are sufficient for the local assessment scope.

## Stranded step recovery

On backend startup, the application scans for projects with
`step_state = 'RUNNING'` and transitions them to `STRANDED`.

STRANDED is distinct from FAILED — it indicates the backend terminated before
work completed. The UI presents an explicit Recover action. Recovery is
user-triggered.

## Completed step protection

A COMPLETED step (one whose results are already stored and `pipeline_progress`
has advanced past it) cannot be re-run. The backend rejects such attempts with
HTTP 409 Conflict.

No downstream invalidation or re-generation is implemented.

## Retry semantics

Retry requires explicit user action. No automatic Gemini retry loops.

- Style, Characters, Chapters, Illustration: retry regenerates only that step.
- Portraits: completed portraits are preserved; retry targets only failed or
  pending portraits.

## Server-side limits

- Maximum 2 adult characters — enforced in backend logic and database constraint
  (character `position` is unique per project, values 0 and 1 only).
- Maximum 1 chapter — enforced in backend logic.

Limits are not reliant on Gemini prompts or frontend validation alone.

## Schema

```text
users
  id              INTEGER PRIMARY KEY
  name            TEXT NOT NULL
  email           TEXT UNIQUE NOT NULL
  created_at      TIMESTAMP

projects
  id                      INTEGER PRIMARY KEY
  user_id                 INTEGER REFERENCES users(id)
  title                   TEXT NOT NULL
  book_path               TEXT NOT NULL
  art_style               TEXT
  pipeline_progress       TEXT DEFAULT 'CREATED'
  current_step            TEXT
  step_state              TEXT DEFAULT 'IDLE'
  step_started_at         TIMESTAMP
  last_error              TEXT
  gemini_file_name        TEXT
  gemini_file_uri         TEXT
  text_interaction_id     TEXT
  image_interaction_id    TEXT
  chapter_name            TEXT
  chapter_prompt          TEXT
  illustration_path       TEXT
  created_at              TIMESTAMP
  updated_at              TIMESTAMP

characters
  id                INTEGER PRIMARY KEY
  project_id        INTEGER REFERENCES projects(id)
  position          INTEGER NOT NULL
  name              TEXT NOT NULL
  image_prompt      TEXT NOT NULL
  portrait_status   TEXT DEFAULT 'PENDING'
  portrait_path     TEXT
  portrait_error    TEXT
  created_at        TIMESTAMP

  UNIQUE(project_id, position)
  CHECK(position IN (0, 1))
```

## Filesystem

```text
storage/
  books/{user_id}/{uuid}.txt
  images/{project_id}/portraits/{uuid}.jpg|png
  images/{project_id}/illustrations/{uuid}.jpg|png
```

Real Gemini image output uses JPEG (`image/jpeg`). The deterministic fake
generator may write PNG test images. Image-serving endpoints infer the response
media type from the stored file extension.

## Frontend

- React + TypeScript + Vite
- Screens: Identity → Project list → Project detail
- Polls project state at ~2-second intervals while a step is RUNNING
- Polling is read-only and never triggers Gemini generation
- Disables action buttons while a step is RUNNING (UX only)

## Identity / session

- POST /api/session — find/create user from name + email, store user_id in
  signed session cookie
- DELETE /api/session — clear session
- All project endpoints enforce user ownership via session user_id
- `SESSION_SECRET` env var for cookie signing

## Testing

Backend (pytest):

- step ordering
- state transitions
- duplicate execution prevention
- failure and retry
- stranded recovery
- 2-character / 1-chapter limits
- user/project isolation
- fake Gemini client injected via dependency override

Frontend (Vitest + React Testing Library):

- key visible states (empty, running, failed, completed, partial portrait)

Automated tests use fake Gemini responses or injected SDK stubs. No quota is
consumed.

## CORS

FastAPI CORS middleware configured to allow the Vite dev server origin.
