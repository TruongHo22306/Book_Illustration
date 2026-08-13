# Implementation Plan

## Goal

Build a local full-stack book illustration application following the assessment and the reference Gemini notebook pipeline.

The application must prioritize correctness of the full workflow over feature count.

## Core user flow

1. Enter name and email (set required)

2. Check the email if if already created load existing projects for that email,
and if the email was new => create a new user.

3. Create a project using(required):
   - project title
   - pasted book text, or
   - uploaded `.txt` file

4. Open the project.

5. Execute the five steps of the processing workflow explicitly and in the correct order (remember to run each step individually; do not run all five steps at once):
   - Style
   - Characters
   - Portraits
   - Chapters
   - Illustrations

6. Refresh, sign out, or restart the backend without losing completed work.

7. Retry a failed or stranded step without repeating completed work.

## Pipeline contract

### Step 1 — Style

Input:

- stored book context
- optional user-provided style

Output:

- one selected/generated art style

### Step 2 — Characters

Input:

- book context
- style context

Output:

- structured adult character list
- each character has:
  - name
  - image prompt

Constraints:

- maximum 2 characters
- enforced server-side

### Step 3 — Portraits

Input:

- style
- character prompts

Output:

- one portrait per character

Behavior:

- generate sequentially
- persist each portrait immediately
- expose per-item progress
- preserve completed portraits if a later portrait fails

### Step 4 — Chapters

Input:

- book
- style
- character context

Output:

- structured chapter illustration prompt

Constraints:

- maximum 1 chapter
- enforced server-side

### Step 5 — Illustrations

Input:

- chapter prompt
- previous portrait/image context

Output:

- one scene illustration

The illustration must reuse the portrait context for character consistency.

## Required correctness

### Ordering

A step cannot run until all previous steps have succeeded.

### Persistence

State and generated outputs must survive:

- browser refresh
- sign out / sign in
- backend restart

### Duplicate prevention

Refresh, second browser tab, or double-click during a running step must not
start another Gemini call.

Duplicate protection belongs in the backend, not only the frontend.

### Failure

A failed Gemini call:

- marks only the current work as failed
- keeps previous results
- presents a user-triggered retry path

There must be no automatic Gemini retry loop.

### Stranded work

A persisted running step must have a recovery path if the backend dies before
the Gemini call completes.

### Cost

- upload/send book context once
- reuse Gemini interaction context
- max 2 characters
- max 1 chapter
- automated tests use fake Gemini responses

## Frontend scope

Required screens:

- Identity
- Project list
- New project
- Project detail

Project detail includes:

- project metadata
- full book text
- five-step progress
- current style
- character cards
- chapter card
- current action
- running state
- failure/retry state
- stranded-step recovery
- per-image progress
- sign out

## Testing strategy

Backend priorities:

1. step ordering
2. progress transitions
3. duplicate execution protection
4. failure and retry
5. persistence and recovery
6. character/chapter limits
7. user/project isolation

Frontend priorities:

1. empty project list
2. current pipeline state
3. loading/running state
4. failed/retry state
5. partial portrait progress

