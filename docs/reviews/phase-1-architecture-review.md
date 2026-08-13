# Architecture Review — Phase 1

Critical review of the initial proposal in `docs/architecture.md`, `docs/plan.md`,
`docs/notebook-research.md`, `CLAUDE.md`, and `DECISION.md`.

Performed before any implementation began.

---

## 1  Findings ordered by severity

### CRITICAL — will cause a reviewer to fail the submission

#### C1. Two separate Gemini interaction chains are not modeled

The notebook uses **two distinct interaction chains**:

| Chain | Purpose | Steps that append to it |
|-------|---------|------------------------|
| **Text chain** | Book context → style → characters → chapters | Style, Characters, Chapters |
| **Image chain** | Art style seed → portrait 1 → portrait 2 → illustration | Portraits, Illustrations |

The architecture doc and plan never mention storing or managing **two**
`previous_interaction_id` values. If the implementation stores only one, the
Illustrations step will either lose portrait context (breaking character
consistency) or lose text context (breaking chapter prompts).

> **Resolution:** Accepted. Two columns: `text_interaction_id` and
> `image_interaction_id`.

#### C2. No concrete duplicate-prevention mechanism is specified

The plan says "duplicate protection belongs in the backend" but the architecture
proposes no mechanism.

> **Resolution:** Accepted. Atomic SQL UPDATE as the database-level guard.

#### C3. Stranded RUNNING recovery is mentioned but not designed

The plan says "a persisted running step must have a recovery path" but never
specifies the mechanism.

> **Resolution:** Modified. Backend startup scan transitions RUNNING → STRANDED
> (a distinct status, not FAILED). User-triggered recovery required.

#### C4. Per-item portrait progress has no data model

Constraint 8 requires per-portrait progress and completed portraits must survive
a later failure.

> **Resolution:** Modified. Portrait state stored directly on the `characters`
> table (`portrait_status`, `portrait_path`, `portrait_error`) instead of a
> separate `portraits` table.

#### C5. `client.files.upload` return value is not persisted

The notebook uploads the book via `client.files.upload` and receives a `file`
object with a `uri`. If the backend restarts and the URI is lost, the book would
need to be re-uploaded.

> **Resolution:** Accepted. Persist `gemini_file_name` and `gemini_file_uri` on
> the projects table. Files API chosen over inline content.

---

### HIGH — will cause correctness bugs

#### H1. The architecture does not specify how book content reaches Gemini

> **Resolution:** Files API upload, following the reference notebook. Upload
> occurs when the user starts the Style step, not at project creation.

#### H2. No step-level state column in the schema

> **Resolution:** Modified. Rejected both five-column and steps-table
> approaches. Using a compact state model: `pipeline_progress`,
> `current_step`, `step_state`, `step_started_at`, `last_error`.

#### H3. The `style` step output has no storage location

> **Resolution:** Accepted. `art_style` column on the projects table.

#### H4. Missing `chapters` table design for structured output

> **Resolution:** Accepted. Chapter data flattened into projects table
> (`chapter_name`, `chapter_prompt`). No separate chapters table.

---

### MEDIUM — design smell or missing detail

#### M1. Polling interval and frontend state synchronization are unspecified

> **Resolution:** ~2 second polling interval while a step is RUNNING. Polling is
> read-only and must never trigger Gemini generation.

#### M2. "Identity" is over-specified for a local app

> **Resolution:** Modified. Lightweight backend session using signed cookie
> (Starlette SessionMiddleware). No password/OAuth/JWT.

#### M3. No mention of CORS configuration

> **Resolution:** Noted. CORS middleware will be added to FastAPI during
> implementation.

#### M4. README references `docs/notebook-findings.md` which doesn't exist

> **Resolution:** Fixed. Updated to `docs/notebook-research.md`.

---

### LOW — nice-to-have or hygiene

#### L1. DECISION.md is empty and misnamed

> **Resolution:** Renamed to `DECISIONS.md` and populated with actual decisions.

#### L2. `.env.example` hardcodes model names

> **Resolution:** Noted. Model names remain configurable via env vars.
> `SESSION_SECRET` added.

---

## 2  Decisions that needed human confirmation

| # | Decision | Outcome |
|---|----------|---------|
| D1 | Track two Gemini interaction chains | Two columns accepted |
| D2 | Duplicate prevention mechanism | Atomic SQL UPDATE accepted |
| D3 | Stranded step recovery | Startup scan → STRANDED (modified) |
| D4 | Per-portrait tracking | On `characters` table (modified from separate table) |
| D5 | Book-to-Gemini transport | Files API (rejected inline recommendation) |
| D6 | Step status storage | Compact model (rejected five-column recommendation) |
| D7 | Chapter data location | Flattened into `projects` (accepted) |
| D8 | Style output storage | `art_style` column (accepted) |
| D9 | Gemini file URI storage | `gemini_file_name` + `gemini_file_uri` (accepted) |

---

## 3  Open questions — all resolved

| # | Question | Resolution |
|---|----------|------------|
| Q1 | Inline content vs. Files API? | Files API |
| Q2 | Synchronous vs. background execution? | Background (HTTP 202 + polling) |
| Q3 | What does "sign out" mean? | Clear signed session cookie |
| Q4 | Retry clears previous results? | Only failed items retried; completed preserved |
| Q5 | Re-run completed steps? | No. Backend rejects with 409 |
