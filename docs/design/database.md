# Database design

Date: 18 November 2026. Status: **draft for review**. Nothing here is built until it is agreed.
Covers slice 1 plus F18 (exam skeleton) and F20 (report an error). Inputs: `product-spec.md`, `slice-1-design.md`,
`tech-stack.md`.

## 1. Decisions

- **SQLAlchemy 2.0 ORM** for code, **Alembic** for migrations (agreed 18 November).
- **Local and tests:** PostgreSQL 16 in Docker. **Production:** Aurora DSQL (proposed; the rules in §2 keep RDS or
  any other PostgreSQL a drop-in alternative).

## 2. Portability rules: how we stay able to change the database

Each rule exists because of a real difference between databases (mostly DSQL's limits). Together they mean the same
code runs on PostgreSQL, Aurora DSQL and SQLite, and moving is a configuration change plus a dialect.

| # | Rule | Why |
|---|---|---|
| P1 | **One setting picks the database:** `VB_DATABASE_URL` (e.g. `postgresql+psycopg://…`, the DSQL dialect URL, `sqlite:///…`) | Switching is configuration, not code |
| P2 | **Only each module's `repository.py` touches SQLAlchemy.** Services and agents call repository functions with plain Python values and get Pydantic models back | If we ever leave SQLAlchemy, only repository files change |
| P3 | **Generic SQLAlchemy types only:** `Uuid`, `String`, `Text`, `Integer`, `Float`, `Boolean`, `DateTime(timezone=True)`, `JSON`. Never `sqlalchemy.dialects.postgresql.*` (e.g. `JSONB`, `ARRAY`) | Dialect types tie us to one database |
| P4 | **IDs are UUIDs generated in Python** (`uuid4`), not database sequences | Works everywhere; spreads writes evenly in DSQL |
| P5 | **Defaults and timestamps are set in Python**, not by database defaults or triggers | DSQL has no triggers; behaviour stays identical everywhere |
| P6 | **No dialect-specific SQL:** no PostgreSQL-only insert options (e.g. `ON CONFLICT`), no stored procedures, no raw SQL strings outside migrations | Standard SQL ports |
| P7 | **One table change per migration file**, and **no data changes in a migration that changes tables** | DSQL allows one DDL statement per transaction and no mixing of DDL and DML |
| P8 | **Never drop or rename a column.** Change shape by *expand and contract*: add the new column, start writing it, backfill, stop reading the old one; leave the old column unused | DSQL doesn't support `DROP COLUMN`; also the safest way to change a live database |
| P9 | **Small transactions** (well under 3,000 changed rows); bulk work is batched | DSQL limits rows changed per transaction |
| P10 | **Deletes happen in application code, in dependency order** (children first), not via database cascades | Behaviour doesn't depend on each database's cascade support |
| P11 | **No hidden queries:** every relationship is `lazy="raise"`; related rows are loaded explicitly (`selectinload`) | ORM queries stay as visible as plain SQL |
| P12 | **CI runs the test suite on PostgreSQL and on SQLite;** a smoke test runs against real DSQL before each deployment | Proves no database-specific code slipped in |

## 3. Tables

Owner = the module whose repository reads and writes the table (architecture §3). Every table has `id` (UUID,
primary key) and `created_at` (timestamp with time zone) unless stated; these are omitted below.

### 3.1 accounts

**`learner`**: one row per user.

| Column | Type | Notes |
|---|---|---|
| `email` | String, nullable, unique | Null until Cognito login (stage 3); dev uses a fixed learner |
| `display_name` | String, nullable | |

**`consent`**: what the learner agreed to, and when (F1, F22).

| Column | Type | Notes |
|---|---|---|
| `learner_id` | Uuid → learner | |
| `notice_version` | String | e.g. `privacy-2026-11` |
| `accepted_at` | DateTime | |

### 3.2 courses

**`exam_skeleton`**, **`exam_domain`**, **`task_statement`**: shared reference data from official exam guides (F18).
Not per learner.

| Table | Columns |
|---|---|
| `exam_skeleton` | `code` (String, unique, e.g. `CLF-C02`), `name`, `guide_version` |
| `exam_domain` | `skeleton_id` → exam_skeleton, `code` (e.g. `2`), `name`, `weight` (Float, e.g. 0.30) |
| `task_statement` | `domain_id` → exam_domain, `code` (e.g. `2.3`), `text` |

**`course`**: a course the learner studies.

| Column | Type | Notes |
|---|---|---|
| `learner_id` | Uuid → learner | One Brain per learner, grouped by course (D6) |
| `name` | String | e.g. "AWS Cloud Practitioner" |
| `platform` | String, nullable | Free text: "DataCamp", "YouTube" |
| `skeleton_id` | Uuid → exam_skeleton, nullable | Null = dynamic mode, labelled "less certain" |

*`course.goal`* (JSON, nullable, F27, migration 0037): `{topic, reason, target_date, level}`, what the learner is studying and why. One JSON column, not four: it is read whole and never filtered on. It shapes prompts and the review order, never marking or the Brain.

*`lecture.fit`* (JSON, nullable, F28, migration 0038): `{score, reason, status, really}`: the fit judge's score and reason, the status (`fits`, `asked`, `kept`, `moved`) and the learner's own label (`fits`, `different`) used to measure the judge.

**`lecture`**

| Column | Type | Notes |
|---|---|---|
| `course_id` | Uuid → course | |
| `title` | String | Typed by the learner |
| `source` | String | How it arrived: `text`, `vtt`, `srt`, `docx` (later: capture) (added in M1) |
| `permission_confirmed_at` | Timestamp | When the learner confirmed permission to use the transcript (F24, added in M1) |

**`segment`**: one stretch of a lecture (~5 minutes when timed, ~700 words when not).

| Column | Type | Notes |
|---|---|---|
| `lecture_id` | Uuid → lecture | |
| `position` | Integer | 0, 1, 2… in lecture order (added in M1) |
| `start_s`, `end_s` | Float, nullable | Seconds from the lecture start; null for transcripts without timestamps |
| `transcript` | JSON | List of `{start, end, text}` lines. **The audio is never stored.** |
| `transcriber` | String | e.g. `import:vtt`, later `faster-whisper/small`, for quality tracking |

**`concept`**

| Column | Type | Notes |
|---|---|---|
| `course_id` | Uuid → course | |
| `name` | String | As the lecture says it |
| `normalized_name` | String | Lower-case, singular (`agents/checks.py` `normalize_name`); **unique per course** so concepts aren't duplicated (F4) |
| `summary` | Text | |
| `first_segment_id` | Uuid → segment | Where it was first taught |
| `task_statement_id` | Uuid → task_statement, nullable | F18 mapping; null = outside the exam or dynamic mode |

**`prerequisite`**

| Column | Type | Notes |
|---|---|---|
| `concept_id`, `requires_id` | Uuid → concept; **unique together** | "concept requires requires_id"; same course only; no cycles (checked in code, F4) |
| `status` | String | `proposed` or `verified` |

### 3.3 quiz

**`item`**: a question. Never deleted: retired items keep their history.

| Column | Type | Notes |
|---|---|---|
| `concept_id` | Uuid → concept | |
| `segment_id` | Uuid → segment | |
| `question` | Text | |
| `options` | JSON | List of 4 strings |
| `key_index` | Integer | 0–3 |
| `cited_start_s`, `cited_end_s` | Float, nullable | Timestamp of the evidence, **found by code** from the quote (not taken from the model); null for untimed transcripts (M2a) |
| `cited_quote` | Text | Exact transcript text; checked in code (F6) |
| `distractor_concepts` | JSON | One entry per option: the concept a wrong option belongs to, or null (always null for the key), for confusions (F11) |
| `status` | String | `pending`, `live`, `dropped` (failed review), `retired` (F20, AI was wrong) |
| `review_log` | JSON | Reviewer flags, fixes and re-checks |
| `prompt_version`, `model` | String | Who made it (architecture §3) |
| `screenshot_id` | Uuid, nullable | The screenshot an image-based question rests on (F21, migration 0032); its `cited_quote` is then text on that screenshot. No foreign key: added to an existing table, and deleting a screenshot must keep the question's history |
| `note_id` | Uuid, nullable | The learner's note a question was written from (F29, migration 0041); its `cited_quote` is then from the note. No foreign key, for the same reason |
| `planted` | JSON, nullable | A "Spot the error" question (F19, migration 0045): `{"wrong", "right", "statement"}`. Null for every other question, and only those are shown by the quiz, reviews and practice. Stored as SQL NULL, not JSON null (`none_as_null`), so the filter works |

**`explanation`**: why a wrong answer is wrong (F31, migration 0046): one per question (`item_id`, foreign key) and wrong option (`chosen_index`), unique together, so the same mistake is explained once. `status` is pending, ready or unavailable (failed the Reviewer's check: not shown); `text`, `prompt_version` and `model` once written.

**`course_quiz_answer`**: how the learner did on a course's own quiz, in their own words (F25, migration 0036). Append-only, one per learner per quiz.

| Column | Type | Notes |
|---|---|---|
| `learner_id` | Uuid → learner | |
| `course_quiz_id` | Uuid → course_quiz | Unique with `learner_id`: asked once |
| `outcome` | String | `right_first_try`, `wrong_first_try` (both count in the Brain) or `hint_retry_or_skip` (kept only so it isn't asked again) |
| `concept_ids` | JSON | The quiz's concepts when answered, copied so the Brain never reads capture's tables (P2) |
| `answered_at` | DateTime | |

**`attempt`**: every answer. **Append-only: rows are never changed or deleted** (except by delete-my-data).

| Column | Type | Notes |
|---|---|---|
| `learner_id` | Uuid → learner | |
| `item_id` | Uuid → item | |
| `chosen_index` | Integer | |
| `correct` | Boolean | Computed in code from `key_index` |
| `confidence` | Float | 0.25, 0.6 or 0.9 (D5) |
| `seconds_taken` | Float | |
| `answered_at` | DateTime | |

**`attempt_exclusion`**: how F20 removes an attempt from the Brain **without editing the attempts log**.

| Column | Type | Notes |
|---|---|---|
| `attempt_id` | Uuid → attempt, unique | |
| `reason` | String | `ai_wrong` or `disputed_unclear` |
| `report_id` | Uuid → item_report | |

**`item_report`**: "This question is wrong" (F20).

| Column | Type | Notes |
|---|---|---|
| `item_id` | Uuid → item | |
| `learner_id` | Uuid → learner | |
| `reason` | Text, nullable | The learner's words |
| `outcome` | String | `pending`, `ai_wrong`, `learner_wrong`, `unclear` |
| `reviewer_note` | Text, nullable | |
| `resolved_at` | DateTime, nullable | |

### 3.4 learning (the Brain)

**Derived tables:** rebuilt from `attempt` (minus `attempt_exclusion`) whenever parameters change. They exist so
reading the Brain is fast; the attempts log stays the source of truth.

**`concept_state`**: one row per learner per concept.

| Column | Type | Notes |
|---|---|---|
| `learner_id`, `concept_id` | Uuid; **unique together** | |
| `p_mastery` | Float | BKT (F8) |
| `fsrs_card` | JSON | From `Card.to_dict()` (F9; `learning/memory.py` `card_to_dict`) |
| `first_attempt_at`, `last_correct_on_later_day_at` | DateTime, nullable | For "mastered" (D4) |
| `recent` | JSON | Last 10 `{confidence, correct}` pairs, for calibration (F10) |
| `overconfident_seen` | Integer | Counts toward the "seen twice" rule |
| `updated_at` | DateTime | |

**`confusion`**: one row per learner per confused pair (F11).

| Column | Type | Notes |
|---|---|---|
| `learner_id`, `concept_id`, `confused_with_id` | Uuid; **unique together** | |
| `count` | Integer | Acts from 2 |
| `evidence` | JSON | Attempt IDs |

### 3.6 capture

Audio is never a table: it waits on disk only until it is transcribed (F3).

**`screenshot`**: a picture of the captured tab, kept until the learner deletes it (F21, added in M8a). The image
itself is in the image store (a local folder now, private S3 when deployed), under `image_key`.

| Column | Type | Notes |
|---|---|---|
| `lecture_id` | Uuid → lecture | |
| `at_s` | Float | Seconds from the start of the lecture's capture; places it in a segment |
| `trigger` | String | `auto` (the screen changed) or `manual` ("Add screenshot") |
| `content_type` | String | `image/png`, `image/jpeg` or `image/webp` |
| `image_key` | String | Where the image store keeps it; made by the store, never handed out by the API |
| `kind` | String, nullable | What the screen reader saw: `video`, `quiz`, `coding_exercise`, `other`; null until read (F25, migration 0033) |
| `hand_kind` | String, nullable | What the learner says it really is, to measure the screen reader against (F25, migration 0035) |
| `text` | Text, nullable | The text the screen reader copied from it (`screen_reader.v2`), for search (F29, migration 0042); null until read, or read by v1 |

**`study_session`**: one sitting of study (F30, migration 0043): the lectures recorded in it, one per tab, point at it through `lecture.study_session_id` (migration 0044; nullable, no foreign key).

| Column | Type | Notes |
|---|---|---|
| `learner_id` | Uuid → learner | |

**`course_quiz`**: a course's own quiz question, written out from a screenshot and checked against it (F25, migration 0034). Kept as course content if its screenshot is deleted (like a transcript outlives its audio).

| Column | Type | Notes |
|---|---|---|
| `screenshot_id` | Uuid | The screenshot it came from; no foreign key (see above) |
| `lecture_id` | Uuid → lecture | |
| `question` | Text | Copied from the screenshot; the Reviewer confirmed it is there |
| `options` | JSON | Only the options the Reviewer found on the screenshot |
| `concept_ids` | JSON | The course concepts it tests (as text); empty: course content only |

### 3.7 notes

**`note`**: the learner's own note (F29, migrations 0039, 0040), on a course or on one of its lectures, optionally
at a moment in it. Kept until deleted.

| Column | Type | Notes |
|---|---|---|
| `learner_id` | Uuid → learner | |
| `course_id` | Uuid → course | |
| `lecture_id` | Uuid → lecture, nullable | Null: a note on the whole course |
| `at_s` | Float, nullable | A moment in the lecture |
| `text` | Text | |
| `updated_at` | DateTime | Last edited |

### 3.5 core and llm

**`job`**: background work: transcription and agent runs (F15).

| Column | Type | Notes |
|---|---|---|
| `kind` | String | e.g. `process_segment` |
| `subject` | String, nullable | What the job is about, e.g. `segment:<id>`, to find a segment's job without searching JSON (added in M2c-2) |
| `status` | String | `queued`, `running`, `done`, `failed` |
| `payload` | JSON | Inputs |
| `attempts` | Integer | Times started; failed for good after 3 (added in stage 0 step 4) |
| `error` | Text, nullable | The last error |
| `result` | JSON, nullable | What the handler found, for whoever follows the job, e.g. `{"speech_found": false}` (added 19 Dec, migration 0031) |
| `started_at`, `finished_at` | DateTime, nullable | |

A runner **claims** a job with `UPDATE … SET status = 'running' WHERE id = … AND status = 'queued'`; only one
runner's update can change the row, so no database-specific locking is needed (rule P6). Jobs still `running` after
30 minutes are treated as crashed and re-queued.

**`job_log`**: the agent log lines the side panel shows.

| Column | Type | Notes |
|---|---|---|
| `job_id` | Uuid → job | |
| `agent` | String | Planner, Tutor, Reviewer… |
| `kind` | String | `info`, `flag`, `fix`, `recheck`, `error` |
| `message` | Text | |
| `seq` | Integer, nullable | 1, 2, 3… within the job; keeps the order when lines share a timestamp (the clock ticks only every ~0.5 ms on Windows) (added in M2b) |

**`llm_call`**: every language-model call, for cost and quality tracking.

| Column | Type | Notes |
|---|---|---|
| `job_id` | Uuid → job, nullable | |
| `prompt_id`, `prompt_version`, `model` | String | |
| `input_tokens`, `output_tokens` | Integer | |
| `latency_ms` | Integer | |
| `cost_usd` | Float, nullable | Computed from the model's list price; null if the price is unknown |
| `ok` | Boolean | |
| `error` | Text, nullable | Why it failed (added in stage 0 step 5) |

## 4. Indexes

| Table | Index | For |
|---|---|---|
| `attempt` | (`learner_id`, `answered_at`) | Rebuilding a Brain; history |
| `attempt` | (`item_id`) | Item quality |
| `concept` | unique (`course_id`, `normalized_name`) | No duplicate concepts |
| `prerequisite` | unique (`concept_id`, `requires_id`) | No duplicate links (M2a) |
| `item` | (`concept_id`, `status`) | Live items for a concept |
| `concept_state` | unique (`learner_id`, `concept_id`) | Brain reads |
| `job` | (`status`, `created_at`) | Picking up work |
| `job` | (`subject`) | A segment's progress and retry (M2c-2) |
| `job_log` | (`job_id`, `created_at`) | Showing progress, in `seq` order |
| `note` | (`course_id`, `created_at`) | A course's notes, newest first (F29) |
| `screenshot` | (`lecture_id`, `at_s`) | A lecture's screenshots in time order, and those within a segment (M8a) |

## 5. Delete my data (F16)

In application code, in this order (P10): `study_session` (after its lectures) → `note` → `course_quiz_answer` → `attempt_exclusion` → `item_report` → `attempt` → `confusion` →
`concept_state` → `explanation` → `item` → `prerequisite` → `concept` → `course_quiz` → `screenshot` (and its image) → `segment` → `lecture` → `course` → `consent` → `learner`.
Items are per learner's segments, so they go too. Jobs and LLM call records keep no learning content; their
`payload` is cleared. One transaction per table in batches (P9).

**Built 20 December 2026** (`backend/src/vb/privacy/service.py`). Three details the plan didn't have:
- The learner's jobs are emptied **first** (payload, result and error cleared, `job_log` lines deleted, a queued or running job failed), so the worker can't start on material that is about to go. Audio still waiting for a `transcribe_capture` job is deleted, but only a file inside the capture folder.
- Screenshot images are deleted **after** their rows, so a failure part-way never leaves a row pointing at a missing picture. Running it again finishes the job.
- Anything resting on the learner's rows goes with them whoever wrote it (e.g. a confusion pointing at one of their concepts), so no foreign key is left dangling. Batches of 500 rows, each its own transaction.

## 6. Questions for review

1. Does every column make sense? Anything you'd add or remove?
2. Are you comfortable with **derived tables** (concept_state, confusion) being rebuildable rather than the source of
   truth?
3. Is it OK that **items stay per learner** (made from that learner's own lectures), rather than shared between
   learners on the same course? Sharing would save model cost later but raises copyright questions.
