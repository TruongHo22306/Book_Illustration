# Implementation Plan

## Goal

Build a local full-stack book illustration application following the assessment
and the reference Gemini notebook pipeline.

The application must prioritize correctness of the full workflow over feature
count.

## Core user flow

1. Enter name and email (both required).

2. POST to `/api/session` — backend finds or creates the user by email and
   stores `user_id` in a signed session cookie.

3. View existing projects for the session user.

4. Create a project (required):
   - project title
   - pasted book text, or
   - uploaded `.txt` file

5. Open the project.

6. Execute the five pipeline steps explicitly and in order:
   - Style
   - Characters
   - Portraits
   - Chapters
   - Illustrations

   Each step:
   - requires an explicit user action to start
   - cannot run before the previous step succeeds
   - returns HTTP 202 and executes Gemini work in the background
   - frontend polls project state while the step is RUNNING

7. Refresh, sign out, or restart the backend without losing completed work.

8. Retry a failed or stranded step without repeating completed work.

9. DELETE `/api/session` to sign out (clears signed cookie).

## Pipeline contract

### Step 1 — Style

Input:

- stored book context (uploaded to Gemini Files API at this point)
- optional user-provided style

Output:

- one generated or user-provided art style stored in `art_style`
- `text_interaction_id` initialized (text chain starts here)
- `gemini_file_name` and `gemini_file_uri` persisted

### Step 2 — Characters

Input:

- text chain context via `text_interaction_id`

Output:

- structured adult character list (max 2)
- each character stored in the `characters` table with:
  - name
  - image_prompt
  - position (0 or 1)
  - portrait_status = PENDING
- `text_interaction_id` updated

Constraints:

- maximum 2 characters enforced server-side
- character `position` is unique per project and constrained to 0 or 1

### Step 3 — Portraits

Input:

- art style
- character image prompts

Output:

- one portrait per character, generated sequentially
- each portrait persisted immediately on completion
- image chain initialized and extended: `image_interaction_id` updated

Behavior:

- generate portraits sequentially, updating `portrait_status` per character
- persist each portrait image and set `portrait_path` immediately
- expose per-item progress (character-level status)
- completed portraits survive if a later portrait fails
- retry generates only portraits that are not COMPLETED

### Step 4 — Chapters

Input:

- text chain context via `text_interaction_id`

Output:

- structured chapter illustration prompt
- `chapter_name` and `chapter_prompt` stored on the project
- `text_interaction_id` updated

Constraints:

- maximum 1 chapter enforced server-side

### Step 5 — Illustrations

Input:

- chapter prompt
- image chain context via `image_interaction_id` (preserves portrait context)

Output:

- one scene illustration stored at `illustration_path`
- `image_interaction_id` updated

The illustration reuses the portrait context for character consistency.

## Required correctness

### Ordering

A step cannot run until all previous steps have succeeded.

`pipeline_progress` determines which steps are available. `current_step`
determines which step is active.

### Persistence

State and generated outputs must survive:

- browser refresh
- sign out / sign in
- backend restart

Backend persistence (SQLite + filesystem) is the source of truth.

### Duplicate prevention

Refresh, second browser tab, or double-click during a running step must not
start another Gemini call.

The backend atomically claims a step using a database-level UPDATE that
succeeds only if the step is claimable. Only the claiming request proceeds.

React button disabling is UX only, not the safety mechanism.

### Failure

A failed Gemini call:

- marks the current step as FAILED with an error message
- keeps all previous results intact
- presents a user-triggered retry path

There must be no automatic Gemini retry loop.

### Stranded work

On backend startup, any project with `step_state = RUNNING` is transitioned to
STRANDED.

STRANDED is distinct from FAILED — it indicates the backend terminated before
work completed. The UI must present an explicit Recover action.

### Completed step protection

A completed step cannot be re-run. The backend rejects such attempts with
HTTP 409 Conflict.

### Cost

- upload book to Gemini once via Files API (during Style step)
- reuse Gemini interaction context through `text_interaction_id` and
  `image_interaction_id`
- max 2 characters
- max 1 chapter
- automated tests use fake Gemini responses

## Frontend scope

Required screens:

- Identity (name + email form)
- Project list
- New project
- Project detail

Project detail includes:

- project metadata
- full book text
- five-step progress indicator
- current art style
- character cards with portrait status
- chapter card
- current step and its state (IDLE / RUNNING / FAILED / STRANDED)
- run / retry / recover actions
- per-portrait progress
- sign out

## Polling

- Frontend polls project state only while a step is RUNNING
- Approximately 2-second interval
- Polling is read-only and must never trigger Gemini generation

## Testing strategy

Backend priorities (pytest, fake Gemini client):

1. step ordering
2. pipeline progress transitions
3. duplicate execution prevention
4. failure and retry
5. stranded recovery
6. character/chapter limits
7. user/project isolation

Frontend priorities (Vitest + React Testing Library):

1. empty project list
2. current pipeline state display
3. running state with polling
4. failed/retry state
5. partial portrait progress
