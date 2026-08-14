# Testing

## Frameworks

Backend tests use pytest.

Frontend tests use Vitest with React Testing Library.

## Gemini APIs

Automated tests will not call real Gemini APIs. Gemini calls are external,
quota-bearing, and non-deterministic, so Gemini-facing tests use deterministic
fake generation or injected Google SDK stubs instead.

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
- Backend: authenticated HTTP step actions claim the current pipeline step,
  return 202 for accepted work, and map not-found/conflict cases to 404/409.
- Backend: deterministic `FakeGeminiClient` integration executes all five
  steps without external Gemini calls.
- Backend: running a step does not automatically chain into the next step.
- Backend: STYLE uploads the stored book only when STYLE is explicitly run and
  reuses the persisted upload reference on retry.
- Backend: generated character output is capped server-side to 2 persisted
  rows.
- Backend: generated chapter output is capped server-side to one flattened
  project chapter.
- Backend: portrait execution persists per-character progress, preserves
  completed portraits across failure, and retries only unfinished portraits.
- Backend: text and image interaction cursors remain separate across the fake
  full pipeline.
- Backend: a failed fake generation attempt is not automatically retried.
- Backend: the full fake five-step flow reaches DONE with completed portraits,
  one chapter, and illustration availability.
- Backend: generation provider selection covers `fake`, `real`, and invalid
  configuration values.
- Backend: `RealGeminiClient` is covered with an injected Google SDK stub, so
  automated tests make zero external Gemini calls.
- Backend: real text upload request mapping covers Gemini Files API file
  name/URI handling.
- Backend: book-context interaction request construction covers document URI
  input and no `previous_interaction_id`.
- Backend: STYLE, CHARACTERS, and CHAPTERS real text requests use the persisted
  text interaction cursor and the configured text model.
- Backend: structured real character/chapter response parsing rejects invalid
  name/prompt output.
- Backend: real image adapter tests use an injected Google SDK stub to verify
  configured image model selection, image style seed construction,
  portrait/illustration prompt construction, chapter-transition construction,
  per-call image system instructions, context-only seed/transition requests,
  supported 1K JPEG image response format, output-image base64 decoding,
  missing/invalid image rejection, and no application retry wrapper.
- Backend: mocked real-image executor integration verifies the
  notebook-faithful image sequence: image style seed -> portrait 1 ->
  portrait 2 -> chapter transition -> illustration.
- Backend: mocked real-image executor integration verifies generated image
  persistence, text/image cursor separation, zero-character portrait seeding,
  seed persistence across portrait failure, explicit portrait retry without
  reseeding, and no automatic retry loop.
- Backend: controlled manual image smoke script safety is covered: dry run
  creates no client/request, `--live` fails before a client request when
  `GEMINI_API_KEY` is missing, and injected-client live mode follows seed ->
  portrait -> chapter transition -> illustration order.
- Backend: authenticated image-serving endpoints require signed-cookie auth,
  enforce project/user ownership and character membership, return stored image
  bytes with the correct media type for available portraits/illustrations, and
  return 404 for unavailable or cross-user images without exposing internal
  paths.
- Backend: STYLE retry preserves uploaded file references and the committed
  book-context cursor after style generation fails.
- Frontend: Phase 2.8 user-visible workflow coverage is listed below.

The current full automated run is recorded below.

## Current test run

Command run:

```bash
python scripts/test.py
```

Result:

- Backend: 110 passed.
- Frontend: 1 test file passed, 24 tests passed.
- Overall command exit code: 0.

## Phase 2.8C frontend and fake-stack verification

Frontend automated tests cover the Phase 2.8 user-visible workflow states:

- unauthenticated identity, empty projects, pasted-text project creation, file
  project creation, query-string project resume, and sign out
- exactly five visible pipeline steps and no internal Gemini step labels
- one current pipeline action for IDLE states
- duplicate-click protection for step POSTs
- RUNNING polling through project-detail GET requests only
- polling makes zero run-step POST requests and stops when RUNNING ends
- refresh while RUNNING starts GET-only polling and does not regenerate
- no automatic next-step generation after a completed poll result
- FAILED same-step retry and STRANDED same-step recovery require explicit user
  action
- completed stages remain visible and cannot be rerun from the UI
- optional STYLE guidance request body, including blank guidance as null
- character, portrait, chapter, final illustration, image fallback, and DONE
  rendering

Full-stack fake configuration was verified with:

```bash
GENERATION_BACKEND=fake
python scripts/start.py
```

The fake UAT start used a temporary SQLite database and temporary storage under
the OS temp directory, outside repository runtime data. The real FastAPI backend
responded at `GET /api/health`, and the real Vite/React frontend served
successfully. No `GEMINI_API_KEY` was required.

Manual browser UAT was executed by the user with a generic local test identity
using the real React frontend, real FastAPI backend, real SQLite/local
persistence, and `GENERATION_BACKEND=fake` / `FakeGeminiClient`.

Manual UAT result:

- Identity: PASS.
- Create project: PASS.
- Exactly five visible steps: PASS.
- Style: PASS.
- Characters: PASS.
- Portraits: PASS.
- Chapters: PASS.
- Illustrations: PASS.
- DONE: PASS.
- Refresh/resume: PASS.
- No generation POST after refresh: PASS.
- Sign out: PASS.
- Sign back in using the same email: PASS.
- Project persistence: PASS.
- Reopen completed project: PASS.
- No generation POST when reopening completed project: PASS.

Observed behavior:

- Style completion exposed Characters as the next current step but did not
  start Characters automatically.
- Every pipeline step required an explicit user click.
- Refreshing the DONE project showed GET-only project/session requests and no
  `/steps/.../run` POST.
- Signing back in with the same email restored existing projects.
- Reopening the completed project restored DONE state and generated results
  without regeneration.
- Exactly five visible steps remained: Style, Characters, Portraits, Chapters,
  Illustrations.
- No sixth completion step or internal Gemini step appeared.

Real Gemini calls during Phase 2.8C: 0.

## Manual real Gemini text smoke

Command run manually:

```bash
python scripts/smoke_gemini_text.py book.txt
```

Result:

- Gemini Files API upload succeeded with a returned resource name and URI.
- Book-context, STYLE, CHARACTERS, and CHAPTERS interactions succeeded.
- STYLE returned a non-empty book-relevant style description.
- Structured character items returned: 1.
- Structured chapter items returned: 3.
- The real model returned 3 chapter candidates, which confirms why the application
  enforces the required maximum of 1 chapter server-side before persistence.
- Interaction IDs were returned and text chaining succeeded.
- No portrait, image, or illustration Gemini call was made.

## Manual real Gemini image smoke

### First controlled attempt

- Attempted once with `python scripts/smoke_gemini_image.py --live`.
- Real API reached successfully.
- Failed on a real API contract mismatch during the first generated-image
  request.
- The API rejected `response_format.mime_type = image/png` and reported
  `image/jpeg` as the supported output MIME type.
- The provider returned HTTP 400 for that contract mismatch.
- The smoke stopped immediately.
- No automatic retry occurred.
- No model fallback occurred.
- No successful generated image was produced.
- Mocked contract tests and production image MIME handling were corrected before
  another live call was approved.

### Second controlled attempt

Command:

```bash
python scripts/smoke_gemini_image.py --live
```

Model:

`gemini-3.1-flash-lite-image`

Verified image interaction sequence:

image style seed -> portrait -> chapter transition -> illustration

Results:

- 4 real Gemini image-model interactions succeeded.
- 2 real generated JPEG outputs succeeded.
- Portrait JPEG written successfully to `storage/smoke/portrait.jpg`.
- Illustration JPEG written successfully to
  `storage/smoke/illustration.jpg`.
- Interaction chaining succeeded: None -> I0 -> I1 -> I2 -> I3.
- Manual visual inspection showed consistent character identity and art style
  between the portrait and chapter illustration.
- No automatic retry occurred.
- No model fallback occurred.
