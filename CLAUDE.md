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

## Gemini constraints

- Characters must be adult main characters only.
- Persist at most 2 characters.
- Persist at most 1 chapter.
- Enforce both limits in the backend.
- Use structured Gemini output for characters and chapters.
- Upload/send the book content to Gemini once and reuse interaction context.
- Reuse portrait/image context when generating the chapter illustration.
- Never implement an automatic Gemini retry loop.
- Retry must require an explicit user action.

## Persistence and concurrency

The application must survive:

- browser refresh
- sign out / sign in
- backend restart

Generated results must not be lost.

A second tab, refresh, or double-click must not produce duplicate Gemini calls.

Backend persistence is the source of truth for execution state.

Do not rely on React loading state or an in-memory lock as the only duplicate
protection.

A stranded persisted RUNNING step must have an explicit recovery path.

## Storage

- SQLite for application metadata/state.
- Local filesystem for book text and generated images.
- Do not introduce cloud storage.

## Testing

Use test-first implementation for important backend behavior where practical.

Automated tests must not call real Gemini APIs.

Use a deterministic fake Gemini implementation in tests.

Backend test priorities:

- ordering
- state transitions
- duplicate execution
- retry
- stuck recovery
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