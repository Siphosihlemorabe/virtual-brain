# Virtual Brain: research for the rebuild

Date: 17 November 2026. Status: research, nothing built yet. **Added 19 December 2026: §11 (what the screen
adds: slides, code and in-course quizzes).** **Added 20 December 2026: §12 (studying across tabs and
courses, notes, and the learner's goal).**

**Goal.** Turn the Brain from a gimmick into a learner model that is actually useful and grounded in learning
science. Target user: an adult learning from online classes (Zoom) or course platforms (Udemy and similar),
through a browser plugin. First real test: my own AWS course.

---

## 1. The problem we are solving (and why it is real)

Video learning creates a specific, well-documented failure: **people feel they learned more than they did.**

- Fluent, well-produced lectures raise learners' *confidence* without raising actual learning: the
  "illusion of learning" from instructor fluency (Carpenter et al., *Metacognition and Learning*, 2018).
- Ease of processing is mistaken for mastery. Watching something many times raises confidence, not ability.
- Learners mind-wander during online lectures; short tests between segments **halved mind-wandering,
  tripled note-taking and improved retention** (Szpunar, Khan & Schacter, *PNAS*, 2013).

So the learner's problem is not "I need more content" (Udemy has plenty). It is: **"I don't know what I actually
know, and I'll forget most of it anyway."** That is exactly what a learner model can fix, and what quiz
generators alone do not.

## 2. What the science says works (and what doesn't)

From the most-cited review of study techniques (Dunlosky et al., *Psychological Science in the Public Interest*,
2013), which rated ten techniques:

| Utility | Technique | What it means for us |
|---|---|---|
| **High** | Practice testing (retrieval) | The core activity. Every update to the Brain should come from the learner *retrieving*, not watching. |
| **High** | Distributed practice (spacing) | Reviews scheduled over days, not crammed. Needs a memory model (section 3). |
| Moderate | Elaborative interrogation, self-explanation | "Why is this true?" / "Explain it in your words" prompts. |
| Moderate | Interleaved practice | Mix topics in reviews, especially ones the learner confuses. |
| **Low** | Rereading, highlighting, summarising | Rewatching and AI summaries feel productive but are low-value. **Don't build the product around summaries.** |

Three more effects that fit video learning directly:

- **Pretesting.** Questions asked *before* a segment, even when answered wrongly, improve learning of what follows,
  including from instructional videos (Carpenter & Toftness, 2017), and reduce mind-wandering in online lectures.
- **Interpolated testing.** Short quizzes *between* lecture segments (Szpunar et al., 2013, above).
- **Hypercorrection.** Errors made with **high confidence** are the *most* likely to be fixed after feedback, and the
  effect lasts at least a week (Butterfield & Metcalfe, 2001; persistence study in *Psychonomic Bulletin & Review*).
  → Ask for confidence before revealing an answer, and treat confident errors as the most valuable moments.

## 3. What the Brain should actually model

A learner model is only useful if every number in it comes from evidence and changes what happens next. Each
idea below is an established model, not something we invent.

### 3.1 Two different things per concept: *learned* vs *will remember*

| Quantity | Meaning | Model to use | Why this one |
|---|---|---|---|
| **Mastery** | Has the learner got this concept yet? | Bayesian Knowledge Tracing (BKT) style update per concept | Interpretable. Extended BKT performs on par with deep models on many datasets, and deep models are hard to explain (Khajah, Lindsey & Mozer, 2016; Gervet et al.). We must be able to say *why* the Brain thinks something. |
| **Memory strength** | Will they recall it today? | FSRS (Difficulty, Stability, Retrievability) | Open-source, used by Anki, reported to need 20–30% fewer reviews than the older SM-2 for the same retention. Retrievability **falls daily**, so the Brain visibly forgets, which drives spaced reviews. |

### 3.2 Calibration: does the learner know what they know?

- Before each answer: "How sure are you?" (3 levels is enough).
- Track the **calibration gap** per concept: confidence minus accuracy.
- Overconfident concepts are flagged and prioritised; confident errors get rich feedback (hypercorrection).
- This targets the video "illusion of learning" in section 1. **Most quiz tools don't do this. It is our strongest
  differentiator.**

### 3.3 How topics connect: a prerequisite map

- Knowledge Space Theory (Doignon & Falmagne, 1985; used by ALEKS): concepts form a prerequisite graph.
- The **outer fringe** is what the learner is *ready to learn next*. ALEKS reports that learners succeed about
  93% of the time on items picked from the outer fringe.
- For us: the Planner builds the graph from the transcript (the model proposes), and edges are checked (code and
  Reviewer verify). Recommendations come from the fringe, not a fixed order.
- We already have a version of this: `builds_on` and `recall.py` (guess the root cause, Reviewer confirms).

### 3.4 Confusions and misconceptions

- Record **which concepts the learner mixes up** (for AWS: S3 vs EBS vs EFS, security groups vs NACLs).
- Confused pairs get **interleaved discrimination questions** ("which one fits this case, and why not the other?").
- This generalises today's maths-only mistake classifier in `learner.py`.

### 3.5 What we keep from the current Brain

- Only checked evidence updates the Brain (the Reviewer gate).
- A pattern only drives behaviour after it has been seen at least twice (`CONFIRM = 2`).
- Every entry keeps its evidence and its effect on behaviour (`learner.view`).

## 4. The loop, per lecture segment

1. **Before:** 1–2 pretest questions (pretesting effect).
2. **Watch** the segment.
3. **After:** 2–3 retrieval questions, with confidence asked first (interpolated testing, calibration).
4. **Feedback** with a link to the exact moment in the video (timestamp), so rewatching is targeted, not rereading.
5. **Brain update:** mastery (BKT), memory (FSRS), calibration, confusions.
6. **Later:** spaced, interleaved reviews scheduled by FSRS, prioritising overconfident and confused concepts.

## 5. Self-correction for transcript-based questions

Our hackathon strength carries over. Questions generated from transcripts are mostly good, but not always:

- Recent studies find LLM-generated multiple-choice questions mostly meet item-writing standards, with relevance
  around 89–94% and answerability around 94–97%. That is good, but it means **about 1 in 20 questions can be
  unanswerable or off-topic.** Transcripts beat video frames as the source context.
- **Reviewer rules (in code wherever possible):**
  - Every question must cite the transcript span (with timestamp) that supports its answer. No span, no question.
  - A blind solve: the Reviewer answers from the cited span only. It must match the Tutor's key.
  - Distractors must not also be supported by the transcript.
  - Failed items go back to the Tutor once, then are dropped (same as today).

## 6. The 3D brain: make it a real view of the model, not decoration

The risk is real: **decorative graphics can hurt learning.** Meta-analyses of the "seductive details" effect find
learning drops when appealing but irrelevant material is added (g ≈ −0.33), and Mayer's coherence principle says to
leave extraneous material out. Graphics can raise *liking* without raising learning (Sung & Mayer, 2012).

The counter-evidence is just as relevant: **open learner models** (showing learners their own model) help
metacognition. A 2020 systematic review found positive effects on self-regulated learning, and learners who could see
their model chose what to work on better.

**Design rule:** every visual property of the brain must encode a number from section 3, and one click must lead to
an action.

| Visual | Encodes |
|---|---|
| Region / cluster | A subject → topic (e.g. AWS → Storage → S3) |
| Size | How much of the course covers it |
| Colour | Mastery (BKT) |
| Brightness / glow | Retrievability *today* (FSRS). It visibly dims as the learner forgets |
| Pulse | Due for review now |
| Warning outline | Overconfident (calibration gap) |
| Links between regions | Prerequisites, and confused pairs |
| Click | The topic's evidence and a "review now" button |

Always pair the 3D view with a plain list ("3 topics due, 1 overconfident"). The list does the work; the brain makes
the model visible and motivating. **This is a hypothesis to test with real learners, not a proven benefit.**

## 7. Getting the transcript

**Goal: work on every platform** (Zoom, Udemy, Coursera, DataCamp, …). Priority: Udemy, then Coursera; first test
on DataCamp (my AWS course).

### 7.1 What the platforms' terms say

| Platform | Captions in the player? | Terms on extracting them |
|---|---|---|
| **Udemy** | Yes | Could not read the terms (site blocked the request). Existing caption extensions warn they *may conflict* with Udemy's Terms. **Unverified: read before building.** |
| **Coursera** | Yes; some courses offer a subtitle download | Acceptable Use Policy prohibits "content, data, or text scraping … through manual, mechanical, or automated means including by the use of bots or other similar software". **Reading captions from the page is out.** |
| **DataCamp** | Yes, in 17 languages; not downloadable | DataCamp's *Recruit* terms prohibit "any automated means or form of scraping or data extraction to … download, query or otherwise collect information". The main learning terms were not checked; **assume the same until verified.** |

### 7.2 Recommended capture: one method that works everywhere

**Tab audio, transcribed on the learner's side.** The plugin records only the audio already playing in the learner's
own tab and transcribes it. It never reads the platform's pages, captions or data, and it works the same on Zoom,
Udemy, Coursera, DataCamp and YouTube.

- **Capture:** Chrome MV3 `tabCapture.getMediaStreamId` plus an offscreen document (Chrome 116+), started by a click.
- **Transcription, preferred:** a local Whisper model (e.g. faster-whisper) on the learner's machine. Free, and the
  audio never leaves the device, which helps with POPIA and with course copyright.
- **Transcription, cloud option:** Amazon Transcribe **batch** in eu-north-1 (no streaming in that Region).
  **Checked: Transcribe is on the Paid plan list only, and the project is on the free plan**, so it is unavailable
  until the project upgrades. A faster-whisper worker in our own container works on either plan.
- **Store the transcript only, never the audio.** Keep it private to the learner's own Brain; never share or
  redistribute it.
- **Also offer manual import** (paste or upload a transcript the learner is allowed to use, e.g. their own notes or
  a host-provided Zoom VTT).

**Still a legal question, not settled:** recording course audio for personal study may still fall under a
platform's copying clauses. For my own testing on my own account the risk is low. **Before launching as a product,
get a legal opinion or a platform partnership.**

### 7.3 All capture routes compared

| Source | Best route | Notes |
|---|---|---|
| **Course platforms** (Udemy, others) | Read the captions the player already loads (the browser TextTrack API) | Cheapest, instant, no audio processing. Several existing extensions do this. Those extensions warn that it **may conflict with Udemy's Terms of Service**. I could not fetch Udemy's terms (the site blocked the request), so **read them before building**. Safest: personal study use only, nothing redistributed or stored beyond the learner's own Brain. |
| **Zoom, as host** | Zoom Cloud Recording API: `recording.transcript_completed` webhook, VTT file | Needs the host's account and cloud recording. |
| **Zoom, as participant** | Ask the host for the transcript; else capture tab audio after consent | Chrome MV3: `tabCapture.getMediaStreamId` plus an offscreen document (Chrome 116+). |
| **No captions at all** | Tab audio → transcription after the session | **Amazon Transcribe in eu-north-1 is batch only; streaming is not offered there** (checked on AWS's endpoints page). Our project can't use other Regions, so live captions via AWS are out. Batch after each segment works. A local Whisper model is the alternative. |

**Consent (South Africa):** RICA allows a party to a conversation to record it (one-party consent), but POPIA
governs storing and processing others' personal information in that recording. Plan: a clear in-app consent prompt,
transcript only (no audio kept), and a strong preference for host-provided transcripts. This is not legal advice.

**Plan check (done 17 Nov):** the project is on the **free plan**. Amazon Transcribe is Paid-plan only. Amazon
Bedrock is on the free plan, but **no Claude model is available in-Region in eu-north-1** (only cross-Region
routing, which projects don't support), so the language model must come from the Anthropic API directly. See
`docs/design/architecture.md`.

## 8. What already exists in the market

- **Coursera Coach** answers questions and quizzes from lecture transcripts, but only inside Coursera.
- **NotebookLM** makes quizzes and flashcards from sources, but is not a true spaced-repetition system: it doesn't
  plan reviews weeks ahead.

**Our gap:** works across platforms (plugin); a persistent learner model with memory decay, calibration and
prerequisites; and self-checked questions tied to timestamps. Nobody above models *how sure* the learner is versus
*how right* they are.

## 9. Proposed first slice (for my AWS course)

1. Extension captures tab audio from one DataCamp lecture → local Whisper transcript → segments by topic →
   sends to the backend.
2. Planner builds topics and a prerequisite map; Tutor writes pretest and retrieval questions with cited spans;
   Reviewer verifies.
3. Learner answers with confidence → Brain updates mastery, memory (FSRS), calibration.
4. Brain view: three.js brain with the encodings in section 6, plus the plain due-list.
5. Next day: spaced review of yesterday's topics. **Success check:** does next-day recall beat my usual
   rewatching?

## 10. Open questions

- ~~Which platform is the AWS course on?~~ DataCamp. Target all platforms; Udemy, then Coursera, as priorities.
- Legal check on recording course audio for personal study, before any public release.
- Do we keep a maths path, or move fully to the online-course audience?
- Course quizzes and screen content (§11): how much a platform answer should count; how well quiz screens are
  detected; whether keeping full video is ever worth breaking "never audio".
- Studying across tabs and courses (§12): the false-alarm rate of "does this fit the course?"; whether two tabs
  can be recorded at once; vector search on DSQL; exam-outline licences.
- How do we evaluate it? Proposed: compare next-day and one-week recall on reviewed vs unreviewed topics in my own
  course, then a small pilot.

## 11. What the screen adds: slides, code and in-course quizzes

**Asked for on 19 December 2026:** while capturing, also take in what is on screen; notice when the course shows a
quiz, and record both its questions and how I answered, so the Brain knows the whole course; keep what is captured
until I delete it.

### 11.1 Slides and code alongside the transcript

- **Transcript first, slides as a supplement.** Yu et al. (2025, preprint) built questions from real classroom
  lectures and compared sources. Transcripts alone beat slide keyframes alone in every setting, and **combining
  both gave the best questions** (e.g. 38.36 → 41.09 on their answer-support score, GPT-4o-mini, one course). The
  gain is real but modest. This agrees with §5 ("transcripts beat video frames") and adds that frames help *with*
  the transcript.
- **How they used frames:** detect slide changes, keep one keyframe per slide, have a model describe each in text,
  then pick only the frames near the moment the question is about. **Giving the model everything (all transcript or
  all frames) gave the worst questions.**
- **Detecting a slide change** by comparing each frame with the last kept one (frame differencing) is an old, cheap
  method in lecture-video indexing (e.g. TalkMiner, 2010). A moving presenter causes false changes, so the
  threshold must be tuned on real lectures.
- **Rule for us:** keyframes when the screen changes, not continuous video, as *extra* context; questions still
  cite the transcript where they can. Questions that rest on a frame are marked image-based (F21).

### 11.2 In-course quizzes as Brain evidence

DataCamp lessons alternate short videos with exercises (multiple choice and coding), often with no audio. Audio
capture misses them completely. A quiz gives two different things:

1. **Content:** the question shows what the course thinks matters. Useful to the Planner and Tutor, no evidence
   about me.
2. **Evidence:** my answer. This is what would update the Brain, and needs care:
   - **Not every right answer means the same.** Knowledge-tracing research finds that answers after hints, after
     several tries or after a rapid guess are weaker, mixed evidence; the effect was clearest for wrong answers
     (CE-KT, 2026, on ASSISTments data). The authors warn their scores are not a measure of mastery.
   - **DataCamp exercises offer "Take Hint" and "Show Answer"** (each costs XP) and let you retry (from DataCamp's
     help pages; the page has since moved, so **not re-verified**).
   - **No confidence rating** is given on the platform, so these answers can't feed calibration (§3.2).
   - **Proposed rule:** count only a **first attempt without hint or shown answer**, as "platform" evidence, never
     for calibration. When unsure what happened, keep the question as content only. The research gives no weight
     for such evidence relative to our own questions, so the weight is a setting to fit from my data (M7).
   - **Who says it was a first try:** reading that from the screen is unreliable; asking me in the side panel
     ("First try, no hint? Yes / No") is one click and certain.

### 11.3 Knowing it is a quiz

- A vision model can label a frame "video", "quiz", "coding exercise" or "other". **No published accuracy exists
  for course screens like DataCamp's:** measure it on my own course (hand-label about 50 frames) before trusting it.
- A cheap first filter: the audio goes quiet and the screen changes. Only then ask the model.

### 11.4 Keeping what is captured

- **DataCamp's terms (§4.1):** no right "to download or store any Proprietary Materials in any medium" except the
  course's own downloads and the browser's cache; no scraping or mining data from the service. Keeping recordings
  of lessons or quizzes is storing their materials. Our current route (audio → transcript, audio deleted, §7.2)
  already sits close to this line; **keeping the full video is a full copy of the course**, a clear step further.
- **Options:**
  - **A. Keyframes kept until I delete them.** Matches F21 ("kept until the learner deletes them"). Small.
  - **B. Full video kept until I delete it.** Breaks the rule "store transcripts only, never audio" (video carries
    the audio). Roughly 0.2-1 GB per hour of video (estimate, depends on quality), on a laptop already short of
    memory and disk.
  - **C. Frames used, then deleted** (like audio today). Safest; loses the option to look back.
- **Zoom:** video shows other people's faces, which POPIA treats as personal information, more sensitive than a
  transcript. Personal study use only, as in §7.2; the legal check comes before anyone else uses it.
- **The capture notice must change** (F1): it now promises "never the web page itself".

### 11.5 Cost and load

- **Vision model:** an image costs ⌈width/28⌉ × ⌈height/28⌉ tokens, capped per model; a 1920×1080 frame is 1,560
  tokens on the standard tier, about **$0.0016 with Haiku 4.5** ($1 per million input tokens). Twenty keyframes per
  lecture is about $0.03. Cheap.
- **On the laptop:** sampling one frame a second into a canvas and comparing it is light; recording full video is
  heavier (encoding, disk). Measure both on my machine.
- **Open:** whether our development model route (the claude CLI) can take images; the Anthropic API can.

### 11.6 What this means for the spec (proposal, to agree before building)

1. **Extend F21:** while capturing, keep a keyframe whenever the screen changes; use keyframes near a segment as
   extra context for its questions; transcript first.
2. **New F25, course quizzes:** spot quiz screens; save each question as course content; after I confirm "first
   try, no hint", record my answer as platform evidence (never calibration).
3. **Keeping:** option A (keyframes until I delete them) fits the research and the rules; option B (full video)
   needs an explicit change to the "never audio" rule and is not recommended now.
4. **Measure in M7:** quiz-screen detection accuracy, keyframes per lecture, and question quality with and without
   keyframes on my own lectures (the Yu et al. comparison, repeated).

## 12. Studying across tabs and courses, notes, and the learner's goal

**Asked for on 20 December 2026**, after the first real capture of a DataCamp lesson:
1. Show the learner what is happening at each step.
2. Put material in the right course; when new material doesn't fit what the course has taught, ask whether it is a
   new course or the same one.
3. Keep the learner's own notes **and** the app's material (transcripts, slides), organised for study and exam prep.
4. Work across tabs: the learner chooses one tab or several; when they switch tabs, ask whether to record that tab.
5. Understand the learner's goal ("learn Python" vs "Python for a certificate") to help better.

### 12.1 What already exists in the code

- A course has a name, a platform and an optional exam outline (F18; only CLF-C02 is loaded). There is no goal,
  target date or starting level.
- Material is organised lecture → course; the course is chosen at Start. Lectures can't move between courses, and
  concepts belong to one course (unique per course by normalised name).
- One capture at a time: one tab, one recorder page, one lecture.
- The worker runs jobs strictly oldest first. **Seen on 20 Dec:** 13 screenshot readings ran before the audio was
  transcribed, so questions came later than they needed to.

### 12.2 Showing what is happening (no new research needed)

The panel says "sent → transcribing → questions are on their way" but stops there: it never says "3 questions
ready, open the quiz", nor what each screenshot turned out to be. Fixing this is plain engineering: one feed in the
panel, and transcription ahead of screenshot reading in the queue (a job priority). Low complexity.

### 12.3 Does new material fit the course?

- **No research found** on detecting that a learner has switched to another subject mid-session; this has to be
  measured on our own captures, like the screen reader (§11.3).
- **Our own measurement is a warning:** on a real lecture the Planner gave the same concept names only **51%** of
  the time across runs (`docs/evaluation/m2-planner.md`, M2d). "Fits the course" judged by matching concept names
  would raise false alarms. Comparing meaning (a model judging, or text embeddings) is more robust but must be
  measured.
- **Cold start:** a new course has nothing to compare against, so the check can only start after a few segments.
- **When to ask:** asking on the first slide is often wrong; asking after a whole lecture means data must move. A
  lecture moving to another course drags its concepts, questions, answers and Brain state with it, and concept
  names may clash in the target course.
- **Rule for us:** ask early but cheaply (after the first transcribed segment), never move data silently, and
  measure the false-alarm rate on labelled sessions before relying on it.

### 12.4 Notes and study material

- **Taking notes helps, and reviewing them helps most when it is self-testing**, not rereading (Friedman's review of
  the note-taking research, Harvard; Kobayashi's 2005 meta-analysis on the encoding effect of note-taking). This
  agrees with §2: rereading and summaries are low-value (Dunlosky et al., 2013).
- **Rule for us:** the library is not a place to reread. The learner's notes and the app's material, organised by
  course and exam domain, are sources for retrieval practice: questions can be made from the learner's own notes
  (the same Tutor and Reviewer, citing the note) and feed the same reviews.
- **Search:** plain text search is simple; search by meaning needs a vector index (new infrastructure). **To check:**
  whether Aurora DSQL, the planned production database, supports one; if not, it conflicts with the portability
  rules (database.md §2).
- **Platform terms:** keeping more course material as a study library goes further against "no right to store"
  (DataCamp terms §4.1, §11.4). Personal study only until the legal check.

### 12.5 Several tabs, and asking when the learner switches

Checked in Chrome's documentation (20 Dec):
- **Seeing a switch is possible without reading pages.** `tabs.onActivated` and `tabs.query` give a tab's id and
  window without the `tabs` permission; the URL and title need that permission. So the extension can notice "you
  switched tabs" and ask, without learning which site it is.
- **A click in our own panel cannot start capture.** Chrome grants a tab (activeTab) only after the toolbar icon, a
  keyboard shortcut from the commands API, a context-menu item or an omnibox suggestion. So "record this tab?" must
  be answered with the icon or a shortcut (e.g. Alt+Shift+V), not a button in the panel. The grant ends when the tab
  is closed or navigates to another site.
- **Recording two tabs at once:** one stream id per tab, each used in the one recorder page, is reported to work
  (an open-source sampler extension does it), but other sources say one capture at a time. **Must be tested.**
- **Agreed promises this touches:** the extension "never reads the course page" and asks for no `tabs` permission
  (CI-checked), capture is "only for the tab I'm on" (F2), and the notice says "only the tab you choose". Asking on
  a switch keeps the first promise (no URLs needed); recording several tabs changes F2 and the notice, so it needs a
  spec change and the learner's new consent. The learner chooses one-tab or multi-tab mode.
- **What a "study session" is:** today a capture is one lecture. Several tabs (video, docs, a quiz) need a session
  that holds several lectures, possibly in different courses (§12.3).

### 12.6 The learner's goal

- **Goal setting is part of self-regulated learning** (Zimmerman's forethought phase: setting goals and planning). A
  meta-analysis of 59 studies found it the weakest of the three phases for achievement (d = 0.32, against 0.53 for
  the performance phase and 0.47 for self-reflection), and **novices struggle most in this phase** (Li et al., 2018;
  Chinese school students, mostly correlational, so a weak guide for adults online).
- **Rule for us:** ask the goal once, simply (what, why: certificate or skill, target date, starting level), and let
  it shape what the AI writes (exam-style scenario questions weighted by exam domain for a certificate; practical
  understanding questions otherwise) and how reviews are prioritised before a date. The goal never changes scores
  or scheduling rules, which stay in code (AI rule 1).
- **A certificate means an exam outline** (F18). Only CLF-C02 is loaded; a Python certificate needs its outline
  (e.g. the Python Institute's PCEP syllabus). **To check:** each outline's licence before loading it.

### 12.7 Summary for the spec

| Request | Complexity in our code | Research | Changes an agreed rule? |
|---|---|---|---|
| Show what is happening (feed, transcription first) | Low | Not needed | No |
| Learner's goal → exam outline, question style, review priority | Medium | §12.6 (weak evidence; ask simply) | No |
| "Does this fit the course?" and moving a lecture | Medium | None found: measure on own sessions | No |
| Notes + material library, used for practice | Medium-high | §12.4 | Goes further against platform terms |
| Several tabs, ask on switch | High | §12.5 (Chrome checked; concurrent capture untested) | **Yes: F2, the notice** |

## 13. Spot the error: learning from planted mistakes (F19)

*Added 26 December 2026, before building F19. The spec cited two studies; they were checked here, and a recent
meta-analysis and the main boundary condition were added.*

**What helps.** In McLaren, Adams & Mayer (2015), middle-school learners who found, explained and fixed errors in
worked decimal problems did no better than problem solvers right after the lesson, but **better a week later**
(d = 0.33 on gains). The delayed effect, not an immediate one, is the repeated finding for erroneous examples.
Correcting someone else also raises effort: learners try harder for a "protégé" than for themselves (Chase et al.,
2009, the teachable-agent protégé effect).

**How much.** A 2025 meta-analysis (42 papers, 177 effect sizes) finds the overall effect of erroneous examples
**small** (g = 0.14), and larger when the error is **explained** (self-explanation prompts or an instructional
explanation) than when it is not.

**For whom.** Große & Renkl (2007): mixing correct and erroneous examples helped learners with **prior knowledge**, but
**hurt** learners without it, unless the errors were highlighted. Errors are worth catching once the right idea is
there; before that they can teach the wrong one.

**What this means for F19.**
- Use only concepts the learner has **already answered right** (prior knowledge), never new ones.
- Keep it a **separate, clearly labelled** round (as the spec says), and short: the effect is small.
- Put it with **reviews**, not straight after the lecture: the benefit is delayed.
- **Always explain** at the end: what was changed, the lecture's words, and where they were said.
- Where the learner has a confirmed confusion (F11), plant that one: it is the error most worth catching.
- Measure it before relying on it: catch rate per round, and the delayed effect on reviews of those concepts.

## 14. Using AI to tutor, not only to write questions

*Added 28 December 2026, after the first real session: "it still feels static". The learner asked for AI that knows
what they want to learn and why, where they are, and what they struggle with, and for notes they can work with.*

**A well-designed AI tutor helps a lot.** In a randomised crossover trial at Harvard (Kestin et al., 2025, 194
physics students), a purpose-built AI tutor produced about twice the median learning gain of an excellent
active-learning class (0.73 to 1.3 SD), in less time. Its design followed teaching research: one step at a time,
the student does the thinking, feedback on each step, grounded in the course's own material. The authors warn it may
not hold for tasks that need synthesis across many ideas.

**An unguarded chatbot can hurt.** In a field experiment with nearly 1,000 high-school students (Bastani et al., 2025,
PNAS), students with plain GPT-4 solved more practice problems but scored 0.19 SD *worse* on the exam taken without
it. A version told to give teacher-style hints, not answers, removed most of the harm (-0.01 SD). Doing the work for
the learner feels helpful and is not. A 2026 trial across 19 universities (7,200 students) found AI improved
proctored exam results when instructors designed it for their course, unlike generic tools.

**Explaining the mistake helps.** In computer-based learning, elaborated feedback (why it is right or wrong) had
an effect of 0.49, against 0.05 for right/wrong only and 0.32 for showing the right answer (Van der Kleij et al.,
2015, 40 studies), and more so for higher-order outcomes. Today the app shows the right answer and the quote.

**Explaining in your own words helps.** Self-explanation prompts: g = 0.55 across 64 studies (Bisra et al., 2018),
for remembering, explaining and applying, across subjects and levels.

**AI marking of free text is only moderately reliable.** LLM-to-human agreement on short answers is moderate
(QWK about 0.6 in a 2026 study) and drops for higher-level reasoning; individual criteria can disagree badly. So an
AI's verdict on a written explanation is fine as feedback, but must not change the Brain.

**What this means for the app.**
- The AI should *coach*, with the learner doing the thinking: hints before answers, questions back, never the answer
  to a question they are being tested on.
- Everything it says must rest on the learner's own course material (transcripts, screenshots, notes), with the
  timestamp, and say "your lectures don't cover this" rather than invent.
- It should use what the Brain knows: the goal and exam date (F27), mastery and memory, due reviews, confusions,
  overconfidence, and what is ready to learn next (prerequisites). Decisions about what to study stay in plain code;
  the AI explains and converses.
- Free-text answers get feedback, never a score.
- Notes stay the learner's own (rereading and summaries are low value, §2, §12.4); the AI helps them test themselves
  on notes, add to them, and find what they missed, rather than writing notes for them.
- Measure: questions answered right a week later on concepts the tutor was used for, against those it wasn't.

---

## Sources

- Dunlosky et al. (2013), *Improving Students' Learning With Effective Learning Techniques*: https://pubmed.ncbi.nlm.nih.gov/26173288/
- Szpunar, Khan & Schacter (2013), *Interpolated memory tests reduce mind wandering…*, PNAS: https://www.pnas.org/doi/pdf/10.1073/pnas.1221764110
- Carpenter et al. (2018), instructor fluency and the illusion of learning: https://eric.ed.gov/?id=EJ1172606
- Overcoming overconfidence in video lectures (interpolated testing): https://www.researchgate.net/publication/260482172
- Pretesting and online lectures: https://www.researchgate.net/publication/347120870 ; review: https://www.researchgate.net/publication/374157738
- Hypercorrection effect: https://en.wikipedia.org/wiki/Hypercorrection_(psychology) ; persistence over a week: https://link.springer.com/article/10.3758/s13423-011-0173-y
- FSRS algorithm: https://github.com/open-spaced-repetition/awesome-fsrs/wiki/The-Algorithm ; https://github.com/open-spaced-repetition/fsrs-rs
- BKT vs DKT: Khajah, Lindsey & Mozer (2016) https://arxiv.org/abs/1604.02416 ; Gervet et al. https://files.eric.ed.gov/fulltext/EJ1273917.pdf
- Knowledge Space Theory and ALEKS: https://jmatayoshi.github.io/publications/JMP2021_KST_ALEKS_preprint.pdf
- Open learner models and self-regulated learning (systematic review, 2020): https://www.sciencedirect.com/science/article/abs/pii/S0360131520300774 ; Bull & Kay: https://www.semanticscholar.org/paper/Open-Learner-Models-Bull-Kay/a52671044b34a73d896d3ecceaeca443b19508da
- Seductive details meta-analysis: https://www.researchgate.net/publication/257690772 ; Sung & Mayer (2012): https://www.sciencedirect.com/science/article/abs/pii/S0747563212000921
- LLM-generated MCQs from transcripts: https://public.websites.umich.edu/~kevynct/pubs/L_S_2024_WorkInProgress_Question_Generation_CRFinal2.pdf ; https://link.springer.com/article/10.1007/s11423-026-10646-7
- Amazon Transcribe endpoints (batch vs streaming by Region): https://docs.aws.amazon.com/general/latest/gr/transcribe.html
- Services on the free and paid plans of the new AWS experience: https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html
- Bedrock model availability by Region (in-Region vs cross-Region): https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html
- Chrome MV3 tab audio capture: https://github.com/GoogleChrome/developer.chrome.com/blob/main/site/en/docs/extensions/mv3/screen_capture/index.md
- Zoom transcripts via API: https://www.recall.ai/blog/7-apis-to-get-zoom-transcripts-a-comprehensive-guide
- Udemy transcript extensions and ToS warnings: https://github.com/pras-ops/udemy-transcript-extractor
- Coursera Terms of Use (Acceptable Use Policy): https://www.coursera.org/about/terms
- DataCamp terms on automated access: https://www.datacamp.com/terms-of-use-recruit-jobs ; subtitles: https://support.datacamp.com/hc/en-us/articles/360007678574-Are-DataCamp-s-video-subtitles-available-in-multiple-languages
- South Africa recording laws (RICA, POPIA): https://www.recordinglaw.com/south-africa/recording-laws/
- NotebookLM and Coursera Coach: https://notebooklm-guide.com/notebooklm-quiz-flashcard-upgrade-2026-enhanced/ ; https://agent-finder.co/reviews/coursera-coach
- Yu et al. (2025), *Context Selection and Rewriting for Video-based Educational Question Generation* (preprint): https://arxiv.org/abs/2504.19406
- *Correctness Is Not Homogeneous Evidence: a correctness-conditioned evidence-aware knowledge tracing model* (CE-KT, 2026, preprint): https://arxiv.org/abs/2608.22267
- TalkMiner, lecture webcast search by slide detection (2010): https://web.cs.ucdavis.edu/~hpirsiav/papers/talkminer_acm_mm10.pdf
- DataCamp Terms of Use, §4.1: https://www.datacamp.com/terms-of-use ; hints and XP (help page, moved): https://support.datacamp.com/hc/en-us/articles/360042332634-DataCamp-s-XP-and-Progress-An-Overview
- Claude vision, image token cost and limits: https://platform.claude.com/docs/en/build-with-claude/vision
- Chrome tabs API, which fields need the "tabs" permission: https://developer.chrome.com/docs/extensions/reference/api/tabs
- Chrome activeTab, which gestures grant a tab: https://developer.chrome.com/docs/extensions/develop/concepts/activeTab
- Recording several tabs (reported to work, untested here): https://github.com/CrazyJaime/JDSamps ; https://www.recall.ai/blog/how-to-build-a-chrome-recording-extension
- Friedman, *Notes on Note-Taking: Review of Research and Insights for Students and Instructors* (Harvard Initiative for Learning and Teaching): https://notalentgeek.github.io/note/note/project/project-independent/pi-mooc-coursera-learn-how-to-learn/document/20161213-0438-cet-2-harvard-note-taking-1.pdf
- McLaren, Adams & Mayer (2015), *Delayed Learning Effects with Erroneous Examples: a Study of Learning Decimals with a Web-Based Tutor*, IJAIED 25: https://link.springer.com/article/10.1007/s40593-015-0064-x
- Chase, Chin, Oppezzo & Schwartz (2009), *Teachable Agents and the Protégé Effect*, J. Science Education and Technology 18(4): https://eric.ed.gov/?id=EJ855299
- *A Framework for Learning From Erroneous Examples and Meta-Analysis of Empirical Research* (2025): https://www.researchgate.net/publication/397802573
- Große & Renkl (2007), errors help with prior knowledge, as summarised in Richey et al. (2019), *More confusion and frustration, better learning*: https://www.cs.cmu.edu/~bmclaren/pubs/RicheyEtAl-MoreConfusionAndFrustrationBetterLearningImpactOfErrEx-CompAndEd2019.pdf
- Kobayashi (2005), *What limits the encoding effect of note-taking? A meta-analytic examination*, Contemporary Educational Psychology 30, 242-262 (cited in Friedman)
- Li, Ye, Tang, Zhou & Hu (2018), self-regulation phases and academic performance, a meta-analysis: https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2018.02434/full
- Kestin et al. (2025), *AI tutoring outperforms in-class active learning: an RCT introducing a novel research-based design in an authentic educational setting*, Scientific Reports: https://moskaliuk.com/en/evidence/kestin-2025-ki-tutor-physik/
- Bastani et al. (2025), *Generative AI without guardrails can harm learning: Evidence from high school mathematics*, PNAS 122(26): https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4895486
- Li et al. (2026), *Instructor-designed AI improves learning in a randomized trial across 19 universities* (preprint): https://arxiv.org/abs/2611.19099
- Van der Kleij, Feskens & Eggen (2015), *Effects of Feedback in a Computer-Based Learning Environment on Students' Learning Outcomes: A Meta-Analysis*, Review of Educational Research: https://www.researchgate.net/publication/272923307
- Bisra et al. (2018), *Inducing Self-Explanation: a Meta-Analysis*, Educational Psychology Review: https://gwern.net/doc/psychology/spaced-repetition/2018-bisra.pdf
- Emirtekin (2026), *Automatic Short-Answer Grading in Sustainability Education: AI-Human Agreement*, JCAL: https://onlinelibrary.wiley.com/doi/10.1002/jcal.70160
