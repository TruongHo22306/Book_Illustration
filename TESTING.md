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
- Backend: signed-cookie session creation, lookup, current-session read, and
  logout are covered.
- Backend: email normalization reuses the same user and does not overwrite an
  existing user's name.
- Backend: protected project APIs return HTTP 401 without authentication.
- Backend: project creation supports exactly one of pasted text or UTF-8 `.txt`
  upload, preserves exact text, and rejects invalid inputs.
- Backend: project list is scoped to the current user, deterministic
  newest-first, and omits full book text/internal storage paths.
- Backend: project detail is owner-scoped, returns exact full book text from
  local storage, reports illustration availability, and omits internal storage
  paths.
- Backend: local book storage writes generated `.txt` paths under
  `STORAGE_ROOT` and preserves exact UTF-8 content.
- Backend: local storage rejects path traversal reads.
- Backend: project creation removes a newly-written book file if the database
  commit fails.
- Backend: pipeline control enforces strict step ordering and prevents future
  or completed-step claims.
- Backend: pipeline control atomically claims the current step with a
  conditional SQLite `UPDATE`.
- Backend: duplicate step claims conflict and preserve the original
  `step_started_at`.
- Backend: failed and stranded current steps can be explicitly retried through
  the same claim primitive.
- Backend: success progression follows the exact STYLE -> CHARACTERS ->
  PORTRAITS -> CHAPTERS -> ILLUSTRATIONS transition table and ends at DONE with
  `current_step = NULL`.
- Backend: invalid success and failure transitions are rejected.
- Backend: pipeline claims are ownership-aware and report another user's
  project as not found.
- Backend: real file-backed SQLite concurrency allows exactly one winner across
  two simultaneous independent-session claim attempts.
- Frontend: `App` renders "Book Illustration Studio".

This document will be updated with real test results as implementation
progresses.

## Current test run

Command run:

```bash
python scripts/test.py
```

Result:

- Backend: 62 passed.
- Frontend: 1 test file passed, 1 test passed.
- Overall command exit code: 0.
