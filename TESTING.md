# Testing

## Frameworks

Backend tests use pytest.

Frontend tests use Vitest with React Testing Library.

## Gemini APIs

Automated tests will not call real Gemini APIs. Gemini calls are external,
quota-bearing, and non-deterministic, so future Gemini-facing tests will use a
deterministic fake implementation instead.

## Current bootstrap tests

- Backend: `GET /api/health` returns HTTP 200 with `{"status": "ok"}`.
- Frontend: `App` renders "Book Illustration Studio".

This document will be updated with real test results as implementation
progresses.

## Current test run

Command run:

```bash
python scripts/test.py
```

Result:

- Backend: 1 passed.
- Frontend: 1 test file passed, 1 test passed.
- Overall command exit code: 0.
