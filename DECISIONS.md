# Decisions

## 1. Gemini text and images interactions chains separation

In the reference notebook there are two separate Gemini interactions implemented: text interaction chain (book -> style -> characters -> chapters) and images interactions chain (style seed -> portraits -> illustration). In the initial implementation of the proposed model, interaction context was viewed as one concept.

The analysis of Claude architecture shows that the single interaction context field can not guarantee safe continuation of both chains. While the Chapters step continues from the latest text interaction context, the Illustration step continues from the latest image interaction context with portraits information. The reuse of one field for both leads to one context overwriting another.

**Decision:** to keep `text_interaction_id` and `image_interaction_id` columns in the `projects` table separate.

**Trade-off:** additional columns need to be stored and updated correctly in all steps, but these are the minimum required columns. One column silently breaks character consistency for illustration step.

## 2. Atomic step of SQLite claim for duplicate prevention

It must be guaranteed that refreshing, opening another tab, and clicking two times while running the step wonâ€™t cause any duplicates in Gemini calls. This problem was identified
during the original architecture design but there wasnâ€™t any specific approach on how to implement this feature.

In the Claude architecture review, atomic SQL `UPDATE` statement was proposed as the only protection on the database side: the "run step" handler atomically updates the
`step_state` with `RUNNING` status and `UPDATE ... WHERE step_state IN ('IDLE','FAILED', 'STRANDED')`. The request with `rows_affected == 1` can go ahead and make
a Gemini call.

**Decision:** the atomic SQL solution is chosen. Turning off the button in React is just an additional UI convenience.

**Trade-off:** The proposed solution is specifically designed for one application instance running on the local machine with SQLite being the used database.
The solution doesnâ€™t have a coordination mechanism for multiple backend instances. However, adding such functionality will require additional development which is unnecessary now.

**Reasoning why the in-memory guard is not enough:** neither `asyncio.Lock` nor any application level flag survive crash and reboot of the backend process.
All the information which is persisted is in the database only.

## 3. Compact pipeline state model

The review suggested storing the pipeline status as five separate status fields in the projects table (`style_status`, `characters_status`, etc.), one per each step.

I chose not to use this solution since five status fields could contain mutually exclusive statuses and would need extra validation of the cross column data, although the pipeline is totally linear.

**Decision:** using the more compact representation with three fields:

- `pipeline_progress` â€“ progress of the pipeline (CREATED -> STYLE_SET -> CHARACTERS_GENERATED -> PORTRAITS_GENERATED -> CHAPTERS_GENERATED -> DONE)
- `current_step` â€“ current active pipeline step (STYLE,CHARACTERS,PORTRAITS,CHAPTER/ILLUSTRATIONS; null if DONE)
- `step_state` â€“ execution status (IDLE | RUNNING | FAILED | STRANDED)

STRANDED status is distinct from the FAILED one; it means that the backend process was interrupted during step execution (detected by the start-up check). This way we can distinguish the problem with Gemini API (FAILED) and process execution itself (STRANDED).

**Trade-off:** the compact representation does not allow storing the step history and describing several steps being active at once. But it is OK since we do not need it.

## 4. Portrait state on the characters table

The review of Claude regarding architecture recommended using `portraits` table with its own unique id, status, image_path and error attributes, which allows tracking
the progress of each item separately from `characters` table.

This suggestion was declined since there is only one portrait for each character and maximum two characters overall. Adding a join using second table in such case
will increase complexity of database schema with no use for it.

**Decision**: portrait status and all the other portrait-related information will be located in the `characters` table: `portrait_status`, `portrait_path`, `portrait_error`.
The portrait of each character goes through its own states (PENDING -> RUNNING -> COMPLETED | FAILED) which allows tracking the progress separately for each item and saving
the completed portraits even when next ones fail.

**Compromise**: in case the scope of work will increase and involve more portraits per character, it will require design changes with migration to separate table.
The current evaluation doesnâ€™t take it into account.

## 5. Gemini Files API and background execution

The Claude architecture review suggested two optimizations:
(a) transmitting book text in the prompt inline instead of using the Gemini
Files API, and
(b) calling Gemini functions synchronously from the HTTP request context instead of
asynchronously.

I reject both simplifications

**Files API:** The reference notebook makes the book upload by means of `client.files.upload` and then uses the generated file URI in the first interaction. For further text steps, this interaction will be reused with `previous_interaction_id` instead of sending the whole book anew

**Model choice:** the production configuration uses `gemini-3.6-flash` for the text pipeline and `gemini-3.1-flash-lite-image` for image generation.
Both model IDs remain environment-configurable through `GEMINI_TEXT_MODEL` and
`GEMINI_IMAGE_MODEL`.

**Background execution:** Calls for generating images may take up to 30 and more seconds. Synchronous calls from HTTP request will freeze the request for such long period of time, making the refresh/polling approach of the frontend fragile. Background execution (atomically claim -> mark RUNNING -> return HTTP 202 -> work background ->
frontend polls) will allow to deal with long image calls successfully, track progress for each portrait, refresh the browser while generation goes on and deal with STRANDED state in case of backend crash.

**Compromise:** Both approaches are more complicated to implement than the other two.The Files API introduces persistence and state management for the upload.
The background execution requires care in managing state to guarantee the fact that background task will successfully update database or fail. Neither approach needs
external job engine like Celery or Redis, and the application is able to keep the execution in process and use SQLite as the persistent source of truth.

## If I had one more day

I would expand on the project using one of the additional media capabilities of the notebook, namely, Veo animation. The idea would be to create animations out of the characters' portraits and chapter images while maintaining the same visual style.

Should there be enough time to play around, I would also experiment with the TTS narration and Lyria background music features in order to allow for the development of an AI-driven storytelling tool from this project. In my view, this could be applied to creating kids' video stories for YouTube Kids and other similar platforms.
