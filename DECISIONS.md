# Decisions

## 1. Separate Gemini text and image interaction chains

The reference notebook implements two separate Gemini conversations: the
text chain (book -> style -> characters -> chapters), and the image chain
(style seed -> portraits -> illustration). In the proposed initial version,
interaction context was treated as one concept only.

The Claude architecture analysis identified that a single interaction cursor cannot represent both chains safely. The Chapters step must continue from the latest text interaction, while the Illustrations step must continue from the latest image interaction containing the portrait context. Reusing one field for both would cause one chain cursor to overwrite the other.

**Decision:** keep `text_interaction_id` and `image_interaction_id`
columns separate in the `projects` table.

**Trade-off:** extra columns required to be maintained and updated
properly during all steps, however, those are the minimal columns required.
One column would silently fail character consistency for illustration
step.

## 2. SQLite atomic step claiming for duplicate prevention

It is required that refresh, second tabs, and double-clicks while the step is
running will never cause duplicate Gemini calls. This requirement was recognized
in the initial architecture but there was no implementation detail to address it.

In the Claude architecture review, the atomic SQL `UPDATE` statement was suggested
as the only protection on the database side: the "run step" handler atomically
changes `step_state` to `RUNNING` with `UPDATE ... WHERE step_state IN ('IDLE',
'FAILED', 'STRANDED')`. Only the request where `rows_affected == 1` should
proceed to make a Gemini call.

**Decision:** the atomic SQL solution is accepted. Disabling the button in React
is merely a user experience convenience.

**Trade-off:** This solution is purposely built for use by one local application instance using SQLite as the database. The solution lacks the provision for coordinating multiple backend instances. However, incorporating such a feature will need further support that is not required here.

**Reasoning why in-memory guard is insufficient:** neither an `asyncio.Lock`
nor an application level flag survives the backend process crash and restart.
The only persistent information available after the crash and restart is the
database one.

## 3. Compact pipeline state model

The review suggested implementing the pipeline status as five independent
status columns on the projects table (`style_status`, `characters_status`,
etc.), one for each stage.

I rejected this approach because five independent status columns could represent contradictory states and would require additional cross-column validation, even though the pipeline is strictly sequential.

**Decision:** using the more compact three-field representation:

- `pipeline_progress` — the progress of the pipeline (CREATED -> STYLE_SET ->
  CHARACTERS_GENERATED -> PORTRAITS_GENERATED -> CHAPTERS_GENERATED -> DONE)
- `current_step` — the currently active pipeline step (STYLE,CHARACTERS,PORTRAITS,CHAPTER/ILLUSTRATIONS; null when DONE)
- `step_state` — the execution state (IDLE | RUNNING | FAILED | STRANDED)

STRANDED is a separate state from FAILED, signifying that the backend stopped
working while executing the step (detected via the start-up check). Thus, we
can differentiate between a problem with the Gemini API (FAILED) and an issue
with the process execution (STRANDED) from the perspective of the UI.

**Trade-off:** the compact representation can neither store any step history
nor describe several concurrently active steps. However, that is acceptable, as
there is no need for this in our case.

## 4. Portrait state on the characters table

Claude’s architecture review suggested the introduction of a `portraits` table
with its own unique id, status, image_path, and error fields, which can track
the progress for each item independently from the `characters` table.

I rejected that proposal. There is only one portrait per character, and no more than two characters in total. Implementing a join via a second table would complicate the data schema without offering any practical value in this case.

**Decision:** keep portrait status and other related data on the `characters`
table: `portrait_status`, `portrait_path`, `portrait_error`. Each character’s
portrait goes through its own state (PENDING → RUNNING → COMPLETED | FAILED),
which allows tracking the progress independently for each item and preserves
completed portraits in case a subsequent one fails.

**Trade-off:** If the scope is going to expand and include more portraits per
character, the design will have to change and move to separate table. The
current assessment doesn’t include this possibility.

## 5. Gemini Files API and background execution

The Claude architecture review suggested two optimizations:
(a) transmitting book text in the prompt inline instead of using the Gemini
Files API, and
(b) calling Gemini functions synchronously from the HTTP request context instead of
asynchronously.

I reject both simplifications

**Files API:** the reference notebook uploads the book using `client.files.upload` and includes the resulting file URI in the initial book interaction. Subsequent text steps reuse that context through `previous_interaction_id` rather than sending the book again

**Background execution:** calls to generate an image may last up to 30 seconds and
more. Making synchronous calls from HTTP request will tie up the request for such
long time, making the refresh/polling strategy of the frontend fragile.
Background execution (atomically claim -> mark RUNNING -> return HTTP 202 -> work
background -> frontend polls) allows to handle long image calls well, progress
per-portrait, refresh browser during generation and STRANDED state in case of backend
crash.

**Compromise:** both solutions are more complex to implement than the other two.
The Files API introduces persistence and management of the upload state. The
background execution needs careful state handling to make sure that background task
will update database either successfully or with failure. Neither choice requires external job infrastructure such as Celery or Redis; the application can keep execution in-process and use SQLite as the persistent source of truth.
