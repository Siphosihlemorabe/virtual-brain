# M2 evaluation: the Reviewer and the first real lecture runs

Date: 21 November 2026. Slice 1, M2c-1. Model for every prompt: `claude-haiku-4-5` through the claude CLI (dev).
Full results (including generated questions) stay in `data/validation/runs/`, which is never committed: the
lecture runs were made from course transcripts, so this page reports numbers and generic concept names only.

## 1. The Reviewer against the evaluation set (F6 quality bar)

Set: `backend/tests/eval/reviewer_cases.json`, 4 transcripts in our own words (one per CLF-C02 domain), 24
questions: 12 good, 12 with one planted fault each (every fault type twice).

| Measure | Result | Bar |
|---|---|---|
| Planted faults caught | **12 / 12** | all (F6) |
| Good questions passed (no false alarm) | **12 / 12** | none set |
| Live questions that are good | **100%** | at least 95% (F6) |

| Fault | Caught by | Caught |
|---|---|---|
| Paraphrased quote | code | 2 / 2 |
| Duplicate options | code | 2 / 2 |
| Concept not taught in the segment | code | 2 / 2 |
| Wrong key | blind solve | 2 / 2 |
| Two options correct | blind solve | 2 / 2 |
| Real quote that doesn't show the answer | blind solve | 2 / 2 |

Cost: 18 blind solves (the 6 code-caught faults needed no model call), 0 failed, 142 s in the model
(about 8 s each), $0.08 at list price.

**What this does and doesn't show.** The Reviewer catches the faults we thought of, on clean, short transcripts we
wrote. It says nothing about faults we didn't plant, or about messy real speech. Each fault type has only two
examples, so one more miss would be a large change. The F6 bar on *real* questions is the hand audit in M3.

## 2. Real lectures through the whole pipeline

| Lecture (course transcript, local only) | Segments | Concepts | Links | Questions | Flags | Time | Cost |
|---|---|---|---|---|---|---|---|
| Course introduction (2 min) | 1 | 0 | 0 | none written | 0 | 17 s | $0.007 |
| EC2 overview (3.4 min) | 1 | 4, all mapped to task 3.3 | 3 proposed | 3, all live | 0 | 156 s | $0.11 |

- **The introduction correctly produced nothing.** The Planner found no concept taught, so no questions were made
  (it only previews the course). This is the behaviour we wanted for intros and recaps.
- **EC2:** concepts "Amazon EC2", "EC2 instance categories", "EC2 configuration", "EC2 connection methods", each
  mapped to task statement 3.3 (compute services), with three links "… requires Amazon EC2". The links are sensible
  and stay `proposed` until learner evidence agrees.
- **Every quote was found word for word,** and its times came from the transcript's time ranges (the F24 fix in this
  step; before it, these files would have been read as untimed text).
- **Time:** about 2.5 minutes per segment, mostly the Tutor's call. Fine in the background, too slow to wait for.

## 3. Not reached yet: a real flag → fix → re-check

M2's "done when" asks for a *real* flag → fix → re-check in the log. In these runs the Tutor's questions all passed
first time, so it didn't happen. We are not forcing one. It will be checked again on more lectures (M2c-2's demo,
then M3); the mechanism itself is proven by the scripted pipeline tests and by the evaluation above.

## 4. What we noticed about question quality (for the M3 audit)

From reading the three live questions (locally):
- They are answerable and correct, and each cites the right moment.
- **Wrong options are often easy to rule out** (clearly about other services), so a question can be answered
  without really knowing the idea.
- **One question asks to recall a list of six names**, which tests remembering wording more than understanding.

Both are Tutor-prompt issues, not Reviewer issues: the Reviewer only checks a question is correct and answerable.
Candidate changes for a `tutor.v2` prompt, to judge after the M3 audit: wrong options that are plausible
mix-ups from the same course, and preferring "which fits this situation" over "list the names".

## 5. Problems found while running

- **The claude CLI lost `--json-schema` on Windows** when the system prompt had line breaks (the npm `.CMD` shim
  cuts the command line), so the model answered in prose. Fixed: the system prompt now goes in a file. Hidden since
  stage 0, step 5, because the only prompt then was one line.
- **Course transcripts copied as "title, mm:ss - mm:ss, paragraph"** were read as untimed text with the times
  inside the sentences. Fixed in F24's parser.
