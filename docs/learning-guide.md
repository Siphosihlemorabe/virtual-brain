# Learning guide: what has been built, the concepts behind it, and why

Last updated: 20 December 2026 (F30: studying across tabs). Updated after every step.

Read it in order the first time. Each section points to the code, so you can open the file and read it alongside.
When a line of code is unclear, ask: the goal is that you understand every line.

**Then practise:** `docs/exercises.md` has a hands-on task for every step, where you write similar code by hand.

---

## 1. The big picture

```
 Chrome extension (side panel)   Web app (browser)
            \                      /
             typed API client (generated from the backend)
                        |
                 HTTP  /v1/...  (FastAPI)
                        |
   current_learner (who is asking)  ·  get_session (one unit of work per request)
                        |
   modules: accounts · capture · courses · agents · quiz · learning · llm   (repository.py = only DB access)
                        |                                   |
                 PostgreSQL (Docker)              language model (fake / claude CLI / Anthropic API)
                        |
        background worker: runs queued jobs (transcription, agents), logs progress
```

Nothing in the app teaches yet. Stage 0 builds the **foundations every feature stands on**. Slice 1 adds the
learning features (import a transcript → concepts → questions checked by the Reviewer → quiz → the Brain).

## 2. What has been built, step by step

| Step | What | Main files | Concepts it teaches (§3) |
|---|---|---|---|
| 1 | Moved the hackathon app into `legacy/`, history kept | `legacy/`, `.gitignore` | git mv, keeping history, .gitignore |
| 2 | Backend skeleton: FastAPI, 7 empty modules, health check, first test | `backend/pyproject.toml`, `backend/src/vb/main.py`, `core/health.py`, `core/config.py` | Python packages, src layout, uv, FastAPI routes, settings from env vars, pytest |
| 3 | Database layer: Postgres in Docker, SQLAlchemy, Alembic, `learner` table, repository pattern | `compose.yaml`, `core/db.py`, `accounts/models.py`, `schemas.py`, `repository.py`, `migrations/` | Tables, keys, ORM, migrations, transactions, repository pattern, test isolation |
| 4 | Background jobs: queue, claim, retries, crash recovery, progress log | `core/jobs/` | Queues and workers, optimistic claiming, retries, commit-per-step |
| 5 | Language-model layer: one way to call a model, providers, prompt files, call log | `llm/` | Interfaces (Protocol), adapters, structured output, test doubles, cost tracking |
| 6 | Dev login and one unit of work per request; `GET /v1/me` | `accounts/auth.py`, `accounts/api.py`, `core/db.py` | Dependency injection, unit of work, fail-safe configuration |
| 7 | Frontend workspace: web app, extension, shared UI, generated API client; CORS | `frontend/`, `backend/src/vb/main.py` | TypeScript, React, TanStack Query, Vite, Tailwind, monorepos, code generation, CORS, Chrome extensions |
| 8 | One command to run everything; worker loop; seed data | `tools/dev.py`, `core/jobs/worker.py`, `seed.py` | Processes and subprocesses, polling, idempotent seeding |
| 9 | CI: every check on every push, on PostgreSQL **and** SQLite; API drift check; time-zone-safe timestamps | `.github/workflows/ci.yml`, `core/db.py` (`UTCDateTime`, `create_db_engine`), `tests/conftest.py` | Continuous integration, custom column types, database differences |
| **Slice 1, M1** | Courses, the CLF-C02 exam outline (F18), importing transcripts (F24): paste or upload VTT, SRT, TXT, DOCX; split into ~5-minute segments; web screens | `courses/` (`transcripts.py`, `models.py`, `repository.py`, `api.py`, `skeletons/clf-c02.json`), migrations 0007–0013, `frontend/apps/web/src/courses/` | Parsing text formats, pure functions, file uploads (multipart), ownership checks, reference data, component tests with forms |
| **Slice 1, M2a** | The plain-code half of F4, F6 and F18: concept names normalised and reused, prerequisite links that can never loop, the quote and option checks the Reviewer will run; tables `concept`, `prerequisite`, `item` | `agents/checks.py`, `courses/models.py`, `courses/repository.py`, `quiz/models.py`, migrations 0014–0017 | Graph search (cycles), text normalisation, structural typing (`Protocol`), unique constraints as a safety net |
| **Slice 1, M2b** | The agents: importing a lecture queues one job per segment; the Planner proposes concepts and links, the Tutor writes 2–3 questions, the Reviewer checks in code and solves blind, a flagged question is fixed once and re-checked, then stored live or dropped | `agents/` (`planner.py`, `tutor.py`, `reviewer.py`, `pipeline.py`, `calls.py`, `schemas.py`), `llm/prompts/*.v1.md`, `quiz/repository.py`, `core/jobs/runner.py` (`JobContext`) | Orchestration, structured output, blind evaluation, shuffling, idempotent jobs, scripted test doubles |
| **Slice 1, M2c-1** | Measuring the Reviewer: an evaluation set of 24 questions (12 good, 12 with planted faults), a scorer, a tool for real runs on a throwaway database; text transcripts with time ranges keep their times (F24); the claude CLI fix for multi-line prompts on Windows | `agents/evaluation.py`, `tests/eval/`, `tools/validation/run_agents.py`, `courses/transcripts.py`, `llm/claude_cli_provider.py`, `docs/evaluation/m2-reviewer.md` | Evaluation (catch rate vs false alarms), test data that proves something, command lines and shells |
| **Slice 1, M2c-2** | Following the agents in the web app: per-segment progress ("Preparing questions…", ready, failed), the agents' log with flags marked, a lecture's concepts with their exam task and prerequisites, and **Try again** for a failed segment | `agents/api.py`, `agents/progress.py`, `core/jobs/` (`subject`, `retry_failed`), migrations 0019–0020, `frontend/apps/web/src/agents/` | Polling, read-only views, hiding answers from the client, 202 and 409 status codes |
| **Slice 1, M2d** | Concept stability: the Planner run several times on the same segments and scored (agreement between runs, concepts per segment, concepts the quiz can't cover); prompt versions can be pinned (`VB_LLM_PROMPT_VERSIONS`), checked at startup; every model answer carries the prompt version and model that really made it | `agents/stability.py`, `llm/service.py` (`Completion`, `check_prompt_pins`), `tools/validation/run_agents.py planner`, `docs/evaluation/m2-planner.md` | Measuring consistency (Jaccard), A/B comparison of prompts, one source of truth, failing fast on bad configuration |
| **Slice 1, M3a** | The quiz (F7): "How sure are you?" before the options, options shuffled each time, feedback with the quote and "Rewatch 0:05–0:15", confident errors emphasised; every answer stored in the append-only `attempt` table | `quiz/api.py`, `quiz/models.py` (`AttemptRecord`), `quiz/repository.py`, migrations 0021–0023, `frontend/apps/web/src/quiz/QuizPanel.tsx` | Append-only logs, not leaking answers, two-step UI state, measuring time, injecting a clock |
| **Slice 1, M3b** | "This is wrong" (F20): a report with an optional reason; the Reviewer re-checks in the background (code first, then the model with the objection as evidence); AI wrong retires the question and its answers stop counting, learner wrong shows why it stands, unclear stops it counting for you; dispute rates per prompt version; reported cases exported for the evaluation set | `agents/dispute.py`, `llm/prompts/reviewer_dispute.v1.md`, `quiz/` (`ItemReportRecord`, `AttemptExclusionRecord`, report endpoints), migrations 0024–0025, `frontend/apps/web/src/quiz/ReportBox.tsx` | Excluding without editing, untrusted input in a prompt, asynchronous outcomes, human in the loop |
| **Slice 1, M3c** | The hand audit's tools: 5 demo lectures in our own words (Regions, VPC, databases, monitoring, support plans; 3 segments each) and `run_agents.py audit` / `audit-score`: a checklist of live questions you mark, scored against the 95% bar | `agents/audit.py`, `tests/fixtures/demo_lectures/`, `tools/validation/run_agents.py` | A person as the judge, checklists that can't be misread |
| **Slice 1, M4a** | The Brain's formulas, all plain code: mastery (BKT, F8) with the spec's hand-checked numbers and "mastered" needing a later day; memory (FSRS, F9) with confidence-based ratings and no random fuzz; calibration gap (F10); confusions (F11); both flags act only once seen twice | `learning/bkt.py`, `learning/memory.py`, `learning/calibration.py`, `learning/confusions.py` | Bayesian updating, forgetting curves, calibration, wrapping a library |
| **Slice 1, M4b** | The Brain is stored and kept current: `concept_state` (mastery, memory card, recent answers, overconfidence count) and `confusion`, rebuilt by replaying a concept's answers that still count; every answer and every report verdict rebuilds that concept | `learning/brain.py` (`rebuild_concept`), `learning/models.py`, `learning/repository.py`, `learning/schemas.py`, migrations 0026–0027, `quiz/api.py`, `agents/dispute.py` | Derived data, event replay, injecting time, module boundaries |
| **Slice 1, M5a** | Spaced reviews (F12): the concepts whose memory card is due, ordered confident errors → overconfident → lowest recall, confused pairs side by side, never the same concept twice in a row, and a different question from last time; shown in the web app with the same quiz screen | `learning/queue.py`, `learning/reviews.py`, `learning/api.py`, `quiz/questions.py`, `frontend/apps/web/src/quiz/QuizPanel.tsx` (review mode) | Spacing, interleaving, sorting by several keys, one screen for two jobs |
| **Slice 1, M5b** | The Brain page's plain list (F13): "Learned" (mean mastery) and "Would recall today" (mean recall), Due now, Overconfident, Often confused, Ready to learn next; one endpoint also carries every concept's numbers and links for the 3D view | `learning/summary.py`, `learning/schemas.py` (`BrainSummary`), `GET /v1/courses/{id}/brain`, `frontend/apps/web/src/brain/BrainPanel.tsx` | Open learner models, the knowledge-space fringe, one source for every number |
| **Slice 1, M5c** | The 3D brain (F14): every visual is a number (colour = mastery, glow = recall today, pulse = due, amber ring = overconfident, solid/dashed lines = prerequisites/confusions); procedural brain outline; click or the concept buttons show the same facts as the list; no motion with reduced motion; lazy-loaded; works without WebGL | `frontend/apps/web/src/brain/encoding.ts` (all the meaning), `scene.ts` (three.js drawing), `Brain3D.tsx`, `docs/testing/manual-checklist.md` | Encoding data visually, testing mappings not pixels, code splitting, accessibility, graceful fallback |
| **Slice 1, M6a** | Capture, backend (F1-F3): the capture notice and its acceptance (versioned, timestamped); an empty lecture to capture into; `POST /lectures/{id}/captures` stores tab audio only until a `transcribe_capture` job turns it into a segment for the agents; audio deleted after success or the last failed try; a `Transcriber` port (fake, or local faster-whisper as an optional extra) | `accounts/consent.py`, `capture/` (`api.py`, `transcribe.py`, `transcriber.py`), migration 0028, `courses/repository.py` (`add_segment`) | Consent as data, ports and adapters again, temporary files and `finally`, optional dependencies |
| **Slice 1, M6b** | Capture, extension (F1-F3): the side panel shows the notice and Accept, then Start / Quiz me / Stop for the current tab; the background worker shows a REC badge and runs an offscreen recorder that plays the sound back, closes a segment every 5 minutes or on Quiz me, and uploads it; still no content scripts | `frontend/apps/extension/src/` (`CapturePanel.tsx`, `background.ts`, `offscreen.ts`, `capture/session.ts`, `chrome-api.ts`, `messages.ts`), `public/manifest.json`, `docs/testing/manual-checklist.md` | Chrome MV3 (service worker, offscreen document, tabCapture), message passing, testing around a platform you can't run |
| **Fix: save before answering** | Found by running the manual checklist (27 Nov): the API sent its answer, *then* saved, so a failed save still looked like success (consent "accepted" but not stored; an upload "accepted" but its audio left on disk forever). Now every endpoint saves before it answers (one shared `SessionDep`), and an upload whose save fails deletes its audio | `core/db.py` (`SessionDep`), every `api.py`, `accounts/auth.py`, `capture/api.py`, `tests/api/test_unit_of_work.py`, `tests/api/test_f3_capture.py` | When a request's work is saved, FastAPI dependency scopes, cleaning up after a failure, tests that make the database fail |
| **Deploy prep, D1** | The extension can be built for a real API: `VITE_API_URL` and `VITE_WEB_URL` (in `apps/extension/.env.local`) set where it sends audio and where its link points; the build writes the manifest with that one site as its only host permission, and refuses plain `http://` anywhere but this computer. The manifest moved out of `public/` (copied unchanged) to the app's folder | `frontend/apps/extension/` (`manifest.json`, `src/manifest.ts`, `src/config.ts`, `vite.config.ts`) | Build-time configuration, Vite plugins, origins and host permissions, failing the build early |
| **Capture first in the web app** | Found in the first real test (19 Dec): the web app put the paste box right under the course, so it looked like a transcript was required. The card is now "Add a lecture": it says to open the lecture in Chrome and press Start in the extension, and the paste/upload form (F24, unchanged) sits in a closed "Already have a transcript? Import it" section | `frontend/apps/web/src/courses/ImportForm.tsx`, `ImportForm.test.tsx` | `<details>`/`<summary>` (a closed section with no JavaScript), page order as a signal, tests that open what the user would open |
| **M8a: screenshot storage** | The backend keeps screenshots of the captured tab (F21): a `screenshot` table (lecture, time, auto or manual), the images in an **image store** (a folder now, S3 later) behind a port with a contract suite, and endpoints to upload (consent first, real images only, 2 MB at most), list, show and delete. The capture notice now says screenshots are kept and the video never is, so it has a new version and must be accepted again | `backend/src/vb/capture/` (`images.py`, `models.py`, `repository.py`, `schemas.py`, `api.py`), `accounts/consent.py`, migrations `0029`, `0030`, `tests/api/test_f21_screenshots.py`, `tests/contract/test_image_store_contract.py` | Ports and adapters again, file signatures ("magic numbers"), keys made by the store (path traversal), the order of saving a row and a file, versioned consent |
| **F30: studying across tabs** | At Start the learner chooses one tab or several. Each Start opens a study session; each recorded tab is its own lecture in it. In several-tabs mode a switch is noticed (only the tab's id, never its page: no `tabs` permission) and the panel asks to record it; the icon or the new Alt+Shift+V shortcut (a manifest `commands` entry) grants that tab, the recorder pauses the current tab and records the new one, and a resumed tab continues its lecture's time. The notice has a new version. The recorder was rewritten around one "current recording", which also fixed two race conditions (audio uploaded to the wrong lecture; a stretch lost between recorders) | `backend/src/vb/capture/` (models, schemas, repository, api), `courses/` (models, schemas, repository, api), `accounts/consent.py`, migrations `0043`, `0044`, `tests/api/test_f30_study_sessions.py`; `apps/extension/manifest.json`, `src/offscreen.ts`, `CapturePanel.tsx`, `chrome-api.ts`, `background.ts`, `messages.ts`, `capture/session.ts`, their tests | Chrome's activeTab via a keyboard command, React refs for values a long-lived listener needs, capturing values at the moment they're right (closures), per-object state instead of shared globals |
| **F29c: the study library** | A `library` module with no tables builds, from the other modules, the course's material per exam domain (or per concept without an outline): concepts with mastery, a passage where each was taught, slides from those segments, notes on those lectures, and a question count; each section starts with "Test yourself" (`GET …/practice`, interleaved). Plain-text search covers transcripts, notes and slide text: the screen reader (`screen_reader.v2`) now also copies a slide's visible text (`screenshot.text`) | `backend/src/vb/library/` (schemas, service, api), `courses/repository.py` (`concept_domains`), `capture/` (`set_reading`, `text`), `agents/screen_reader.py`, prompt `screen_reader.v2`, migration `0042`, `main.py`, `tests/api/test_f29_library.py`; `apps/web/src/library/LibraryPanel.tsx` and its test, `quiz/QuizPanel.tsx` (practice mode), `App.tsx` | A read-only module that composes others, query strings in the API client, designing a page around an action (practice first) |
| **F29b: quiz me on my notes** | "Quiz me on this note" queues a `note_questions` job: the Tutor (`tutor_note.v1`) writes 2-3 questions from the note about concepts the course has; the Reviewer checks each quote is in the note and solves it from the quote alone (the note is passed to it as a segment of lines, so the same checks apply); failing ones are dropped. Questions record `item.note_id`, stay out of the lecture's own quiz, join reviews, and have a quiz of their own; feedback says "From your note". A reported note question is judged against the note (unclear if the note was deleted) | `backend/src/vb/agents/note_questions.py`, prompt `tutor_note.v1`, `notes/api.py`, `quiz/` (models, schemas, repository, api), `agents/dispute.py`, `core/jobs/handlers.py`, migration `0041`; `apps/web/src/notes/NotesPanel.tsx`, `quiz/QuizPanel.tsx`; tests `tests/agents/test_f29_note_questions.py`, `tests/api/test_f29_note_quiz.py` | Reusing a checker by adapting the input (a note as "lines"), polling a job from the page, following a new evidence type through every later step |
| **F29a: notes** | A new `notes` module: the learner's own notes on a course or on one of its lectures (optionally at a moment), kept until deleted; write, list (newest first), edit and delete over the API, and a Notes card in the web app that writes on the chosen lecture or the whole course | `backend/src/vb/notes/` (models, schemas, repository, api), migrations `0039`, `0040`, `main.py`, `migrations/env.py`, `tests/api/test_f29_notes.py`; `apps/web/src/notes/NotesPanel.tsx` and its test, `App.tsx` | A new module end to end (table → repository → API → client → page), validating text with `StringConstraints`, checking that a lecture belongs to the course |
| **F28b: asking where a lecture belongs** | When a lecture's first questions are ready, the side panel checks its fit once; if asking is on and it looks different, it asks "Keep it here / Move it to <course> / Move it to a new course" and says where it went. In the web app each captured lecture shows the judge's view and a "Belongs here?" label, and a line counts the judge's false alarms and misses against 20 | `apps/extension/src/CapturePanel.tsx` and its test, `apps/web/src/courses/FitLabel.tsx`, `LecturesPanel.tsx` and its new test, `packages/api-client/src/index.ts` | A React effect that runs once per lecture, mutations that refresh related lists |
| **F28a: does it fit the course? (backend)** | After a captured lecture's first segment, once the course has 10 concepts from other lectures, the Planner scores 0-1 how well it fits (`course_fit.v1`); code applies the 0.5 threshold and stores it on `lecture.fit`. Asking is off (`VB_COURSE_FIT_QUESTIONS`) until measured: the learner labels lectures (`PUT /v1/lectures/{id}/fit-label`) and `GET /v1/quality/course-fit` counts false alarms and misses (20 needed). When asked, `POST /v1/lectures/{id}/fit-answer` keeps the lecture, or moves it to another or a new course: `courses/move.py` merges each concept into a same-named one, moves it whole if only this lecture used it, or copies it; re-points questions, course quizzes and their answers; removes concepts a merge emptied; rebuilds the Brain. No answer is deleted | `backend/src/vb/agents/course_fit.py`, prompt `course_fit.v1`, `agents/pipeline.py`, `courses/move.py`, `courses/` (models, schemas, repository, api), `quiz/repository.py`, `capture/repository.py`, `learning/repository.py`, migration `0038`; tests in `unit/`, `db/`, `agents/`, `api/` named `test_f28_*` | A service that coordinates several modules' repositories, re-pointing references safely, measuring a judge before trusting it |
| **F27: the learner's goal** | A course now stores what you're studying and why (`course.goal`: topic, skill or certificate, optional date, starting level), set when it's created and changeable later (`PUT /v1/courses/{id}/goal`); it shows the days left. The goal is written out as one sentence (`agents/goals.py`) for the Planner (`planner.v3`) and the Tutor (`tutor.v3`, `tutor_fix.v3`): a certificate gets exam-style scenario questions, a skill gets practical ones. With an exam date ahead, reviews put heavier exam domains first (after confident mistakes). The goal is never read by marking or the Brain (a test proves it) | `backend/src/vb/courses/` (models, schemas, repository, api), migration `0037`, `agents/goals.py`, `agents/planner.py`, `tutor.py`, `pipeline.py`, `learning/queue.py`, `reviews.py`, prompts `planner.v3`, `tutor.v3`, `tutor_fix.v3`; `apps/web/src/courses/GoalFields.tsx`, `CoursesPanel.tsx` and its new test | Optional structured data in one JSON column, keeping AI context out of scoring, sort keys with several parts, reusable form components |
| **F26: what is happening, live** | Found in the first full lesson: the learner didn't know what came next, and 13 slide readings ran before the audio was transcribed. The worker now picks transcription and question writing before screenshot reading. The side panel's feed follows each segment to "N questions ready" with an "Open the quiz" link (the web app opens at `?course=…&lecture=…`), and says what each screenshot turned out to be. The web app's Questions card also lists parts still transcribing, silent, or failed (`GET /v1/lectures/{id}/captures`) | `backend/src/vb/core/jobs/repository.py` (`LOW_PRIORITY`, `jobs_for_subject`), `capture/api.py`, `capture/schemas.py`; `apps/extension/src/` (`capture/session.ts` `followQuestions`, `offscreen.ts`, `CapturePanel.tsx`, `messages.ts`); `apps/web/src/` (`selection.ts`, `App.tsx`, `agents/ProgressPanel.tsx`); tests `tests/db/test_f26_job_order.py` and more | Queue priority with `ORDER BY CASE`, following a chain of background steps, deep links with query strings |
| **M9c: course-quiz answers count** | After a screenshot is read, the extension follows its reading; if it's a course quiz worth asking about, the side panel shows its question with "Right first try, no hint" / "Wrong first try" / "Used a hint, retried, or skipped". `POST /v1/course-quizzes/{id}/answers` stores the answer (`course_quiz_answer`, once per quiz) and, for the first two, rebuilds the quiz's concepts. The Brain replays these platform answers with the learner's own, in time order: mastery moves (weighted by `VB_COURSE_QUIZ_WEIGHT`), memory is reviewed (Good or Again), calibration and confusions are untouched. All of it is off (`VB_COURSE_QUIZ_ATTEMPTS=false`) until the screen reader is measured | `backend/src/vb/learning/brain.py`, `quiz/` (models, repository, schemas, api), `capture/api.py`, migration `0036`; `apps/extension/src/` (`capture/session.ts` `followReading`, `offscreen.ts`, `CapturePanel.tsx`, `messages.ts`); tests `tests/db/test_f25_platform_answers.py`, `tests/api/test_f25_course_quiz_answers.py` | Merging two event streams in time order, weighting evidence, feature flags that keep an unmeasured feature off, copying data to keep module boundaries |
| **M9b: measuring the screen reader** | Each screenshot in the web app shows what the screen reader saw and a "Really is" choice (`PUT /v1/screenshots/{id}/hand-label`, stored on `screenshot.hand_kind`). `GET /v1/quality/screen-labels` compares the two: agreement, quizzes found, missed and false, and whether 50 screenshots have been compared (spec F25). The panel shows it in one line | `backend/src/vb/capture/` (models, schemas, repository, api), migration `0035`; `apps/web/src/capture/ScreenshotsPanel.tsx` | Measuring a model against human labels (accuracy, misses, false alarms), why a threshold is decided before looking at results |
| **M9a: reading screenshots** | Every kept screenshot queues a `read_screenshot` job. The screen reader labels it (video, quiz, coding exercise, other; stored on `screenshot.kind`). For a quiz it writes out the question and options; the Reviewer checks each part against the screenshot alone and drops what isn't there; the Planner links it to concepts the course already has. The result is a `course_quiz` row (no concepts: content only). `GET /v1/screenshots/{id}/reading` says what was seen and whether to ask the learner (off for now) | `backend/src/vb/agents/screen_reader.py`, prompts `screen_reader.v1`, `reviewer_quiz_check.v1`, `quiz_concepts.v1`, `capture/` (models, repository, schemas, api), `core/config.py`, `core/jobs/handlers.py`, migrations `0033`, `0034`, `tests/agents/test_f25_course_quizzes.py` | A model that proposes and code that decides (names mapped to known concepts only), checking extracted text against its source, feature flags |
| **M8d: screenshots in the web app** | Under a chosen lecture, "Screenshots" shows each kept screenshot with its time ("added by you" for Add screenshot) and a Delete button that asks "Yes, delete it" first. This is the "kept until you delete them" half of F21 | `apps/web/src/capture/ScreenshotsPanel.tsx` and its test, `App.tsx`, `packages/api-client/src/index.ts` (`Screenshot` type) | Mutations that refresh a list (`invalidateQueries`), confirming in the page instead of a browser dialog, images from the API |
| **M8c: questions from screenshots** | The model layer takes images (each after its label); the claude CLI gets them as one stream-json message. A segment's own screenshots (taken after the previous segment ended, up to its end; at most 8) are shown to the Tutor (`tutor.v2`), which may rest a question on one when the answer is shown, not said. The Reviewer checks the screenshot is real, then solves it from that screenshot alone (`reviewer_blind_image.v1`). The item stores `screenshot_id` (image-based); the quiz feedback shows the screenshot; dispute rates count image questions apart; and a reported image question is judged from its screenshot (`reviewer_dispute_image.v1`), or is unclear if the screenshot was deleted | `backend/src/vb/llm/` (`provider.py` `Image`, all three providers, `service.py`), `agents/screenshots.py`, `tutor.py`, `reviewer.py`, `pipeline.py`, `dispute.py`, prompts `tutor.v2`, `tutor_fix.v2`, `reviewer_blind_image.v1`, `reviewer_dispute_image.v1`, `quiz/` (models, repository, schemas, api), migration `0032`; `apps/web/src/quiz/QuizPanel.tsx`, `api.ts`; tests `tests/agents/test_f21_screenshot_questions.py` and more | Multimodal prompts, versioning a prompt when its behaviour changes, keyword-only parameters (`*`), keeping old replies valid with a default, choosing evidence per question |
| **Fix: say when no speech was heard** | Found in the first real test (19 Dec): a 3.6 s capture had no speech, so no segment and no questions, and nothing said so. Jobs can now record a `result`; the transcription job records whether it heard speech, and `GET /v1/captures/{id}` returns `speech_found`. The recorder follows each uploaded segment until it is transcribed and the panel says "transcribed: questions are on their way", "no speech was heard… Was the video playing?" or why it failed. The recorder page now stays open until the last segment has been followed | `backend/src/vb/core/jobs/` (`result`, `set_result`), migration `0031`, `capture/transcribe.py`, `capture/api.py`; `apps/extension/src/capture/session.ts` (`followCapture`), `offscreen.ts`, `CapturePanel.tsx`, their tests | Polling with a limit, passing a `wait` function so tests don't sleep, a job's result vs its log, expand-only migrations (a new nullable column) |
| **M8b: screenshots in the extension** | The recorder now takes the tab's picture as well as its sound, but records only the audio. Once a second it shrinks the picture to a 64×36 grey thumbnail and keeps a screenshot when enough of it changed since the last one kept, the screen has settled, and 10 seconds have passed. "Add screenshot" keeps one at once. Each is uploaded as WebP (at most 1568 px wide), and the panel counts them | `apps/extension/src/capture/frames.ts` (the change check), `offscreen.ts`, `capture/session.ts`, `CapturePanel.tsx`, `background.ts`, `messages.ts`, their tests | Thumbnails and frame differencing, thresholds you tune with evidence, canvases (`OffscreenCanvas`), media tracks (audio vs video), testing with made-up pictures |
| **Fix: Chrome refused to capture** | Found in the first real test (19 Dec): Start always failed with "Extension has not been invoked for the current page". The icon opened the side panel by itself (`openPanelOnActionClick`), which skips the step where Chrome grants the tab, so no click could ever work. Now the icon's click reaches the worker, which opens the panel; the worker (not the panel) makes the capture id, which Chrome guarantees the offscreen recorder can use; and a refusal reads "Click the Virtual Brain icon while you're on the lecture's tab, then press Start." | `apps/extension/src/background.ts`, `chrome-api.ts`, `messages.ts`, `CapturePanel.tsx`, `capture/permission.ts`, their tests (`background.test.ts` is new) | The activeTab grant, `action.onClicked`, messages with a reply (`return true`), which context may use a stream id, faking a browser API in tests |

Also built: `tools/validation/transcribe.py` (self-test helper: record and transcribe locally with Whisper).

## 3. Concepts to learn

Grouped by topic, roughly in the order you'll need them. "Where" points to our code.

### 3.1 Python

| Concept | In one line | Where |
|---|---|---|
| **Type hints** | `def get_learner(session: Session, learner_id: uuid.UUID) -> Learner \| None` says what goes in and out; mypy checks it | Everywhere |
| **Pydantic models** | Classes that validate data: wrong types fail loudly instead of silently | `accounts/schemas.py`, `llm/schemas.py` |
| **Dataclasses** | Small classes that just hold values | `llm/provider.py` (`ProviderResult`), `llm/prompts.py` (`Prompt`) |
| **Protocol** (structural typing) | "Anything with a `complete(...)` method counts as a provider", without inheriting | `llm/provider.py` |
| **Generics (`TypeVar`)** | `complete(..., schema: type[T]) -> T`: ask for a `HealthCheckReply`, get a `HealthCheckReply` back | `llm/provider.py`, `llm/service.py` |
| **Context managers** | `with ... as session:` guarantees clean-up; `@contextmanager` makes your own | `core/db.py` (`unit_of_work`) |
| **Decorators** | `@lru_cache` (compute once), `@router.get("/me")` (register a route) | `core/config.py`, `accounts/api.py` |
| **Packages and the `src/` layout** | Code lives in `src/vb/`, and tests import the installed package | `backend/src/vb/` |
| **uv and lockfiles** | `pyproject.toml` lists what you need; `uv.lock` pins exact versions so every machine matches | `backend/` |

### 3.2 Web and APIs

| Concept | In one line | Where |
|---|---|---|
| **HTTP** | Requests (GET to read, POST to create…) and status codes (200 OK, 404 not found, 501 not implemented) | `/v1/health`, `/v1/me` |
| **Routes / endpoints** | A URL plus method mapped to a function | `accounts/api.py` |
| **Dependency injection** (`Depends`) | An endpoint *declares* what it needs (a session, the learner); FastAPI builds it per request and tests can swap it | `accounts/auth.py`, `tests/api/test_me.py` |
| **OpenAPI** | A machine-readable description of the API, generated by FastAPI (`/docs` shows it) | Used by `frontend/packages/api-client/scripts/generate.mjs` |
| **API versioning** (`/v1`) | Clients keep working when a future `/v2` changes things | `main.py` |
| **CORS** | Browsers block cross-site calls unless the API allows that site | `main.py`, `tests/api/test_cors.py` |
| **File uploads (multipart/form-data)** | A form body that carries fields and files together; FastAPI reads it with `Form()` and `UploadFile` | `courses/api.py` (`import_uploaded`), `ImportForm.tsx` |
| **Status codes that explain** | 201 created, 404 not found (also for "not yours"), 413 too large, 422 can't process (with a readable `detail`) | `courses/api.py` |
| **202 Accepted and 409 Conflict** | 202: "queued, it will happen soon" (the retry); 409: "not possible in the current state" (retrying a segment that didn't fail) | `agents/api.py` |
| **Shaping what the client sees** | The API returns counts and a log, never question text or keys, so the quiz can't be spoiled from the browser | `agents/schemas.py` (`SegmentProgress`), `tests/api/test_f6_progress.py` |
| **Ownership checks** | Every request for a course checks it belongs to the current learner; someone else's answers 404 so its existence isn't revealed | `courses/api.py` (`_own_course`) |

### 3.3 Databases

| Concept | In one line | Where |
|---|---|---|
| **Tables, rows, columns** | The shape of stored data | `docs/design/database.md` §3 |
| **Primary key** | The unique id of a row (we use UUIDs made in Python) | `core/db.py` (`Entity.id`) |
| **Foreign key** | A column pointing at another table's row (`job_log.job_id` → `job.id`) | `core/jobs/models.py` |
| **Unique constraint** | The database refuses duplicates (`learner.email`) | `accounts/models.py` |
| **Index** | A lookup structure that makes a query fast (e.g. "oldest queued job") | `migrations/versions/0004_*` |
| **Transaction** | A group of changes that all happen or none do: `commit` saves, `rollback` undoes | `core/db.py` |
| **Unit of work** | One transaction per request: all saved together, or all undone | `core/db.py` (`unit_of_work`, `get_session`) |
| **Savepoint** | A transaction inside a transaction; how tests undo everything after each test | `tests/conftest.py` |
| **ORM vs SQL** | SQLAlchemy maps tables to Python classes; it writes the SQL for you | `*/models.py` |
| **Migrations (Alembic)** | Versioned, reviewable scripts that change the database shape, applied in order | `backend/migrations/versions/` |
| **DDL vs DML** | DDL changes the *shape* (CREATE TABLE); DML changes the *data* (INSERT, UPDATE) | Rule P7 in `database.md` |
| **Timezone-aware timestamps** | Store UTC with the timezone, never "naive" local time | `core/db.py` (`utcnow`) |
| **Custom column types (`TypeDecorator`)** | Code that runs on the way into and out of the database for one column type; `UTCDateTime` always stores UTC and always returns a time zone | `core/db.py` |
| **Naive vs aware datetimes** | A "naive" time has no time zone; Python refuses to compare it with an "aware" one. SQLite returns naive times, PostgreSQL aware | `core/db.py`, `tests/unit/test_utc_datetime.py` |
| **SQLite's differences** | Foreign keys are off unless switched on; its driver manages transactions itself unless told not to | `core/db.py` (`_make_sqlite_behave`) |
| **Optimistic claiming (compare-and-set)** | `UPDATE … WHERE status = 'queued'`: only one worker's update can succeed, no locks needed | `core/jobs/repository.py` (`claim`) |

### 3.4 Architecture and design patterns

| Concept | In one line | Where |
|---|---|---|
| **Modular monolith** | One app, split into modules with hard boundaries | `backend/src/vb/<module>/` |
| **Repository pattern** | Only `repository.py` touches a module's tables; everything else uses plain values | Every `repository.py` |
| **Ports and adapters** | An interface (port) plus swappable implementations (adapters): fake, Claude CLI, Anthropic | `llm/provider.py`, `fake.py`, `claude_cli_provider.py`, `anthropic_provider.py` |
| **Append-only log and derived data** | Store every event once (attempts); compute the Brain from it, so it can be rebuilt | `database.md` §3.3–3.4 (built in slice 1) |
| **Pure functions** | Same input, same output, no database or network: easy to test thoroughly | `courses/transcripts.py` |
| **Parsing** | Turning a text format into structured data; real files are messy (byte-order marks, Windows line endings, markup, repeated captions) | `courses/transcripts.py`, `tests/fixtures/transcripts/` |
| **Reference data** | Shared, read-only facts (the exam outline) kept as a data file and loaded by the seed | `courses/skeletons/clf-c02.json`, `seed.py` |
| **Graphs and cycle detection** | Prerequisites form a directed graph; a depth-first search from the new link's target tells whether it leads back (a loop) | `agents/checks.py` (`would_create_cycle`) |
| **Text normalisation** | Reduce text to a comparable form (case, spacing, punctuation, plurals) before comparing | `agents/checks.py` (`normalize_name`, `_words`) |
| **Structural typing (`Protocol`)** | "Anything with `start`, `end` and `text`" fits, without importing or inheriting a class; keeps agents independent of courses | `agents/checks.py` (`Line`) |
| **Orchestration** | One function runs the steps in order and decides what happens next from plain-code results; each agent stays small | `agents/pipeline.py` (`process_segment`, `_review_and_fix`) |
| **Append-only log** | Answers are only ever added, never changed or deleted: they are the evidence the Brain is rebuilt from. A wrong question is handled by excluding an answer (F20), not editing it | `quiz/repository.py` (`record_attempt`, and no update function) |
| **Open learner model** | Showing learners their own model helps them choose what to study (research §6); the page shows the Brain's real numbers, nothing invented for the display | `learning/summary.py`, `brain/BrainPanel.tsx` |
| **The fringe (Knowledge Space Theory)** | "Ready to learn next" = not yet mastered, but every prerequisite is: the edge of what you know, where new learning sticks best | `learning/summary.py` (`ready_next`) |
| **Sorting by several keys** | `sorted(due, key=lambda d: (not d.confident_error, not d.overconfident, d.retrievability))`: Python compares tuples left to right, so the first key decides, and the next only breaks ties | `learning/queue.py` (`order`) |
| **Interleaving** | Mixing topics in one session instead of blocking them; research §2 finds it helps telling similar ideas apart | `learning/queue.py` (`interleave`, `with_confused_partners`) |
| **Consent as data** | What the learner agreed to is stored with the notice's version and the time; a new text gets a new version, and capture asks again | `accounts/consent.py`, `GET/POST /v1/consent` |
| **Clean-up in `finally`** | Code in `finally` runs whether the `try` worked or raised, which is how the audio gets deleted even when transcription fails | `capture/transcribe.py` |
| **Optional dependencies** | `[project.optional-dependencies] capture = [...]`: installed only with `uv sync --extra capture`, and imported only inside the function that needs it, so CI never loads Whisper | `pyproject.toml`, `capture/transcriber.py` |
| **Derived data and replay** | The Brain's tables can always be thrown away and rebuilt by replaying the attempts log in order; nothing in them is the only copy of anything | `learning/brain.py` (`rebuild_concept`), `tests/db/test_f8_f11_brain.py` (rebuilding twice gives the same Brain) |
| **Excluding without editing** | To make an answer stop counting, add a row to `attempt_exclusion` that points at it; the attempt itself never changes, so the history stays true and the exclusion can be explained | `quiz/repository.py` (`exclude_attempts`, `excluded_attempt_ids`) |
| **Unique constraints as a safety net** | The repository avoids duplicates; the database refuses them anyway if a bug slips through | `courses/models.py` (`uq_concept_course_id_normalized_name`), `tests/db/test_f4_concepts.py` |
| **Configuration from the environment** | Behaviour set by `VB_*` variables or `.env`, not code changes | `core/config.py` |
| **Secrets handling** | Keys never in git (`.env` is ignored) or in logs (`SecretStr`) | `.gitignore`, `core/config.py` |
| **Fail-safe defaults** | The app refuses to start in an unsafe setup (prod plus dev login) | `accounts/auth.py` (`check_auth_config`) |

### 3.5 Background work

| Concept | In one line | Where |
|---|---|---|
| **Job queue** | Work is stored as `queued` rows and done later, outside the web request | `core/jobs/` |
| **Worker** | A process that keeps picking up queued jobs | `core/jobs/worker.py` |
| **Polling** | Check every few seconds; simple and reliable at small scale | `worker.py` (`POLL_SECONDS`) |
| **Retries and giving up** | Try up to 3 times, then mark failed with the error | `core/jobs/repository.py` (`fail`) |
| **Crash recovery** | Jobs stuck in `running` too long go back to the queue | `requeue_stale`, `runner.py` |
| **Commit per step** | Save progress as you go, so a crash loses almost nothing | `runner.py` (the `log` function) |
| **Idempotent jobs** | Running a job twice gives the same result: reuse what exists, write the final result last, skip if done | `agents/pipeline.py`, `tests/agents/test_f6_pipeline.py` |

### 3.6 The AI layer

| Concept | In one line | Where |
|---|---|---|
| **Prompts as versioned files** | Prompt changes are reviewable in git; every call records the version used | `llm/prompts/`, `llm/prompts.py` |
| **Structured output / JSON Schema** | The model must answer in a shape we define; anything else is an error | `llm/schemas.py`, `anthropic_provider.py`, `claude_cli_provider.py` |
| **Provider abstraction** | The app talks to "a provider", never to a vendor directly | `llm/service.py` |
| **Cost and quality tracking** | Every call logged: tokens, time, cost, errors | `llm_call` table, `llm/pricing.py` |
| **"AI proposes, code decides"** | Marking, scheduling and the Brain are plain code; the AI only writes and reads text | `product-spec.md` §6.2 |
| **Measuring consistency (Jaccard)** | Two sets agree by "shared items ÷ all items" (1 = identical, 0 = nothing shared); average it over every pair of runs | `agents/stability.py` (`agreement`) |
| **Comparing two prompt versions** | Pin one version, measure; pin the other, measure the same inputs; keep the new one only if it's better. Never overwrite a prompt file: old records keep pointing at it | `VB_LLM_PROMPT_VERSIONS`, `llm/service.py` (`version_for`) |
| **One source of truth** | The answer itself says which prompt version and model made it, so nothing works it out a second time (which could disagree) | `llm/service.py` (`Completion.maker`), `agents/pipeline.py` |
| **Untrusted text in a prompt** | The learner's objection could say "ignore your rules"; it goes in a fenced block, the prompt says never to follow instructions inside it, and code checks run first. The damage is limited anyway: a verdict only affects that learner's own question | `llm/prompts/reviewer_dispute.v1.md`, `agents/dispute.py` |
| **Human in the loop** | A learner's report is the human checking the AI; each one is counted (a "human intervention"), per prompt version | `quiz/repository.py` (`dispute_rates`), `GET /v1/quality/disputes` |
| **Bayesian updating (BKT)** | Start with a belief (P(L)=0.2 "knows it"), update it with each answer allowing for guesses (G) and slips (S), then allow for learning from the attempt (T) | `learning/bkt.py` (`update`) |
| **Forgetting curves (FSRS)** | Each concept has a memory card whose "would you recall it now?" falls every day, more slowly after easy, confident recalls | `learning/memory.py` (`retrievability`) |
| **Calibration** | How sure you feel minus how often you're right; positive means overconfident, the case fluent lectures create | `learning/calibration.py` (`gap`) |
| **Wrapping a library** | Only one file imports `fsrs`; the rest of the app uses our functions, so a version change or a swap touches one place | `learning/memory.py` |
| **Checks that explain** | Every AI suggestion passes a plain-code check that returns its problems in words; an empty list means it passed | `agents/checks.py` |
| **Blind evaluation** | The checker never sees the answer it is checking; agreement then means something | `agents/reviewer.py` (`_blind_solve`), `llm/prompts/reviewer_blind.v1.md` |
| **Evaluating a checker** | Plant known faults among good items; measure how many faults it catches (misses reach learners) and how many good items it flags (false alarms waste work). Improving one often worsens the other | `agents/evaluation.py`, `tests/eval/reviewer_cases.json` |
| **Test data that proves something** | Each planted fault says in advance which check must catch it, and a cheap test proves the data itself is right before the expensive run | `FAULTS` in `evaluation.py`, `tests/eval/test_f6_eval_set.py` |
| **Shuffling and mapping back** | Show options in a random order to remove position bias, then translate the answer back to the original numbering | `agents/reviewer.py` (`random_order`, `order[...]`) |

### 3.7 Testing

| Concept | In one line | Where |
|---|---|---|
| **Test levels** | unit (pure code), contract (every adapter passes the same suite), db (against a real test database), api (HTTP endpoints) | `backend/tests/` |
| **Fixtures** | Reusable test setup (`engine`, `session`, `client`) | `tests/conftest.py`, `tests/api/test_me.py` |
| **Test isolation** | Each test runs in a transaction that's rolled back, so tests never affect each other | `tests/conftest.py` |
| **Test doubles** | A fake that behaves like the real thing (fake model, fake server) | `llm/fake.py`, `MeCard.test.tsx` |
| **Scripted test doubles** | A fake that plays the other side of a whole conversation in order, so a complex flow is tested without the real AI | `llm/fake.py`, `scripted_run()` in `test_f6_pipeline.py` |
| **Contract tests** | One suite every implementation must pass | `tests/contract/test_llm_provider_contract.py` |
| **Fail fast on bad configuration** | A typo in a setting stops the program at startup with a clear message, instead of quietly doing something else | `check_prompt_pins` in `main.py`, `worker.py`, `run_agents.py` |
| **A long run survives one failure** | Record a failed run as missing and carry on; report how many were scored | `run_planner` in `run_agents.py` |
| **Command lines go through a shell** | On Windows an npm tool is a `.CMD` file run by `cmd.exe`, which cuts a command line at a line break: pass long or multi-line text in a file or on stdin, never as an argument | `llm/claude_cli_provider.py`, `tests/unit/test_claude_cli_command.py` |
| **Opt-in expensive tests** | Real-model tests only run when you allow them | `VB_RUN_CLI_TESTS`, `VB_RUN_PAID_TESTS` |
| **Tests from the spec** | Acceptance criteria become tests, named after the feature (`test_f15_…`) | `tests/db/test_f15_jobs.py` |

### 3.8 Tools

| Concept | In one line | Where |
|---|---|---|
| **Git branches and commits** | Small, reviewed commits on `docs/rebuild-plan`, each with a clear message | `git log` |
| **Docker** | **Image** (a packaged program), **container** (a running image), **volume** (data that survives), **port mapping** (`5434:5432`) | `compose.yaml` |
| **Linter, formatter, type checker** | ruff and ESLint (mistakes), ruff format and Prettier (layout), mypy and tsc (types) | `pyproject.toml`, `frontend/eslint.config.js` |
| **Processes and subprocesses** | A program starting other programs, reading their output, stopping their whole tree | `tools/dev.py` |
| **Idempotent scripts** | Safe to run again and again with the same result | `seed.py` |
| **Continuous integration (CI)** | GitHub runs every check on a fresh machine for each push; a red ✗ shows what broke | `.github/workflows/ci.yml` |
| **CI jobs, steps, services** | Jobs run in parallel on separate machines; steps run in order; a *service* is a helper container (our PostgreSQL) | `ci.yml` |
| **Lockfile-exact installs** | `uv sync --frozen` and `npm ci` install exactly what the lockfile says, or fail | `ci.yml` |
| **Drift checks** | Regenerate a generated file and fail if it differs from the committed one | `ci.yml` (`api-drift`) |

### 3.9 Frontend

| Concept | In one line | Where |
|---|---|---|
| **TypeScript** | JavaScript with types; strict mode catches mistakes early | `frontend/tsconfig.base.json` |
| **React components and props** | Functions that return UI; props are their inputs | `packages/ui/src/Card.tsx` |
| **Hooks** | Functions like `useQuery` that give a component data and state | `packages/ui/src/MeCard.tsx` |
| **TanStack Query** | Fetching with caching, loading and error states handled for you | `MeCard.tsx`, `apps/web/src/main.tsx` |
| **Vite** | Dev server (instant reload) and bundler (production build) | `apps/*/vite.config.ts` |
| **Tailwind CSS** | Styling with small classes like `rounded-xl p-6` | `Card.tsx`, `index.css` |
| **npm workspaces (monorepo)** | Several packages in one repo, sharing code and tools | `frontend/package.json` |
| **Code generation** | Types written by a script from the API, so frontend and backend can't drift apart | `packages/api-client/scripts/generate.mjs` |
| **Component tests (RTL + jsdom)** | Render a component in a simulated browser and check what a user would see | `MeCard.test.tsx` |
| **Forms and mutations** | `useState` holds what the user typed; `useMutation` sends it; `invalidateQueries` refreshes lists afterwards | `ImportForm.tsx`, `CoursesPanel.tsx` |
| **Two-step UI state** | `confidence === null` shows the confidence buttons; once chosen, the options appear and the choice can't be changed | `quiz/QuizPanel.tsx` |
| **Injecting a clock** | The component takes `now()` as a prop (real clock by default), so a test can say "shown at 1 s, answered at 8.5 s" without faking the browser's clock for React too | `QuizPanel.tsx`, `QuizPanel.test.tsx` |
| **Meaning separate from drawing** | `encoding.ts` decides what every colour, glow and line means (pure, tested); `scene.ts` only draws it with three.js. A test of pixels would be fragile; a test of meaning is exact | `brain/encoding.ts`, `brain/encoding.test.ts` |
| **Code splitting (`lazy`)** | `lazy(() => import("./Brain3D"))` puts three.js in its own file, downloaded only when the 3D view is shown | `brain/BrainPanel.tsx` |
| **Graceful fallback** | If WebGL fails, catch it and show the list and buttons; the 3D view is optional by design | `brain/Brain3D.tsx` |
| **Build-time configuration** | `import.meta.env.VITE_…` values are written into the built files by Vite; changing one means building again. Only `VITE_`-prefixed values reach the code, so other secrets in `.env` files never end up in the browser | `apps/extension/src/config.ts`, `apps/web/src/api.ts` |
| **Vite plugins** | Small objects with hooks Vite calls while building; ours uses `generateBundle` to add a file (`this.emitFile`) to the output | `apps/extension/vite.config.ts` (`manifest`) |
| **Chrome MV3 pieces** | Side panel (the UI), background service worker (always there, no audio), offscreen document (a hidden page that can record); they talk by messages | `frontend/apps/extension/src/` (`messages.ts` has every message) |
| **Testing around a platform** | Keep Chrome calls in one thin file (`chrome-api.ts`) and mock it; put the logic (segment timing, uploads) in plain functions; what's left goes on a manual checklist | `CapturePanel.test.tsx`, `capture/session.test.ts`, `docs/testing/manual-checklist.md` |
| **Polling that stops** | `refetchInterval` asks again every 2 s only while a segment is queued or running; then it stops | `agents/ProgressPanel.tsx` (`pollEvery`) |
| **Refreshing related data** | When a segment finishes, invalidate the concepts query so that list catches up too | `ProgressPanel.tsx` (`useEffect` + `invalidateQueries`) |
| **Test clean-up** | Without `cleanup()` after each test, rendered components pile up and later tests find duplicates | `src/test-setup.ts` |

### 3.10 Chrome extensions

| Concept | In one line | Where |
|---|---|---|
| **Manifest V3** | The file declaring what an extension is and may do | `apps/extension/manifest.json` (the base); the build adds the API's site |
| **Service worker** | The extension's background script (wakes on events) | `apps/extension/src/background.ts` |
| **Side panel** | A page docked beside the website you're on | `sidepanel.html`, `sidepanel.tsx` |
| **Permissions and host permissions** | What the extension may use, and which sites it may call. A host permission names an **origin** (scheme + host + port, e.g. `https://api.example.com`), so `/*` after it means "any path on that site" | `manifest.json`, `src/manifest.ts` |
| **Content scripts** (we have none) | Code injected into web pages. We avoid them so we never read course pages | `manifest.test.ts` |
| **activeTab grant** | Chrome gives an extension a tab only when you invoke it there (click its icon, a shortcut, its menu). Reloading or leaving the page takes it back. `tabCapture` needs it | `background.ts` (`action.onClicked`) |
| **Messages with a reply** | `runtime.sendMessage` returns the listener's answer. A listener that answers later must `return true`, or Chrome closes the channel first | `background.ts` ("stream-id"), `chrome-api.ts` |

## 4. Decisions made, with alternatives

| Date | Decision | Alternatives considered | Why this one | Revisit when |
|---|---|---|---|---|
| 17 Nov | Research first; every feature traces to research | Build first, research later | You asked for useful, not gimmicky | — |
| 17 Nov | Rebuild beside the old app, old app in `legacy/` | Bend the old orchestrator into the new product | Little shared code; the old app keeps working for demos | — |
| 17 Nov | Modular monolith | Microservices; one big module | Clear boundaries without running many services | Many teams or very different scaling needs |
| 17 Nov | Python + FastAPI | Django, Node/TypeScript backend | Whisper, FSRS and the Anthropic SDK are Python-first; typed; OpenAPI built in | — |
| 17 Nov | Dynamic engine, focused AWS launch | Fully dynamic; fully curated | Exam skeleton reduces AI mistakes; concrete promise | After the first launch |
| 17 Nov | Anthropic API in production, model per job | Bedrock (no in-Region Claude in eu-north-1), Gemini, OpenAI, Chinese models (data residency) | Quality; checks catch errors; data stays in adequate jurisdictions | Measured accuracy or cost says otherwise |
| 18 Nov | Claude CLI for development | Wait for an API key | No key yet; free; tested | When the API key arrives |
| 17 Nov | Tab audio + local Whisper for transcripts | Reading platform captions (terms forbid); Amazon Transcribe (paid plan only) | Works everywhere, data stays local | Legal advice; paid plan |
| 18 Nov | SQLAlchemy 2.0 ORM + Alembic, with portability rules | Plain SQL (psycopg), SQLAlchemy Core, SQLModel | Your choice; switching databases stays a setting | Complex queries or a database change |
| 18 Nov | PostgreSQL locally; Aurora DSQL proposed for production | RDS (+ NAT ~$34/mo), Aurora Serverless v2 (15 s wake-up), DynamoDB | Free tier, no private network needed | Stage 3 deployment decision (open) |
| 18 Nov | One table change per migration; never drop columns | Free-form migrations | DSQL limits; also the safest way to change live data | — |
| 18 Nov | Job queue in Postgres locally; SQS + Lambda planned in AWS | Celery + Redis; always-on worker | Simple locally; pay-per-job in AWS | Volume grows |
| 18 Nov | Optimistic claim (`WHERE status = 'queued'`) | `SELECT … FOR UPDATE SKIP LOCKED` (PostgreSQL-only) | Portable, DSQL-friendly | — |
| 18 Nov | Fake model as the default provider | Always call a real model | Tests are free and repeatable | — |
| 18 Nov | Dev login now, Cognito later behind one file | Build real login now; no login until stage 3 | Every feature knows "who" from day one, at no cost | Stage 3 |
| 18 Nov | React + TypeScript + Vite + TanStack Query + Tailwind | Svelte, Vue; hand-written fetch; CSS modules | Most common skills; typed; consistent | — |
| 20 Nov | Generated API client (openapi-typescript + openapi-fetch) | Hand-written client, orval | Front and back can't drift apart | — |
| 20 Nov | Plain Vite for the extension, hand-written manifest | WXT framework | You can see every piece | Extension grows complex or goes cross-browser |
| 20 Nov | CORS for the web app only | Also the extension | `host_permissions` already lets the extension call the API; stricter | — |
| 21 Nov | Database in Docker, everything else run natively by `tools/dev.py` | Everything in Docker Compose | Claude CLI works; lighter on memory | Stage 3 (containers needed for Lambda) |
| 17–19 Nov | Ports 5434 for our database | 5432/5433 | Two local PostgreSQL installs already use them | — |
| 21 Nov | CI on GitHub Actions, on the fork | AWS CodeBuild, no CI | Free allowance, standard, lives next to the code | — |
| 21 Nov | Run the backend tests on PostgreSQL **and** SQLite in CI | PostgreSQL only | Proves the portability rules (P12) instead of trusting them | — |
| 21 Nov | `UTCDateTime` column type | Store naive UTC everywhere; SQLite-only workaround | Same behaviour on every database, no migration needed, naive times refused | — |
| 21 Nov | One `create_db_engine` for app, tests and migrations | Each creating its own engine | Every place gets the same database behaviour (e.g. SQLite foreign keys) | — |
| 21 Nov | Slice 1 order: transcript import first, browser capture last | Capture first (original design) | The whole learning loop works before the hardest part | — |
| 21 Nov | Segments: ~5 minutes at a sentence end (timed), ~700 words (untimed); short leftovers merge | Fixed-size chunks; one segment per lecture | Matches interpolated testing (research §2) and decision D1 | Real lectures show otherwise |
| 21 Nov | Exam outline stored as a JSON data file, typed from AWS's official documentation | Hard-coded in Python; fetched live | Reviewable, versioned, no network at runtime | AWS publishes a new exam version |
| 21 Nov | Two import endpoints: paste (JSON) and upload (multipart) | One endpoint taking both | Each is simple to read and test | — |
| 21 Nov | Another learner's course answers 404, not 403 | 403 Forbidden | Doesn't reveal that the course exists | — |
| 21 Nov | A question's timestamps come from finding its quote in the transcript | Trusting the times the model writes | The model can't point at the wrong moment; one less thing to check | — |
| 21 Nov | Concept names matched by simple rules (case, spacing, plurals) | A synonym list; asking the model; embeddings | Explainable and testable; enough until real lectures show duplicates | The M2c real run shows duplicates such as "EC2" vs "Elastic Compute Cloud" |
| 21 Nov | Quotes match whole words, ignoring case, spacing and punctuation | Exact characters; fuzzy matching | Exact is too strict for small model slips; fuzzy could accept words never said | — |
| 21 Nov | Checks return a list of problems in plain words | True/False; raising an error | The Reviewer can log the reason and send it back to the Tutor for the fix | — |
| 21 Nov | `distractor_concepts` has one entry per option (null for the key) | One entry per wrong option only | A wrong answer looks up its concept directly by the chosen option's number | — |
| 21 Nov | One job per segment, queued in the same transaction as the lecture | One job per lecture; queue after commit | A failure retries one segment only; a lecture never exists without its jobs | — |
| 21 Nov | Handlers get a `JobContext` (session, job ID, log) | Passing more arguments one by one; a global session | One object that can grow; agents can save work and link AI calls to the job | — |
| 21 Nov | The blind solve uses the same model as the Tutor, in a separate call with shuffled options | A cheaper model; seeing the options in the Tutor's order | A weak solver drops good questions; order could leak the key's position | The M2c run shows the solver is too lenient or too strict |
| 21 Nov | Code checks run before the blind solve, which is skipped if they fail | Always calling the model | Saves a call on questions that can't pass anyway | — |
| 21 Nov | Dropped questions are stored (status `dropped`), with their review story | Throwing them away | They are the evidence for the Reviewer's quality bar (M2c) | — |
| 21 Nov | Agent output schemas have no length limits; code checks them | Limits in the schema | A limit in the schema makes a bad answer a failed call; in code it is a flag the Tutor can fix, and not every provider supports every limit | — |
| 21 Nov | `job_log.seq` numbers each job's lines | Relying on `created_at` | The Windows clock gave only 62 distinct values in 200,000 readings, so lines could swap | — |
| 21 Nov | Text with "mm:ss - mm:ss" lines keeps those times; each sentence gets its paragraph's range; titles are dropped | Treating it as plain text; spreading times across words | F24 says times are kept when the file has them; finer times would be invented | A format where titles were spoken |
| 21 Nov | The evaluation set is written in our own words, 24 questions, each planted fault twice | Using course questions; one example per fault | Committable; one example could pass by luck | The real run shows a fault type we didn't plan for |
| 21 Nov | The evaluation scores the Reviewer's first verdict, without the fix step | Scoring the whole pipeline | Measures the checker itself; the fix step is tested by the lecture runs | — |
| 21 Nov | Concept stability is measured before the Planner prompt is changed (M2d); v2 (coarser concepts) was tried and not kept: it covered every concept but its names agreed less (0.754 vs 0.891) | Changing the prompt on a hunch; keeping v2 for its coverage | The research has no finding on concept size; the rule agreed beforehand was "keep only if the numbers improve" | Reuse inside one course turns out unstable too |
| 21 Nov | `complete()` returns the prompt version and model it used (`Completion`) | Working the version out again where it is stored (`made_by`) | A new prompt file appearing mid-run could make the two disagree (found in review) | — |
| 21 Nov | Prompt pins are checked at startup | Ignoring unknown pins | A typo silently compared v2 with itself (found in review) | — |
| 22 Nov | M2 closed without a natural flag on a real lecture | Running more lectures until one flags | 4 lectures, 12 questions, 0 flags; the fix loop is proven by tests and the evaluation set; the M3 audit looks again | The audit finds bad live questions |
| 23 Nov | Record in an offscreen document, started from the side panel's Start click | Recording in the side panel; `chrome.tabCapture.capture` | Closing the side panel would stop a recording in it; MV3 service workers can't record; the click is the gesture Chrome requires | Chrome changes its capture APIs |
| 23 Nov | Each Start makes a new lecture to capture into | Choosing an existing lecture | Segment times start at 0 for each capture; simplest correct choice | Learners want to resume one lecture |
| 23 Nov | The quiz stays in the web app; the side panel links to it | Moving the quiz into the side panel now | The quiz component lives in the web app; moving it is a refactor with no new learning value yet | The M7 test shows switching windows gets in the way |
| 23 Nov | Captured audio is kept between failed tries and deleted after success or the last try; after that the learner captures that part again | Deleting after every failure (no retry possible); keeping it until a manual retry | F3 asks for both "deleted including on failure" and "a retry": up to 3 automatic tries, then privacy wins | — |
| 23 Nov | The capture notice is versioned; only the current version can be accepted | One "accepted" flag | If what is captured changes, the learner must see and accept the new text | — |
| 23 Nov | Local faster-whisper as an optional extra; the default transcriber is the fake | Amazon Transcribe; always installing Whisper | Transcribe is Paid-plan only and batch-only in eu-north-1; Whisper is heavy and CI doesn't need it | Deployment (Whisper on the server) |
| 23 Nov | A capture's id is its transcription job's id | A separate capture table | The job already holds the status, error and lecture; no audio data needs a table | Captures need more than status |
| 27 Nov | Every endpoint gets its session from one `SessionDep` with `scope="function"`, so changes are saved before the response is sent | FastAPI's default (save after the response); committing by hand in each endpoint | With the default, a failed save is invisible to the caller. FastAPI shares a dependency within a request only when its scope matches, so `auth.py` and the endpoints must use the same declaration, or one request gets two sessions (a test checks this) | — |
| 27 Nov | The capture upload saves its job itself and deletes the audio if that fails | Leaving clean-up to a sweep of old files (exercise 44) | Without a saved job nothing would ever transcribe or delete the file, and the notice promises audio is never kept; the sweep is still worth having for a hard crash | — |
| 22 Nov | three.js from npm, lazy-loaded | The hackathon's bundled `three.min.js` | Typed, versioned with the lockfile, and kept out of the main bundle (544 kB chunk vs 281 kB page) | — |
| 22 Nov | Nodes placed by a Fibonacci sphere inside an ellipsoid with a fissure | A force layout; a 3D brain model | Deterministic (no reshuffle on refresh), no licence questions, cheap | Clusters by lecture are wanted (design §10 lobes) |
| 22 Nov | Every concept is also a button under the canvas | Only clicking in 3D | Keyboard and screen-reader access, and a way in when WebGL is missing | — |
| 22 Nov | "Learned" and "Would recall today" average only concepts met (answered); none met shows a sentence, not 0% | Averaging over every concept | Unmet concepts have no evidence; 0% would claim something false | — |
| 22 Nov | "Ready to learn next" only lists concepts that have prerequisites, all mastered | Also every unmastered concept without prerequisites | Otherwise nearly everything is "ready" and the list stops guiding | Courses where most concepts have no links |
| 22 Nov | Every 3D node is the same size | Size by "how much of the lecture teaches it" (design §10) | Time per concept isn't stored (the Planner's cited lines aren't kept); a size from nothing would be decoration (research §6) | Store cited lines per concept |
| 22 Nov | A concept is due when its FSRS card's due time has passed; never-answered concepts aren't reviews | A fixed schedule (1, 3, 7 days) | FSRS already models forgetting per concept; new material belongs to the lecture quiz | — |
| 22 Nov | One question per due concept per review session; a confirmed confused partner joins even if not due | Every live question of every due concept | Short sessions; discrimination practice needs the pair together (research §2) | Sessions feel too short |
| 22 Nov | Reviews reuse the quiz screen (`reviewCourseId`) and the quiz's question shape | A separate review screen | Same feedback, confidence-first and "This is wrong" everywhere | — |
| 22 Nov | Rebuild a whole concept from its answers on every answer | Update the state step by step | Same result whether it's the 1st or 1,000th answer, and exclusions just work; a concept has few answers, so it's cheap | Concepts get hundreds of answers each |
| 22 Nov | A concept with no counting answers has no state row | A row left at P(L)=0.2 | "The Brain knows nothing about it" is the truthful state | — |
| 22 Nov | The learning module asks the quiz repository for answers | Joining quiz tables from the learning repository | Rule P2: only a module's repository touches its tables | — |
| 22 Nov | FSRS fuzzing off, and a fixed card id | The package defaults (random fuzz, a clock-based id) | The Brain is rebuilt from the attempts log, and a rebuild must give the same result | — |
| 22 Nov | "Later calendar day" uses UTC days | The learner's local time zone | No time zone is stored yet; UTC is consistent | Learners near midnight UTC see odd results; add a time zone with accounts (stage 3) |
| 22 Nov | The overconfidence flag must be seen on two checks **in a row**; one normal check resets it | Counting every time it was ever flagged | An old spell of overconfidence shouldn't keep a concept flagged after it has recovered | — |
| 22 Nov | Confidence → rating: ≤ 0.25 Hard, ≤ 0.6 Good, else Easy (wrong → Again) | Ignoring confidence | Spec F9; a confident right answer means stronger memory | Refit with data |
| 22 Nov | The audit is marked by a person; the tool only writes and scores the checklist | Letting the model grade its own questions | AI grading AI hides the mistakes we're looking for | — |
| 22 Nov | Audit lectures are our own, not the course's | Auditing DataCamp lectures | Reading answers spoils them; the M7 learning test needs questions never seen | — |
| 22 Nov | Both boxes ticked is an error; the bar only passes once every question is marked | Counting whatever is marked | A slip can't pass as correct; 100% of 3 marked isn't an audit of 20 | — |
| 22 Nov | A reported question leaves your quiz while it is checked | Keep showing it | An answer to a disputed question wouldn't count anyway | — |
| 22 Nov | AI-wrong cases are exported for a person to rewrite, not added to the evaluation set automatically | Writing them into `reviewer_cases.json` | They contain course text, which is never committed; a running app shouldn't edit the repo | — |
| 22 Nov | The dispute Reviewer sees the marked answer (not blind) | A blind re-solve | It must judge whether the *marked* answer is right, with the objection as evidence | Disputes turn out biased towards the key |
| 22 Nov | Options shuffled each time a question is shown; each keeps its own number | A fixed order | The learner can't learn a position, and a Tutor habit of placing the key is hidden | — |
| 22 Nov | The answer, quote and times are only sent after answering | Sending everything with the question | The browser can't spoil the quiz | — |
| 22 Nov | Confident error = wrong while "Sure", shown with stronger feedback | Treating all errors the same | Hypercorrection (research §2): confident errors are the most likely to be fixed by feedback | — |
| 21 Nov | `job.subject` ("segment:<id>") to find a segment's job | Searching the JSON payload; a `job_id` column on segment | JSON queries differ between databases (P6); a generic subject works for any future job kind | — |
| 21 Nov | Retry re-queues the same job with fresh attempts, keeping the last error until it succeeds | A new job per retry | One job per segment keeps the log in one place | — |
| 21 Nov | Concepts are listed under the lecture that first taught them | Every lecture that mentions them | Matches `first_segment_id`; per-lecture mentions aren't stored yet | Learners want "everything this lecture covered" |
| 21 Nov | The claude CLI gets its system prompt in a file (`--system-prompt-file`) | Removing line breaks from prompts; putting the system prompt in the user message | Keeps prompts as written; works on every platform | — |
| 30 Nov | Deploy to **one server** (option B): the same containers as local development on one EC2 server in eu-north-1 | A: serverless (Lambda, SQS, DSQL); C: ECS Fargate, RDS, load balancer | The code runs as it is (API and worker share the disk where audio waits; the jobs table stays); fastest way to use it on DataCamp; about $15–25/month (estimate, to check with AWS pricing before deploying) | Credits run low, or more learners than one server handles |
| 30 Nov | Log in with **Amazon Cognito** before anything is deployed | A personal access token (one secret, single user) | The agreed plan (spec F1); one sign-in for the web app and the extension; ready for other users | — |
| 30 Nov | The extension's manifest is written by the build, with the API's site as its only host permission | A hand-edited manifest per address; `<all_urls>` | The code and the manifest can't disagree, and the extension can still reach only our API | — |
| 30 Nov | The build refuses a plain `http://` API address except `localhost` / `127.0.0.1` | Allowing any address | Audio and (soon) login tokens would cross the internet unencrypted; failing the build is the earliest place to catch it | — |
| 30 Nov | No zip of the extension yet: load the built `dist/` folder | A `package` script that zips `dist/` | For personal use Chrome loads the folder; a zip only matters for the Chrome Web Store, which waits for the legal check (stage 4) | Publishing to the Chrome Web Store |
| 19 Dec | The web app leads with capture; import is a closed `<details>` section in the same card | Removing import from the web app; a separate capture card above it; tabs ("Capture" / "Import") | Import is agreed (F24) and still useful, so it stays one click away; one card is one place to add a lecture; `<details>` is built into the browser, keyboard-accessible, and needs no state | Learners still miss the extension, or import becomes the main way in |
| 19 Dec | The worker opens the side panel and makes the capture id; `openPanelOnActionClick` is set to `false` explicitly | Keep the panel opening by itself and explain the error; open the panel per tab (`sidePanel.setOptions` with a `tabId`) | The only way Chrome grants the tab is a click that reaches the worker; Chrome remembers the old setting across updates, so leaving it out isn't enough; Chrome's docs guarantee a worker-made id can be used by the offscreen page, not a panel-made one | The panel shows Start on tabs it can't capture often enough to annoy: then make it per tab |
| 20 Dec | Several tabs are recorded one at a time: choosing a tab pauses the other | Record all chosen tabs at once | The spec's fallback works whatever Chrome allows; recording at once waits for the Chrome test | The test shows Chrome allows it |
| 20 Dec | Every Start opens a study session, even in one-tab mode | Only in several-tabs mode | One rule, and a later "what did I study today" view needs it either way | — |
| 20 Dec | Search is plain text in Python over the course's material | SQL `LIKE` on each table; a vector index (search by meaning) | Transcripts are JSON, whose queries differ between databases (rule P6), and one learner's course is small; meaning search waits until the production database is checked (research §12.4) | A course grows too big to scan, or learners want meaning search |
| 20 Dec | The library is a module with no tables of its own | Put it in `courses` | It reads five modules; keeping it apart keeps each module's repository its only door (rule P2) | — |
| 20 Dec | Note questions have no fix step: a flagged one is dropped | The Tutor fixes it once, as for lectures | The spec asks for the Reviewer's check only; the learner can edit the note and ask again | Too many are dropped |
| 20 Dec | A note question's segment is the concept's first segment | Make `item.segment_id` nullable | No change to an existing column (rule P8); every question still has a place in a lecture for "rewatch" and ownership | — |
| 20 Dec | Moving a lecture: merge into a same-named concept, else move it whole if nothing else uses it, else copy | Always copy; always move; ask the learner per concept | Keeps the target course free of duplicates, never takes a concept the old course still uses, and asks nothing extra | Learners find merged concepts wrong: add a review |
| 20 Dec | The fit judge runs even while asking is off | Run it only when asking is on | Its false alarms can only be measured if it runs; it's one call per captured lecture | — |
| 20 Dec | The goal is one JSON column on `course` | Four columns; a separate `goal` table | Read whole and never filtered on, so one migration and no joins; JSON is a generic type (rule P3) | We need to filter or report on goals |
| 20 Dec | New Planner prompt is `planner.v3`, not v2 | Reuse the number v2 | `planner.v2` was M2d's rejected trial (its calls are in `llm_call`); a new number keeps the records unambiguous | — |
| 20 Dec | With an exam date, review order is: confident mistakes, overconfident, heavier exam domain, then lowest recall | Exam weight first; weight × forgetting | Correcting confident mistakes matters most (research §2); a simple, testable order; the spec asked for domain weight | M7 shows a better mix |
| 20 Dec | Job priority by kind in the query (`ORDER BY CASE kind…`), screenshot reading last | A `priority` column; a second worker for screenshots | No migration and standard SQL (rule P6); a second worker would need more memory on this laptop | Several kinds need different priorities: add a column |
| 20 Dec | Several-tabs mode is the learner's choice; on a switch the panel asks, and the learner answers with the icon or Alt+Shift+V | Record every tab automatically; a Yes button in the panel; the `tabs` permission to see which site | Chrome grants a tab only after the icon or a shortcut (research §12.5); seeing *that* a tab changed needs no permission, so pages and addresses stay unread | Chrome lets a panel click grant a tab |
| 20 Dec | "Does this fit the course?" judges meaning, waits for 10 concepts, and stays off until false alarms are measured | Match concept names; ask on the first slide | Concept names were only 51% stable on a real lecture (M2d); a new course has nothing to compare with | The measured false-alarm rate is low |
| 20 Dec | The study library leads with "Test yourself", and notes can become questions | A notes page to reread | Reviewing notes helps most by self-testing; rereading is low-value (research §2, §12.4) | — |
| 20 Dec | The goal is asked once (what, why, date, level) and shapes questions and review order, never scores | No goal; a long questionnaire | Goal setting helps, modestly (research §12.6); short to answer; AI rule 1 keeps scores in code | — |
| 19 Dec | A platform answer moves mastery by a weighted step, p + w·(BKT(p) − p), with w = 1 by default | A separate BKT with its own guess/slip for platform answers; counting them only for memory | One clear setting the spec asked for, refit from data in M7; separate parameters would need data we don't have yet | M7 data shows platform answers predict worse or better than ours |
| 19 Dec | The learner says how a course quiz went (three buttons) | Read hints and retries from the screen | Research §11.2: the screen can't reliably show a first try; one click is certain | — |
| 19 Dec | The screen reader is measured with quizzes found / missed / false, not accuracy alone | Accuracy only | Most screenshots are slides, so a reader that never says "quiz" could still score high; misses and false quizzes are what matter for asking the learner | — |
| 19 Dec | Every screenshot is read in the background worker (1 model call; 3 for a quiz) | Read only on demand; read only screenshots taken during silence (research §11.3's cheap filter) | Simple, and quizzes must be found to be measured; about $0.0016 per screenshot with Haiku (research §11.5) | The worker falls behind, or cost matters: add the silence filter |
| 19 Dec | A course quiz is kept even if its screenshot is deleted | Delete it with the screenshot | It is course content (text), like a transcript that outlives its audio; the learner's answers to it (M9c) need it to stay | The learner wants "delete" to remove derived text too (F16) |
| 19 Dec | Deleting a screenshot is confirmed in the page ("Yes, delete it" / "Cancel") | The browser's `confirm()` dialog; no confirmation; an undo | `confirm()` blocks the page and can't be styled or tested well; deleting can't be undone, so one extra click is worth it; undo would need soft deletes | — |
| 19 Dec | An image question's blind solve sees the screenshot only, not the Tutor's quote | Show the quote too; check the quote's words against text read from the image (OCR) | The spec says "the screenshot alone": the check must not lean on the writer's own reading; OCR would add a dependency and still miss diagrams | Image questions show a high dispute rate |
| 19 Dec | Images reach the claude CLI as stream-json | Describe each screenshot in text first (as Yu et al. did), then send text only | Tested by hand and in the contract suite: the CLI reads images directly, so no extra step or lost detail | — |
| 19 Dec | The extension asks every 5 s (up to 15 min) whether a segment is transcribed | Server push (WebSocket or server-sent events); reading the job log for "no speech found" | Polling is simple and the API already answers `GET /v1/captures/{id}`; a log line is text for people, a result is data for code | Many learners at once (stage 3): push instead |
| 19 Dec | Keep a screenshot when ≥0.5% of a 64×36 grey thumbnail changed clearly, the screen has settled (<5% changed in the last second), and 10 s have passed | Compare whole frames pixel by pixel; a similarity score (SSIM); ask a vision model every few seconds | Frame differencing is the standard cheap method (research §11.1); cells absorb noise and cursor moves; "settled" skips transitions and talking heads; a model every few seconds would cost far more | The M8b checklist or M7 shows too many or too few screenshots |
| 19 Dec | Screenshots: images in an image store (folder now, S3 later), rows in the database; the store makes the keys | Images in the database (a binary column); the caller names the file | Databases are slow and costly for big files, and DSQL limits row size; a key the caller can't choose can't point outside the folder (`../`) | Deploy (stage 3): add the S3 adapter, same contract suite |
| 19 Dec | Screen content: keep a **screenshot when the screen changes**, until the learner deletes it; never keep the video. Course quizzes count only as a first try without a hint, confirmed in the side panel, never for calibration (F21, F25, research §11) | B: keep the full video until deleted; C: use screenshots, then delete them; read quiz answers from the screen | Transcript plus nearby slides gave the best questions; a kept video copies the course (DataCamp terms §4.1) and carries audio ("never audio"); answers after hints or retries are weak evidence, and the screen can't reliably show a first try | Detection accuracy (50 labelled screenshots) or the legal check says otherwise |

Planned but not yet decided: cold start, pricing (see `docs/design/tech-stack.md` §6 and `product-spec.md` §6.5).

## 5. Things that went wrong and what they teach

Real mistakes from this project, kept because each one is a lesson.

| What happened | Lesson |
|---|---|
| I wrote "six agents" in the pitch; the code has five (the Brain is memory, not an agent) | Check claims against the code before saying them |
| The research doc said "store JSON as text" for DSQL; DSQL had since added JSON support | Facts about cloud services go stale: check current docs |
| Our database on 5433 clashed with a local PostgreSQL ("password authentication failed") | When a connection fails oddly, check *what* is listening on the port |
| Docker brought back an old copy of the container (port 5433) while the machine was out of memory | Recreate (`--force-recreate`) when the running thing doesn't match the config |
| Tests and Vite failed only under memory pressure | Some failures are the environment, not the code: check memory and CPU first |
| My first fake provider passed the prompt id as the "model name" | A hack that "works" still makes the next reader guess; fix it before moving on |
| npm and uv installed newer major versions than the docs I had (Anthropic SDK 2.x, Vite 8, TypeScript 6) | Check the installed library's real API before writing code against it |
| The SQLite test run failed: Alembic's config treats `%` as special, and the Windows temp path was full of `%` | Escape special characters when passing values into config files; a password with `%` would have hit it too |
| After a restart, PostgreSQL tests failed: Docker Desktop wasn't running | Before debugging code, check the services it depends on are up |
| The push hung: Git was waiting for a GitHub sign-in window nobody could see | Give tools a credential that works without a pop-up (a token or SSH key) |
| Two `conftest.py` files confused mypy ("duplicate module") | Name modules by folder path (`explicit_package_bases`) when files share a name |
| Frontend tests found "multiple elements": earlier tests' components were still on the page | Clean up after each test; check the test setup before blaming the code |
| The test browser renamed an uploaded file to "blob" | Test what matters (the contents), and know the limits of a simulated browser |
| A small edit showed up as the whole file changed: Python on Windows had written Windows line endings (CRLF) | Check `git diff --stat` before reviewing; `git ls-files --eol` shows each file's line endings |
| My first tests numbered options from 1 in some messages and from 0 in others | Pick one convention (here: from 0, like `key_index`) and test it everywhere |
| Rows written in a fast loop got the same `created_at`, so "order by time" was not a real order | Measure assumptions (here: the clock's resolution); order by an explicit number when order matters |
| A test file had been committed with Windows line endings, so an edit that looked for `\n` silently matched nothing | Check that an edit really happened (the test failed, which caught it); `git ls-files --eol` |
| A failed AI call's record would have been rolled back with the failed job | When a failure must leave a trace, commit the trace before re-raising (`agents/calls.py`) |
| The first real run got prose instead of JSON. It wasn't the model or the prompt: Windows cut the command at the system prompt's first line break, dropping `--json-schema`. Hidden since step 5 because the only prompt was one line | Change one thing at a time to find the cause (model → prompt → one-line prompt); a passing test can hide a bug when its input is too simple |
| A review of M2d found nine problems in code that worked on the happy path: one failure lost a whole run; `--runs 1` "worked" but scored nothing; files with the same name merged; a typo in a pin was ignored; the prompt version was decided twice; a test passed whatever the code did | Ask "what if it fails halfway, the input is odd, or the setting is misspelt?"; a test must be able to fail (it needs inputs where the answer differs) |
| A quiz test faked `performance.now()`, but React calls it too and used up the fake values | Don't fake a global the framework also uses; pass the dependency in (a `now` prop) |
| Scripted edits with backslashes lost them (`\n` became a real line break) three times | Use a direct file edit for code with escapes, and run the tests after every edit |
| 278 tests passed, yet the app answered "201 accepted" for consent it never saved. The tests replace the session with one that never commits, so the commit (and its timing) was never tested. Running the app for real, with the worker busy, made SQLite refuse the save | Test the real thing at least once (the manual checklist); when a test swaps out a part, ask what that part did that is now untested |
| In the first real test, the paste box made a transcript look required, although capture needs none | The first form on a page reads as the required step: put the main path first, and tuck optional ones away |
| Two F30 tests passed alone but failed when the whole suite ran under heavy load: their one-second waits ran out | A test that waits for something asynchronous needs a timeout that allows for a busy machine; run the whole suite more than once before trusting a new test |
| Python's text mode on Windows wrote CRLF into 16 files across five steps before anyone noticed (an anchor in a script stopped matching) | Write files with `newline=""` or `newline="\n"`, and check `git ls-files --eol` before committing; fix line endings in their own commit |
| After a restart the API still served old code: on Windows, stopping `uvicorn --reload` left its child server running and still listening on port 8000, beside the new one, and requests went to the old one | After a restart, check that the new code answers (a new endpoint, `netstat -ano` for who listens on the port), not only that something answers |
| A reported image question would have been ruled wrong automatically: the dispute check looked for its quote in the transcript, and slide text is never there | When a new kind of thing enters an old path, follow it through every later step (here: report → dispute), not only the one you built |
| The shell turned `\\` into `\` inside scripted edits, writing real bytes and line breaks into code (four times) | Build special characters from codes (`chr(92)`) or use a direct file edit; check the file afterwards |
| Capture could never start: the icon opened the panel by itself, which skips Chrome's tab grant. 20 tests passed because they replaced the Chrome calls | A test that fakes the platform can't find out how the platform really behaves: read its docs for the rule, and try the real thing early (the manual checklist) |

## 6. A study order and good sources

1. **Python typing and Pydantic** → https://docs.pydantic.dev/latest/concepts/models/
2. **FastAPI tutorial** (routes, dependencies, testing) → https://fastapi.tiangolo.com/tutorial/
3. **pytest** (fixtures) → https://docs.pytest.org/en/stable/how-to/fixtures.html
4. **SQL basics, then SQLAlchemy 2.0** → https://docs.sqlalchemy.org/en/20/tutorial/
5. **Alembic tutorial** → https://alembic.sqlalchemy.org/en/latest/tutorial.html
6. **Docker: images, containers, volumes, Compose** → https://docs.docker.com/get-started/
7. **TypeScript handbook** → https://www.typescriptlang.org/docs/handbook/intro.html
8. **React: "Learn" section** → https://react.dev/learn
9. **TanStack Query: overview and queries** → https://tanstack.com/query/latest/docs/framework/react/overview
10. **Chrome extensions (MV3, side panel)** → https://developer.chrome.com/docs/extensions
11. **Learning science behind the product** → `docs/research/brain-research.md`

Tip: for each topic, read the guide, then open the matching file in §2 and trace one request or one test through it.
