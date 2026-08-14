# Testing

## Frameworks

Backend tests use pytest.

Frontend tests use Vitest with React Testing Library.

## Gemini APIs

Automated tests will not call real Gemini APIs. Gemini calls are external,
quota-bearing, and non-deterministic, so future Gemini-facing tests will use a
deterministic fake implementation instead.

## Current automated tests

- Backend: `GET /api/health` returns HTTP 200 with `{"status": "ok"}`.
- Backend: SQLite initialization creates the expected `users`, `projects`, and
  `characters` schema.
- Backend: project defaults persist the agreed initial pipeline state.
- Backend: user email uniqueness is enforced.
- Backend: character positions are limited to slots 0 and 1.
- Backend: `(project_id, position)` uniqueness prevents duplicate character
  slots and a third persisted character slot.
- Backend: invalid project execution states are rejected by the database.
- Backend: startup recovery moves persisted `RUNNING` projects to `STRANDED`
  and leaves `IDLE`, `FAILED`, and `STRANDED` unchanged.
- Frontend: `App` renders "Book Illustration Studio".

This document will be updated with real test results as implementation
progresses.

## Current test run

Command run:

```bash
python scripts/test.py
```

Result:

- Backend: 16 passed.
- Frontend: 1 test file passed, 1 test passed.
- Overall command exit code: 0.
