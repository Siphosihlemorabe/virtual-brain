# M2d evaluation: how stable are the Planner's concepts?

Date: 21 November 2026. Model: `claude-haiku-4-5` through the claude CLI (dev). Tool:
`tools/validation/run_agents.py planner`. Full results stay in `data/validation/runs/` (never committed); this page
gives numbers and generic concept names only.

## Why

Concepts are the Brain's units: mastery, memory and confusions are stored per concept. The same EC2 lecture gave
4 concepts in one run and 6 in another, and 3 of the 6 got no question (the Tutor writes 2-3 per segment), so they
could never be measured. The research doc has no finding on how fine-grained concepts should be, so we measured.

## Method

- 6 transcripts: the 4 evaluation transcripts (our own words, one per CLF-C02 domain) and 2 course lectures
  (local only: a course introduction and an EC2 overview).
- The Planner read each one **3 times**, each run in a fresh course, so no run could reuse another's concepts.
  This is the worst case: inside a real course, known concepts are shown to the Planner and reused.
- Scores:
  - **Agreement**: the average overlap of concept names between every pair of runs (shared ÷ all, after
    normalising case, spacing and plurals). 1.0 = the same concepts every time.
  - **Concepts per segment.**
  - **Uncoverable share**: concepts beyond the 3 questions a segment can get (a lower bound on concepts the quiz
    can never measure).

## Results

| | planner.v1 (in use) | planner.v2 (tried) |
|---|---|---|
| Mean agreement | **0.891** | 0.754 |
| Agreement on the real EC2 lecture | **0.511** | 0.300 |
| Concepts per segment | 2.89 | **2.33** |
| Uncoverable share | 13.5% | **0%** |
| Failed calls | 0 of 18 | 0 of 18 |

Per transcript (agreement):

| Transcript | v1 | v2 |
|---|---|---|
| Cloud benefits (own words) | 0.833 | 1.0 |
| IAM access (own words) | 1.0 | 0.667 |
| Storage (own words) | 1.0 | 1.0 |
| Pricing (own words) | 1.0 | 0.556 |
| EC2 overview (course) | 0.511 | 0.300 |
| Course introduction (course) | 1.0 (none found, every time) | 1.0 (none found, every time) |

## What we learned

- **Short, clean transcripts are stable; real lectures are not.** v1 agrees almost fully on our own transcripts
  but only about half the time on the real EC2 lecture: four concepts each run, named differently
  ("Amazon EC2", "EC2"; "EC2 instance categories", "EC2 instance types").
- **v2 fixed the size and made the names worse.** Asking for 1-3 grouped concepts removed every uncoverable
  concept, but a group has no obvious name, so names drifted more ("EC2 Instance Connection Methods" vs
  "EC2 instance configuration and connection").
- **Decision: keep v1** (the rule agreed beforehand: keep v2 only if the numbers improve). v2's text is kept below
  for the record; the file was removed from the prompts, so it is not used.
- **Name agreement is a strict measure.** Some disagreements are the same idea in different words, which our
  simple name matching (M2a) cannot see. Two runs that differ only in wording count as disagreeing.

## What this means for the next steps

- Inside one course the problem is smaller than here, because the Planner is shown the course's known concepts
  and told to reuse their names. That reuse is what keeps a learner's Brain consistent; it was switched off in
  this measurement on purpose. Measuring it directly (two lectures that overlap, in one course) is the useful
  next test.
- Coverage (concepts with no question) remains a real gap with v1 (13.5%). Options for later, each to be measured
  the same way: let the Tutor see which concepts have no question yet; or a merge step for near-duplicate names,
  checked by code.
- One run of 3 per transcript is a small sample; differences of 0.1 between versions may be noise.

## planner.v2 (tried, not in use)

Changes from v1: "1 to 3 concepts, never more than 3"; "a good concept is one idea a learner could be asked a
question about, roughly the size of one exam task statement's sub-topic"; "group details under the idea they
belong to (for example, the steps of a process are one concept, not one concept per step)"; "don't list a service
or tool that is only mentioned"; "prefer adding to a broader known concept over creating a new narrow one". The
example was chosen not to come from any transcript we measured on.
