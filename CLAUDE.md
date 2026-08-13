# Project Instructions

## Source of truth

The Gradion take-home assessment is the product specification.

The Google Gemini book-illustration notebook is the reference for Gemini
pipeline mechanics.

Do not invent behavior that conflicts with either source.

## Core application pipeline

The user-visible pipeline has exactly five steps:

1. Style
2. Characters
3. Portraits
4. Chapters
5. Illustrations

Each step requires an explicit user action and cannot run before the previous
step succeeds.

## Pipeline state model

Each project tracks its pipeline with three fields:

- `pipeline_progress` — how far the pipeline has completed:
  CREATED → STYLE_SET → CHARACTERS_GENERATED → PORTRAITS_GENERATED →
  CHAPTERS_GENERATED → DONE
- `current_step` — the active step (null when DONE)
- `step_state` — IDLE | RUNNING | FAILED | STRANDED

Do not use five separate step-status columns. Do not use a separate steps table.

## Gemini constraints

- Characters must be adult main characters only.
- Persist at most 2 characters.
- Persist at most 1 chapter.
- Enforce both limits in the backend, not only in Gemini prompts or frontend.
- Use structured Gemini output for characters and chapters.
- Upload the book to Gemini once using the Files API when the Style step starts.
- Persist `gemini_file_name` and `gemini_file_uri`.
- Reuse Gemini conversation context through interaction IDs.
- Reuse portrait/image context when generating the chapter illustration.
- Never implement an automatic Gemini retry loop.
- Retry must require an explicit user action.

## Gemini interaction chains

The application maintains two separate Gemini interaction chains:

- Text chain (`text_interaction_id`): Style → Characters → Chapters
- Image chain (`image_interaction_id`): Portraits → Illustrations

Each column stores the most recent `previous_interaction_id` for its chain.
Do not use a single generic interaction ID.

## Background execution

Gemini calls must execute in the background, not synchronously within the HTTP
request:

1. Atomically claim the step (set step_state = RUNNING via SQL UPDATE).
2. Return HTTP 202 Accepted.
3. Execute Gemini work in a background task.
4. On completion, update SQLite with results or error.

Do not use Celery, Redis, RabbitMQ, or any external task queue.

## Duplicate prevention

The backend must atomically claim a step before calling Gemini. The SQL UPDATE
succeeds only if `step_state IN ('IDLE', 'FAILED', 'STRANDED')` and
`current_step` matches the requested step.

Only the request that successfully claims the step may call Gemini.

React button disabling is UX only — do not rely on it or an in-memory lock as
the sole duplicate protection.

## Persistence and concurrency

The application must survive:

- browser refresh
- sign out / sign in
- backend restart

Generated results must not be lost.

A second tab, refresh, or double-click must not produce duplicate Gemini calls.

Backend persistence is the source of truth for execution state.

## Stranded step recovery

On backend startup, any project with `step_state = RUNNING` must be
transitioned to `STRANDED`.

STRANDED is distinct from FAILED. The UI must present an explicit Recover
action. No heartbeat or timeout system.

## Completed step protection

A completed step cannot be re-run. The backend rejects such attempts with
HTTP 409 Conflict. Do not implement downstream invalidation or re-generation.

## Retry semantics

- Style, Characters, Chapters, Illustration: retry regenerates only that step.
- Portraits: completed portraits are preserved. Retry generates only failed
  or pending portraits.

## Portrait persistence

Store portrait state on the characters table (`portrait_status`,
`portrait_path`, `portrait_error`), not in a separate portraits table.

Completed portraits must survive if a later portrait fails.

## Storage

- SQLite for application metadata and state.
- Local filesystem for book text and generated images.
- Do not introduce cloud storage.
- Chapter data is flattened into the projects table (max 1 chapter).
- Do not create a separate chapters table.

## Identity / session

Use Starlette SessionMiddleware with a signed cookie:

- POST `/api/session` — find/create user, store user_id in session
- DELETE `/api/session` — clear session
- All project endpoints enforce user ownership via session user_id

Do not use client-side-only userId, password, OAuth, JWT, or a sessions table.

`SESSION_SECRET` must be set in the environment.

## Polling

Frontend polls project state only while a step is RUNNING. Approximately
2-second interval. Polling must never trigger Gemini generation.

## Testing

Use test-first implementation for important backend behavior where practical.

Automated tests must not call real Gemini APIs.

Use a deterministic fake Gemini implementation in tests.

Backend test priorities:

- ordering
- state transitions
- duplicate execution
- retry
- stranded recovery
- server-side 2/1 limits
- user isolation

Frontend tests should focus on important visible states rather than exhaustive
coverage.

## Engineering constraints

Keep the implementation lean.

Do not add infrastructure or abstractions for hypothetical future features.

Do not implement bonus requirements until all mandatory requirements are
working.

Do not modify unrelated files.

Before implementing a task:

1. identify the exact requirement
2. propose the smallest implementation
3. identify important edge cases
4. add or update tests
5. implement
6. run relevant tests
7. summarize changed files and remaining risks

When changing code, always report:

- exact file path
- what changed
- why it changed
- tests run and their result

## AI collaboration

Do not assume your proposal will be accepted.

Clearly call out:

- assumptions
- trade-offs
- places where the assessment can be interpreted more than one way
- simpler alternatives

If an approach is unsafe, over-engineered, or violates the assessment, say so.

The human owns final decisions.

## Scope exclusions

Do not implement unless explicitly requested after core completion:

- Veo
- Lyria
- TTS
- audiobook
- public deployment
- SSE/WebSocket
- additional character/chapter capacity
- attempt history
- Celery / Redis / RabbitMQ
- cloud storage