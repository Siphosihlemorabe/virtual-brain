# Product spec and test plan: what we agree to build, and how we prove it works

Date: 17 November 2026. Status: **agreed 17 November 2026** (all decisions in §3 as recommended; CI on the fork).
§6 records the later gap discussion: its decisions are agreed; the slice for each new feature (§6.6) is proposed.
**Changed 19 December 2026 (agreed 19 Dec):** after the first real test on DataCamp, screenshots (F21) become
automatic while capturing and move to slice 1, and a new F25 (course quizzes) is added; F1 and F2 change to match.
Research: R§11. Kept: screenshots only, never video (option A in R§11.4).
**Changed 20 December 2026 (proposed, for review):** after the first full lesson capture, five features are added:
F26 (what is happening, live), F27 (the learner's goal), F28 (does it fit the course?), F29 (notes and study
library) and F30 (studying across tabs). F30 changes F2. Research: R§12.

How to read this: each feature has a short user story, **acceptance criteria** written so each one becomes a test,
and the test level that proves it. Section 3 lists the product decisions to agree first. Section 4 is the test
groundwork that stage 0 lays.

Sources: research (`docs/research/brain-research.md`, R§), slice 1 design (`docs/design/slice-1-design.md`, D§),
architecture (`docs/design/architecture.md`, A§).

---

## 1. Who it is for and what one session looks like

**User:** an adult learning from online videos or live classes (DataCamp, Udemy, Coursera, Zoom) who wants to
actually remember it.

**One session:**
1. I open my course video, open the Virtual Brain side panel, and press **Start**.
2. I watch. After a segment (I press **Quiz me**, or the timer ends it), I get 2–3 questions about what I just heard.
3. For each question I say **how sure I am**, then answer, then see the lecture quote and timestamp that settles it.
4. My Brain updates. Tomorrow it tells me what to review, and the 3D brain shows what I know and what is fading.

## 2. Features and acceptance criteria

Test levels: **U** unit (pure code), **C** contract (adapter suite), **A** agent (fake model, recorded replies),
**API** endpoint with a test database, **E** extension or browser test, **M** manual checklist (Chrome capture
can't be fully automated), **Q** quality evaluation set.

### F1. Consent and account
*As a learner, I understand what is captured before anything is recorded.*
- Before the first capture, the side panel shows what is captured, where it goes, what is kept, and that it is
  for personal study. Capture can't start until I accept. **E**
- My acceptance is stored with a timestamp and the consent text version. **API**
- The notice says the tab's **picture** is captured too: a screenshot whenever the screen changes, kept until I
  delete it, and never the video itself. Because the text changed, its version changes, and capture can't start
  until I accept the new version. **E**, **API**
- Stage 0 uses a fixed dev user; Cognito replaces it in stage 3 without changing other modules. **API**

### F2. Start and stop capture
*As a learner, I control exactly when the tab's sound and picture are captured.*
- Capture starts only after I click **Start**, and only for the tab I'm on. **M**
  **Changed by F30 (proposed 20 Dec):** in multi-tab mode, also for each further tab I choose by clicking the icon
  or pressing the shortcut on it; never for a tab I didn't choose.
- Screenshots are taken only between **Start** and **Stop**, from the same tab, and only from its picture (pixels),
  never from the page's content. **M**, **U**
- I still hear the lecture while it's being captured. **M**
- A visible badge shows while capturing; **Stop** ends capture immediately. **M**
- The extension has no content scripts and never reads the course page (enforced by a manifest check in CI). **U**

### F3. Segment and transcribe
*As a learner, what I heard becomes text without me doing anything.*
- A segment closes on **Quiz me** or after the configured length; it is uploaded with course, lecture and times. **E**
- The worker transcribes it into timestamped lines. **C** (Transcriber contract, using a short recorded clip)
- **The audio file is deleted after transcription, including when transcription fails.** **API**
- A failed transcription shows a clear error and a retry, and nothing else breaks. **API**

### F4. Concepts and prerequisites (Planner)
*As a learner, the Brain knows which ideas a lecture taught.*
- Each segment yields concepts; every concept cites at least one real transcript line, or it is rejected. **A**
- A concept that matches an existing one in the course is reused, not duplicated (case and plurals). **U**
- A proposed prerequisite link that would create a cycle is rejected. **U**
- New links start as `proposed`. **A**

### F5. Questions (Tutor)
*As a learner, I get questions about what I just heard.*
- 2–3 four-option questions per segment, each with a key, a cited quote with timestamps, and distractor concepts. **A**
- Every stored question records the prompt version and model that made it. **API**

### F6. The review gate (Reviewer): self-correction
*As a learner, I never see a wrong or unanswerable question.*
- The cited quote must be found in the segment's transcript, or the item is flagged. **U**
- Exactly four distinct options, and the key is one of them. **U**
- Blind solve from the quote alone (without the key) must match the key. **A**
- Exactly one option may be supported by the quote. **A**
- A flagged item goes back to the Tutor **once**, is re-checked, then goes live or is dropped. The log shows FLAG,
  fix, re-check, with the reason. **A**
- **Quality bar:** on the evaluation set, at least 95% of live items are correct and answerable, and every
  planted bad item is caught. **Q**

### F7. Answer with confidence first
*As a learner, I say how sure I am before I answer.*
- The confidence choice (Guessing / Fairly sure / Sure) appears **before** the options are shown. **E**
- The answer, confidence and time taken are stored in the attempts log, which is never edited. **API**
- Feedback shows right or wrong, the cited quote and the timestamp range. **E**
- A wrong answer given while *Sure* is shown as a confident error, with emphasised feedback. **E**

### F8. Mastery (knowledge tracing)
*As a learner, the Brain knows whether I have learned each idea.*
Hand-checked values with P(L0)=0.2, T=0.15, G=0.25, S=0.08 (D§8.2). **U**

| Start P(L) | Answer | After the answer | After learning step |
|---|---|---|---|
| 0.2 | correct | 0.4792 | **0.5573** |
| 0.2 | wrong | 0.0260 | **0.1721** |
| 0.2 | correct ×3 | | 0.5573 → 0.8491 → **0.9608** |

- **Mastered** (D4) = P(L) ≥ 0.95 **and** at least one correct answer on a later calendar day than the concept's
  first attempt. Three correct answers in one sitting reach 0.9608 but are **not** mastered until a later-day
  correct answer. **U** (with the fake clock)

### F9. Memory (FSRS)
*As a learner, the Brain knows what I'm about to forget.*
- Each answer maps to an FSRS rating: wrong → Again; right + Guessing → Hard; right + Fairly sure → Good;
  right + Sure → Easy. **U**
- Retrievability for a concept falls as days pass with no review (checked with a fixed clock). **U**
- The card round-trips through the database unchanged (`to_json` / `from_json`). **API**

### F10. Calibration
*As a learner, I can see when I think I know something but don't.*
- Gap = mean confidence − accuracy over the last 10 answers per concept. Example: confidences 0.9, 0.9, 0.9, 0.6
  with right, wrong, wrong, right gives **0.325**. **U**
- A concept is flagged overconfident at a gap of at least 0.2 with at least 4 answers, and the flag only acts after
  it has been seen twice. **U**

### F11. Confusions
*As a learner, the Brain knows which ideas I mix up.*
- Choosing a distractor tagged with concept B while answering about A adds 1 to confusion(A, B). **U**
- A confusion acts (interleaved practice) only after it has been seen twice. **U**

### F12. Review queue
*As a learner, I know exactly what to review and in what order.*
- Due concepts are ordered: confident errors, then confirmed overconfident, then lowest retrievability. **U**
- No two questions in a row are on the same concept, when an alternative exists. **U**
- A review uses a different live item from last time, when one exists. **U**

### F13. Brain page: the plain list
*As a learner, I can see what to do next at a glance.*
- Shows course, current lecture, **Learned** (mean mastery) and **Would recall today** (mean retrievability), plus
  Due now, Overconfident, Often confused, and Ready to learn next. **API** for the numbers, **E** for display
- Every number matches what the learning module computes for the same data. **API**

### F14. Brain page: the 3D brain
*As a learner, I can see my knowledge as a brain, and every part of it means something.*
- Each encoding in D§10 is driven by data: colour = mastery, glow = retrievability, pulse = due, amber ring =
  overconfident, lines = prerequisites and confusions. Tested on the mapping functions, not pixels. **U**
- Clicking a node opens the same information as the list. **E**
- Reduced-motion setting: no rotation or pulse. **E**

### F15. Agent log and job progress
*As a learner, I can see what the agents are doing and why.*
- Every job writes its agent log lines to the database; the side panel shows progress. **API**
- **A restart of the worker mid-job loses nothing**: the job resumes or is retried. **API**

### F16. Delete my data
**Built 20 December 2026.** `DELETE /v1/me`, and "Your data" in the web app's sidebar (type delete to confirm). It also deletes notes, screenshots and their images, course quizzes, study sessions, consent, and audio still waiting to be transcribed; email preferences (F22) don't exist yet.
*As a learner, I can remove everything about me.*
- One action deletes my transcripts, items, attempts and Brain, and confirms the result. **API**

### F17. The legacy app keeps working
- The hackathon maths app, moved to `legacy/`, still starts and passes a smoke test. **API**

## 3. Product decisions to agree first

**All agreed as recommended on 17 November 2026.**

| # | Decision | Recommendation | Alternative |
|---|---|---|---|
| D1 | Segment trigger | "Quiz me" button **plus** a 5-minute auto segment | "Quiz me" only, if DataCamp videos are short |
| D2 | Question format in slice 1 | Multiple choice only (checkable in code) | Add "explain in your words", graded by the model (later) |
| D3 | Questions per segment | 2–3 | Fixed 3 |
| D4 | When is a concept "mastered"? | **Raise the bar:** P(L) ≥ 0.95 **and** at least one correct review on a later day | Keep 0.95 alone (3 correct in a row, possibly all on the same day) |
| D5 | Confidence scale | 3 levels (Guessing 0.25, Fairly sure 0.6, Sure 0.9) | A slider (more precise, slower) |
| D6 | Scope of a Brain | One Brain per learner, concepts grouped by course | One Brain per course (no links across courses) |
| D7 | Language | English only in slice 1 | Others later; Whisper supports many |
| D8 | Who sees a Brain | Only the learner | Sharing with a tutor (later, needs consent) |
| D9 | Transcript retention | Kept until the learner deletes it | Auto-delete after N days |
| D10 | Frontend | React + TypeScript | Svelte |
| D11 | Repo home for CI | **Agreed: the fork, `Siphosihlemorabe/virtual-brain`** (git remote `fork`) | |

## 4. Test groundwork laid in stage 0

**Principle: tests are written from this spec before the code.** Each acceptance criterion above becomes a test
named after its ID (e.g. `test_f8_correct_answer_from_0_2_gives_0_5573`), so failures point straight back here.

| Piece | What stage 0 sets up |
|---|---|
| Backend test runner | `pytest` with coverage; folders `tests/unit`, `tests/contract`, `tests/agents`, `tests/api` |
| Test database | A real PostgreSQL in Docker, rebuilt per test session, with migrations applied (no SQLite stand-in) |
| Fake clock | Time is injected, so memory decay (F9) is tested without waiting days |
| Fake language model | Returns recorded replies keyed by prompt version and input; **no API key needed for any test** |
| Factories | Small helpers to create a course, lecture, segment, items and attempts in one line |
| Contract suites | One shared suite per adapter interface (TranscriptSource, Transcriber, LLMProvider); every adapter must pass it |
| Evaluation set | A folder of short transcripts with known-good and deliberately bad items (wrong key, quote not in transcript, two correct options), scored against the F6 quality bar |
| Frontend tests | Vitest for logic and components; a manifest check (no content scripts, minimal permissions) |
| Manual checklist | `docs/testing/manual-checklist.md` for what Chrome won't let us automate (F2) |
| CI | Every push: ruff, mypy, pytest, ESLint, Vitest, the module-boundary test, the manifest check |

**Definition of done for every feature:** its acceptance tests exist and pass in CI; every file changed is listed
in the step report; you have reviewed it.

## 5. Working agreement

- I explain each feature before building it, and wait for your go-ahead.
- After each step I list **every file created, edited, moved or deleted**, with one line on why.
- One feature or step per commit, after your review.

---

## 6. Gap discussion: decisions of 17 November 2026

**Owner:** solo. Siphosihle owns every decision and module for now.

### 6.1 Product direction (agreed)

| Gap | Decision |
|---|---|
| Dynamic or focused | **Dynamic engine, focused launch.** Any course works; the launch adds a curated skeleton for **cloud certifications, starting with AWS** (official exam guide domains and task statements). Other courses run in fully dynamic mode, labelled "less certain". |
| Which AI | **Anthropic API**, a model per job set in config and chosen by measured accuracy on our evaluation set. Start: Sonnet 5 writes questions; Haiku 4.5 for concept matching and the Reviewer's blind check. **No provider that stores learner data outside adequate-protection jurisdictions.** Rough model cost: $0.14–$0.70 per lecture hour; reviews cost nothing. To be measured in slice 1. |
| Over-reliance on AI | The AI rules in §6.2 apply to every feature. |
| AI wrong on purpose, learner corrects | Two features: F19 (deliberate, clearly labelled) and F20 (real errors). |
| Legal check on audio capture | After there is a working app. Until then: personal testing only. |
| Live Zoom classes | Quizzes **after class only**, never during a live class. |
| Success metric | **Exam passes and retention.** Also: insights that help find new ways to give lessons. |
| Privacy notice | Required (F22). |
| The 3D brain | **A secondary view, not the core.** It shows what the learner has learned, touched and is still confused by, for review. The core value is the stored data, which also guides the AI. Next step: define exactly what we save (§6.5). |

### 6.2 AI rules (apply to every feature)

1. The AI only **proposes**; code and sources **decide**. Marking, the Brain, scheduling and calibration never use a
   language model.
2. Every AI claim shown to a learner **cites its source** (a transcript quote, or a screenshot for F21). No source,
   not shown.
3. An **independent Reviewer** checks every item before use, ideally on a different model from the writer.
4. The AI may **abstain** ("not enough testable content here") instead of inventing.
5. Feedback shows **the lecturer's words**, not AI prose.
6. AI outputs are **small and structured** (schema-validated JSON).
7. Quality is **measured**: the evaluation set, plus dispute rates per prompt version (F20).

### 6.3 New features, with acceptance criteria

#### F18. Exam skeleton (the focused launch)
*As a learner preparing for an AWS exam, I see how ready I am for each part of it.*
- An exam skeleton (domains, weights, task statements) is stored as data, entered from the official exam guide. **U**
- Each concept extracted from a lecture is mapped to at most one task statement, or marked "outside the exam". The
  mapping is proposed by the model and checked against the skeleton's list (no invented task statements). **A**
- Readiness per domain = mean mastery of its mapped concepts; overall readiness = weighted by domain weight. **U**
- Courses with no skeleton run in dynamic mode and are labelled "less certain". **API**

#### F19. Spot the error (deliberate)
**Built 26 December 2026.** Research §13 added three rules, marked *(R§13)* below. On request ("Make a round" on the Study tab), up to 3 statements.
*As a learner, I strengthen my memory by catching a planted mistake.*
Research: erroneous examples improved one-week delayed learning (McLaren, Adams & Mayer, 2015, d = 0.33);
learners try harder when correcting an agent (protégé effect, Chase et al., 2009).
- Always **clearly labelled** as a "Spot the error" round; never mixed into normal questions. **E**
- The planted statement changes **one** fact from a cited quote. Code confirms it differs from the quote, and the
  Reviewer confirms the quote contradicts it. **A**
- Where the learner has a confirmed confusion (F11), the planted error uses it (e.g. EBS in place of S3). **U**
- Every round ends by showing the correct quote and timestamp, whether or not the learner caught it. **E**
- Catching and correctly fixing the error counts as a correct answer in the Brain; missing it counts as wrong. **U**
- *(R§13)* Only concepts the learner has already answered right are used; confusions first, then the ones answered longest ago. **U**
- *(R§13)* The end also says what was changed ("It said X; the lecture says Y"). **E**
- *(R§13)* It sits on the Study tab with the reviews, not after a lecture (the benefit is delayed). **E**

#### F20. Report an error (real)
*As a learner, I can tell the system a question is wrong, and it takes me seriously.*
- Every question has "This is wrong", with an optional reason. **E**
- The Reviewer re-checks the item against its quote with the learner's objection. Outcomes:
  - **AI wrong:** item retired for everyone, the attempt is removed from the Brain, the learner is thanked, and the
    case is added to the evaluation set. **A**
  - **Learner wrong:** the quote is shown; the attempt stands. **A**
  - **Unclear:** item marked disputed for that learner; the attempt doesn't count. **A**
- One learner's report never changes content for other learners until the Reviewer confirms it. **API**
- Dispute rate per prompt version is recorded for quality tracking. **API**

#### F21. Screenshots (slides, code, diagrams, quizzes)
**Built 19 December 2026 (M8a-M8d).** Not yet checked in a real browser: `docs/testing/manual-checklist.md`.
*As a learner, what I see on screen counts too, not only what I hear.*
**Changed 19 December 2026:** automatic while capturing (was: only when I press "Add screenshot"). Research: R§11.1
(transcript first; keyframes near the moment add to it; giving the model every frame makes questions worse).
- While capturing, the tab's picture is checked once a second, and a screenshot is kept **only when it has changed
  enough** from the last one kept (a new slide, code, a quiz). A still screen gives none; a moving cursor or a small
  change gives none. **U** (the change check, on fixed test images), **M**
- The **video itself is never recorded or kept**: only the screenshots, as images. **U**, **M**
- I can also press **"Add screenshot"** to keep the current picture. **M**
- Each screenshot is stored with its lecture and its time, so it belongs to the segment it falls in. **API**
- A segment's questions use its transcript first; **only the screenshots from that segment's time** are added as
  extra context, never the whole lecture's. **A**
- Questions that rest on a screenshot cite it instead of a quote. The Reviewer's blind solve uses the screenshot
  alone. **A**
- Because an image can't be checked word for word in code, screenshot questions are marked "image-based" and
  watched separately in the dispute rate. **API**
- Screenshots are kept until I delete them, one at a time or with their lecture (same as transcripts); deleting
  removes the image file. **API**
- Measured in M7: screenshots per lecture, and the extension's memory use while capturing. **M**

#### F22. Privacy notice and data controls
**Built 26 December 2026.** One notice (`privacy-2026-12`) replaces the capture notice, in the side panel and, before first use, in the web app; "Read the privacy notice" under "Your data". It says where data is stored truthfully for today (your own computer) and that it will change before the server moves to Stockholm; it names Anthropic (United States) as the AI that reads transcripts, screenshots and notes. Screenshots were already in F16; email preferences wait for F23.
- A plain-language privacy notice: what is captured, where it is stored (EU, Stockholm), how long, who sees it,
  how to delete it. Shown before first use; consent recorded with its version. **E**, **API**
- Extends F16 (delete my data) to screenshots and email preferences. **API**

#### F23. Email review reminders
*As a learner, I'm reminded to come back when reviews are due.*
- Opt-in only; frequency chosen by the learner (daily or weekly digest); every email has a one-click unsubscribe. **API**
- The email lists what's due and links to the review. No learning content beyond concept names. **API**
- Sent with Amazon SES (on the free plan) once accounts exist (stage 3). **M**

#### F24. Import a transcript
*As a learner or tutor, I can bring in a transcript I already have, from any tool.*
Research (18 November): Fireflies has a self-serve API; Zoom transcripts need the host's account; Google Meet needs
app verification; Teams needs an organisation admin; Otter's API is Enterprise-only; consumer NotebookLM has no
official API. **Every one of these tools lets users download a transcript**, so import works everywhere.
- Paste text, or upload `.vtt`, `.srt`, `.txt` or `.docx`; timestamps are kept when the file has them. **C**
  (TranscriptSource contract suite)
- The learner confirms they have permission to use the transcript (it may contain other people's words). **E**, **API**
- An imported transcript becomes a lecture with segments and goes through the same pipeline (F4–F6). **API**
- Later adapters, same contract: Fireflies API, Zoom (host), then Google Meet and Teams for organisations (P2).
- Proposed for **slice 1**: cheap, and useful before the extension exists.

#### F25. Course quizzes
**Built 19 December 2026 (M9a-M9c).** Course-quiz answers are behind `VB_COURSE_QUIZ_ATTEMPTS` (off) until the Q check below is done.
*As a learner, when the course quizzes me, the Brain learns from that too.*
Added 19 December 2026. Research: R§11.2-11.3 (only a first try without a hint is good evidence; no confidence, so
no calibration; quiz detection must be measured on my course before it is trusted).
- Each kept screenshot is labelled **video**, **quiz**, **coding exercise** or **other** by a vision model, and the
  label is stored. **A**
- From a quiz screenshot, the model writes out the question and its options; the Reviewer checks each against the
  screenshot alone, and anything it can't find there is dropped. **A**
- The Planner links the quiz question to the lecture's concepts. A question that matches no concept is kept as
  course content only. **A**
- After a quiz screenshot, the side panel asks: **"Right first try, no hint"**, **"Wrong first try"** or **"Used a
  hint, retried, or skipped"**. Nothing counts until I answer; ignoring it counts nothing. **E**
- Only the first two count, as an attempt marked **platform** on each linked concept: it updates mastery (F8) and
  memory (F9), **never calibration** (F10, there was no confidence rating). **U**, **API**
- "Used a hint, retried, or skipped" keeps the question as content and updates nothing. **API**
- How much a platform attempt counts is a setting (default: like one of our own answers), to refit from my data in
  M7. **U**
- **Quiz attempts stay off until detection is measured:** at least 50 hand-labelled screenshots from my course,
  with the labeller's accuracy written down (**Q**). Until then, quiz screenshots are kept as content only and the
  side panel doesn't ask.
- The course page is never read: everything comes from the screenshot (F2's manifest check still applies). **U**

#### F26. What is happening, live
**Added 28 December 2026, from the first real session:** while recording, the panel says when the next questions come ("First questions in 4:12, or press Quiz me to get them now"); after Stop, it says what is happening until the questions are ready ("Sending the last part…", "Turning what you heard into questions…", "All done: 3 questions ready. Open the quiz").
**Built 20 December 2026.** Not yet checked in a real browser: `docs/testing/manual-checklist.md`.
*As a learner, I always know where my lecture is: transcribing, writing questions, ready, or stuck.*
Added 20 December 2026. No research needed (R§12.2): it shows what the system already does.
- The side panel keeps one feed per capture: each segment's steps in order ("sent", "transcribing…", "no speech was
  heard" or "N questions ready", or "failed: reason"), each with its time in the lecture. **E**
- When a segment's questions are ready, the feed says how many and links to that lecture's quiz in the web app. **E**
- Each screenshot's reading appears once it is read ("slide", "quiz", "coding exercise", "other"). **E**
- Transcription and question writing run before screenshot reading: a learner never waits for questions because
  slides are being read. **API** (job priority, tested with a queue of both kinds)
- The web app's lecture view shows the same steps for each segment. **E**

#### F27. The learner's goal
**Built 20 December 2026.** No new exam outline was loaded (only CLF-C02): each needs its licence checked.
*As a learner, the app knows what I'm studying and why, so its questions and reviews fit my aim.*
Added 20 December 2026. Research: R§12.6 (goal setting is part of self-regulated learning; the evidence is modest,
so it is asked once, simply).
- Creating a course asks: what I'm learning; why (a skill, or a certificate); a target date (optional); and where I
  start (new to it, some experience, experienced). **E**, **API**
- Choosing a certificate offers the exam outlines that are loaded (F18). If mine isn't loaded, the course works
  without one and says so. A new outline is loaded only after its licence is checked. **API**, **M**
- The goal goes to the Planner and the Tutor (new prompt versions): a certificate goal gets exam-style scenario
  questions; a skill goal gets practical questions about using what was taught. **A**
- With a target date, the review queue orders due concepts by their exam domain's weight and shows the days left.
  **U**
- The goal never changes how answers are marked or how mastery and memory are computed (AI rule 1). **U**
- I can change the goal later; questions already written stay as they are. **API**

#### F28. Does this still fit the course?
**Built 20 December 2026 (F28a, F28b).** Asking is off (`VB_COURSE_FIT_QUESTIONS`) until the Q check below is done.
*As a learner, if I start studying something else, the app notices and asks where it belongs.*
Added 20 December 2026. Research: R§12.3 (no published method found; concept names are only 51% stable on a real
lecture, M2d, so fit is judged on meaning and measured before it is trusted).
- After a captured lecture's first transcribed segment, the app judges whether its concepts and slides fit what the
  course has taught (a model proposes; code applies the threshold). **A**, **U**
- If they don't fit, the side panel asks: "This looks different from <course>. Keep it here / Move it to a new course
  / Move it to <another course>". Nothing moves until I answer. **E**
- It isn't asked while the course has fewer than 10 concepts (nothing to compare with yet), and at most once per
  lecture; "Keep it here" is remembered. **U**, **API**
- Moving a lecture moves its segments, screenshots and course quizzes. Its concepts move with it, or merge into a
  concept of the same name in the target course. Answers stay and the Brain is rebuilt for every concept touched;
  nothing is deleted. **API**
- Asking stays off (a setting) until the false-alarm rate is measured on at least 20 hand-labelled lectures and
  written down. **Q**

#### F29. Notes and a study library
**Built 20 December 2026 (F29a-F29c).** Search is plain text; delete-my-data (F16), built later the same day, deletes notes too.
*As a learner, my own notes and the course's material are kept together, and help me prepare for the exam.*
Added 20 December 2026. Research: R§12.4 (notes help most when reviewed by self-testing, not rereading; rereading
and summaries are low-value, R§2).
- I can write notes on a lecture (optionally at a moment in it) and on a course. They are kept until I delete them.
  **API**, **E**
- The course library shows, per exam domain (or per concept without an outline): its concepts, transcript passages,
  slides, my notes and its questions. Each section starts with "Test yourself", not with the material. **E**
- "Quiz me on my notes": the Tutor writes questions from a note; the Reviewer checks the quote is in that note and
  solves it from the note alone; such questions cite the note. **A**
- Plain-text search across a course's transcripts, notes and slide text. Search by meaning waits until the
  production database is checked (R§12.4). **API**
- Delete-my-data (F16) also deletes notes. **API**

#### F30. Studying across tabs
**Built 20 December 2026, in the fallback form:** choosing another tab pauses the current one and records the new one (recording two at once waits for the Chrome test in the checklist).
*As a learner who studies with several tabs open (a video, documentation, a quiz), I choose which tabs are recorded.*
Added 20 December 2026. Research: R§12.5 (Chrome: a switch can be seen without the tab's address; only the icon or a
shortcut can grant a tab; recording two tabs at once is untested). **Changes F2.**
- At Start, I choose one tab (the default) or several tabs. **E**
- In several-tabs mode, when I switch to a tab that isn't recorded, the panel asks: "Record this tab too? Click the
  Virtual Brain icon or press Alt+Shift+V." Ignoring it records nothing. **M**
- The extension still never reads a page, its address or its title, and asks for no `tabs` permission (the manifest
  check stays). **U**
- Recording two tabs at once is tested in Chrome first. If Chrome doesn't allow it, several-tabs mode records the tab
  I chose last and pauses the other. **M**
- A study session groups the lectures recorded in it, one per tab; each lecture belongs to a course, and F28 applies
  to each. **API**
- The capture notice says that several tabs can be recorded, each only when I choose it; it gets a new version, and
  I accept it before using several-tabs mode. **E**, **API**

#### AI that tutors (F31-F35)
Added 28 December 2026, after the first real session ("it still feels static"). Research: R§14. Agreed order:
F31, F35, F32, F34, F33. Rules for all five (R§14): the AI coaches and the learner does the thinking; it uses only the
learner's own course material and says so when that doesn't cover something; decisions about what to study stay in
plain code; free-text verdicts are feedback, never a Brain score; every new kind of data is in the privacy notice
(F22) and in delete-my-data (F16).

#### F31. Explain my mistake
**Built 28 December 2026.**
*As a learner, when I get a question wrong, I find out why, not only what the answer was.*
Research: R§14 (elaborated feedback 0.49, against 0.32 for showing the right answer).
- After a wrong answer, in any quiz (lecture, reviews, practice, a note's quiz, Spot the error), the feedback adds
  an explanation: why my choice is wrong and why the answer is right, using the question's quote and time. It
  appears by itself ("Explaining…" while it is written). **E**
- If I have a confirmed confusion (F11) between the concept my choice belongs to and the question's concept, the
  explanation names it. **U** (what the Tutor is given)
- The Reviewer checks the explanation against the quote: it must agree with the key, and anything it quotes must be
  in the quote word for word. A failed check shows the plain quote instead, never an unchecked explanation. **A**
- One explanation per question and wrong option, kept and reused: the same mistake never costs a second model
  call. **API**
- Explanations don't change the Brain. **API**

#### F35. Notes I can work with
*As a learner, I keep what helps me in my notes, in one click, and use my notes to test myself.*
Research: R§14, R§12.4 (notes help when you test yourself on them; rereading and AI summaries are low value).
- "Save to my notes" on: a question's feedback (the quote, and the explanation, F31), a transcript segment, and a
  screenshot. The note keeps where it came from (lecture and time) and is marked as saved, not written by me. **API**,
  **E**
- A note can be linked to a concept: a saved note gets its question's concept; I can pick one for any note. The
  notes list shows how well I know each linked concept (from the Brain). **API**, **E**
- "What did I miss?" for a lecture: the Tutor compares my notes on it with its transcript and writes 2-3 questions
  about points my notes don't cover (questions, not notes). The Reviewer checks each like any question (quote in the
  transcript, blind solve); they join that lecture's note quiz. **A**
- The AI never writes or changes my notes. **API**

#### F32. Ask the tutor
*As a learner, I can ask about anything in my course and get help that knows my goal, where I am and what I
struggle with, and that makes me think.*
Research: R§14 (a guided AI tutor doubled learning gains; an unguided chatbot lowered exam scores).
- A chat per course, optionally about one lecture or concept. Conversations are kept until I delete them (one
  conversation, or all with F16). **API**, **E**
- Code builds what the tutor is given: my goal and exam date, the Brain's view of the concepts in question (learned,
  would recall today, overconfident, confusions, what is ready next), and the passages of my transcripts,
  screenshots' text and notes that match the conversation (F29 search), each with its source. **U**
- Grounded: the tutor's reply lists the passages it relies on; code checks each quote is in the material it was given,
  word for word, and drops any that isn't. With none left, the reply says my lectures don't cover it. **A**, **U**
- Coaching, not answering: it asks me a question back or gives a hint before an answer, and keeps replies short.
  Opened from a question I haven't answered, it never gives that question's answer: code checks the reply for the
  correct option and, if it is there, asks for a hint instead. **A**
- "Save to my notes" on a reply (F35). **E**
- The chat never changes the Brain. **API**
- The privacy notice says my messages to the tutor are sent to Anthropic and kept until I delete them; new
  version. **API**

#### F34. Today's plan
*As a learner, I open the app and know what to do today, in the time I have, and why.*
Research: R§14, R§2 (spacing, interleaving), R§3.3 (prerequisites), R§12.6 (the goal).
- Code builds the plan from the Brain and my goal: reviews due, a confusion to fix, an overconfident concept, the
  next concept I'm ready for, and a Spot the error round when one is possible and none was done this week; fitted to
  the time I choose (10, 15 or 30 minutes, default 15), with exam weight first when an exam is set (F27). **U**
- Each item is a button that starts it. **E**
- One or two sentences from the AI tie the plan to my goal ("23 days to your exam: …"). They can't add or change
  items; if the AI fails, the plan shows without them. **API**
- It is the first thing on the Study tab. **E**

#### F33. Explain it in your own words
*As a learner, I strengthen what I know by explaining it, and find out what I left out.*
Research: R§14 (self-explanation g = 0.55; AI marking of free text only moderately reliable).
- For a concept I've met, "Explain it in your own words" (from Today's plan and the concept list) asks me to write
  a short explanation. **E**
- The Tutor compares it with the lecture passages for that concept and answers: what I got right, what I missed,
  what is wrong, each with the lecture's words and time. Code checks every quote is in the transcript and drops any
  that isn't. **A**
- Feedback only: nothing changes in the Brain. My explanation and the feedback are kept (I can save them to my
  notes) until I delete them. **API**
- I can mark the feedback fair or unfair; the share marked unfair is shown (measuring R§14's reliability concern on
  my own course). **API**, **M**

### 6.4 Planned features (need research or discussion before building)

#### P1. Cross-platform connections
*When something I learned on DataCamp comes up again in a YouTube video, the Brain reminds me it isn't new.*
Clarified with Siphosihle on 18 November 2026:
- The Brain **remembers that a concept was covered**, where and when. When source B (e.g. YouTube) covers a
  concept met in source A (e.g. DataCamp), it **resurfaces my own earlier question from source A, my answer, and
  the lecture quote**, ideally asking the question again first (retrieval at a natural, spaced moment).
- When source B **goes further**, its new concepts are linked as "builds on" the source A concept, so the Brain
  shows how they connect.
- **A match never credits mastery and never skips content.** Watching is not learning (fluency illusion,
  research §1); only answers update the Brain.
- Matching is **topic-level**, anchored on the exam skeleton (F18) where one exists; every reminder has a
  **"not related"** button, and wrong matches are tracked like disputes (F20).
- Still to research before specifying fully: when to show the reminder (during or after the video, given the
  after-class rule for live sessions) and how to match concepts in courses with no skeleton.

**Phases (the full version is planned, not only the easy one):**

| Phase | What | Research | Safety |
|---|---|---|---|
| P1a | Reminders: my earlier question, answer and quote, asked again | Spaced retrieval; linking new to known | Topic-level match, "not related" button |
| P1b | **Review-or-new map** of a video ("3 parts covered on DataCamp, 2 new") and **test out**: skip or speed through a review part | Expertise reversal effect (Kalyuga): redundant instruction can hurt learners who already know it | Parts marked *likely* review only; skipping requires answering my earlier question correctly **now** |
| P1c | **Conflict alerts**: "DataCamp said X, this video says Y" | Refutation text: meta-analysis of 44 comparisons, g = 0.41; Tippett (2010) review | Both quotes plus the official AWS documentation shown; the learner decides, never the AI |
| P1d | P1b live, during the video | | Near-real-time local transcription in short chunks |
| Never | Raising mastery because content was watched again | Fluency illusion | — |

**Gate for P1b–P1d:** a labelled set of real cross-platform matches (DataCamp and YouTube, AWS topics). Features
that act on a match switch on only when at least 95% of "you've covered this" claims are correct on that set.

#### P2. Classroom teaching
*A teacher records themselves teaching; learners practise from what was taught.*
To discuss fully before any design. Known questions:
- **Children's data:** POPIA treats children's personal information as a special category needing a parent's or
  guardian's consent. Classroom audio may capture learners' voices.
- **Conflict with D8** ("only the learner sees a Brain"): a teacher view would need a separate decision (e.g. a
  class summary without individual names, or per-learner sharing with consent).
- School devices, internet access, and how learners receive the practice.

### 6.5 Still open

| Item | Status |
|---|---|
| Cold start (the Brain knows nothing on day one) | Undecided. Options to discuss: an optional placement quiz per exam domain, or start empty. |
| Transcription accuracy (South African accents, AWS jargon) | Siphosihle researching platforms; test in M1. |
| **What exactly the Brain saves** (the data dictionary) | Next to define: what counts as learned, touched and confused, and how each guides the AI. |
| Which AWS exam the DataCamp course prepares for | **Decided: AWS Certified Cloud Practitioner (CLF-C02).** F18's first skeleton: 4 domains (Cloud Concepts 24%, Security and Compliance 30%, Cloud Technology and Services 34%, Billing, Pricing, and Support 12%) and their task statements, from the official exam guide. |
| Business model and pricing | Individuals and online tutors first; pricing not yet discussed. |

### 6.6 When each new feature is built (proposed)

| Feature | Proposed slice | Why |
|---|---|---|
| F18 Exam skeleton | Slice 1 | Cheap, and it reduces AI mistakes from the start |
| F20 Report an error | Slice 1 | Quality safety net from day one |
| F24 Import a transcript | Slice 1 | Works with every platform, before the extension exists |
| F19 Spot the error | Slice 2 | Builds on confusions (F11) having real data |
| F21 Screenshots | **Slice 1** (moved 19 Dec) | The first real test on DataCamp: slides, code and quizzes carry much of the course |
| F25 Course quizzes | **Slice 1**, after F21 | DataCamp quizzes often have no sound, so audio capture misses them; attempts stay off until detection is measured |
| F26 What is happening, live | **Slice 1** (proposed 20 Dec) | Seen in the first full capture: the learner didn't know what came next; slides delayed the questions |
| F27 The learner's goal | **Slice 1**, after F26 | Shapes every question and review; cheap; uses F18's outlines |
| F28 Does this fit the course? | Slice 2 | Needs measuring (false alarms) and moving lectures between courses |
| F29 Notes and study library | Slice 2 | Builds on F21, F25 and F27; meaning search waits on a database check |
| F30 Studying across tabs | Slice 2 | Changes F2 and the notice; two-tab recording must be tested in Chrome first |
| F22 Privacy notice | Before any other user (stage 3) | Legal requirement |
| F23 Email reminders | Stage 3 | Needs accounts |
| P1, P2 | After research or discussion | Not yet specified |
