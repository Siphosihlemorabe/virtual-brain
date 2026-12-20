"""One segment, start to finish (F4-F6): Planner → Tutor → Reviewer → fix once → re-check → store.

Runs as the "process_segment" job. Safe to run again: concepts are reused, and a segment that already has questions
is skipped, because questions are only written at the very end.
"""

import uuid
from dataclasses import dataclass, field
from typing import Any

from vb.agents import reviewer, tutor
from vb.agents.calls import Maker
from vb.agents.course_fit import judge_fit, worth_judging
from vb.agents.goals import goal_text
from vb.agents.planner import plan
from vb.agents.reviewer import Review, Shuffle, random_order, review
from vb.agents.schemas import DraftQuestion
from vb.agents.screenshots import SegmentShot, segment_shots
from vb.agents.tutor import fix_question, write_questions
from vb.core.config import get_settings
from vb.core.jobs.runner import Handler, JobContext
from vb.courses.repository import concepts_first_taught_in, concepts_for, get_lecture, get_segment
from vb.courses.schemas import Concept, Segment
from vb.llm.provider import LLMProvider
from vb.llm.service import provider_from_settings
from vb.quiz.repository import create_item, items_for_segment

AGENT = "Orchestrator"


def process_segment_handler(provider: LLMProvider | None = None, shuffle: Shuffle = random_order) -> Handler:
    """The job handler. Without a provider it uses the configured one (VB_LLM_PROVIDER) at run time."""

    def handle(payload: dict[str, Any], ctx: JobContext) -> None:
        chosen = provider or provider_from_settings(get_settings())
        process_segment(ctx, chosen, uuid.UUID(payload["segment_id"]), shuffle)

    return handle


@dataclass
class Outcome:
    """What happened to one question: its final version, the last review, and its story for review_log."""

    question: DraftQuestion
    review: Review
    status: str  # live | dropped
    maker: Maker  # who wrote the final version, as really used: ("tutor.v1", model), or tutor_fix after a fix
    fixed: bool  # True if the Tutor rewrote it after a flag
    log: list[dict[str, Any]] = field(default_factory=list)


def process_segment(
    ctx: JobContext, provider: LLMProvider, segment_id: uuid.UUID, shuffle: Shuffle = random_order
) -> None:
    found = get_segment(ctx.session, segment_id)
    if found is None:
        raise LookupError(f"segment {segment_id} not found")
    course, segment = found
    if items_for_segment(ctx.session, segment.id):
        ctx.log(AGENT, "info", "questions were already written for this segment; nothing to do")
        return

    concepts = plan(ctx, provider, course, segment)
    if not concepts:
        ctx.log(AGENT, "info", "no concepts taught in this segment, so no questions")
        return
    course_concepts = concepts_for(ctx.session, course.id)
    lecture = get_lecture(ctx.session, segment.lecture_id)
    taught_here = {c.id for c in concepts_first_taught_in(ctx.session, [segment.id])}
    others = len([c for c in course_concepts if c.id not in taught_here])
    if lecture and worth_judging(lecture.source, segment.position, others, lecture.fit is not None):
        judge_fit(ctx, provider, course, lecture, segment, concepts)  # F28: noted; the learner decides
    shots = segment_shots(ctx.session, segment)  # F21: only this segment's own screenshots
    if shots:
        ctx.log(AGENT, "info", f"{len(shots)} screenshot(s) of this segment shown to the Tutor")

    goal = goal_text(course.goal, course.exam_code)  # F27
    drafts, tutor_maker = write_questions(ctx, provider, segment, concepts, course_concepts, shots, goal)
    outcomes = [
        _review_and_fix(ctx, provider, n, draft, tutor_maker, segment, concepts, course_concepts, shuffle, shots, goal)
        for n, draft in enumerate(drafts, start=1)
    ]
    for n, outcome in enumerate(outcomes, start=1):
        _store(ctx, n, segment, outcome)

    live = [o for o in outcomes if o.status == "live"]
    corrected = [o for o in live if o.fixed]
    ctx.log(
        AGENT,
        "info",
        f"{len(outcomes)} questions: {len(live)} live ({len(corrected)} corrected by the Reviewer), "
        f"{len(outcomes) - len(live)} dropped",
    )


def _review_and_fix(
    ctx: JobContext,
    provider: LLMProvider,
    n: int,
    draft: DraftQuestion,
    tutor_maker: Maker,
    segment: Segment,
    concepts: list[Concept],
    course_concepts: list[Concept],
    shuffle: Shuffle,
    shots: list[SegmentShot],
    goal: str,
) -> Outcome:
    """Check; if flagged, the Tutor fixes it ONCE and it is checked again: then live, or dropped."""
    first = review(ctx, provider, draft, segment, concepts, course_concepts, shuffle, screenshots=shots)
    if first.passed:
        ctx.log(reviewer.AGENT, "info", f"q{n} passed")
        return Outcome(draft, first, "live", tutor_maker, False, [{"step": "check", "passed": True, "problems": []}])

    ctx.log(reviewer.AGENT, "flag", f"FLAG q{n}: {'; '.join(first.problems)}")
    story: list[dict[str, Any]] = [{"step": "flag", "problems": first.problems}]

    fix, fix_maker = fix_question(ctx, provider, segment, concepts, draft, first.problems, shots, goal)
    ctx.log(tutor.AGENT, "fix", f"fix q{n}: {fix.what_changed}")
    story.append({"step": "fix", "what_changed": fix.what_changed, "before": draft.model_dump()})

    again = review(ctx, provider, fix.question, segment, concepts, course_concepts, shuffle, screenshots=shots)
    story.append({"step": "recheck", "passed": again.passed, "problems": again.problems})
    if again.passed:
        ctx.log(reviewer.AGENT, "recheck", f"re-check q{n}: passed")
        return Outcome(fix.question, again, "live", fix_maker, True, story)
    ctx.log(reviewer.AGENT, "recheck", f"re-check q{n}: still failing ({'; '.join(again.problems)}); dropped")
    return Outcome(fix.question, again, "dropped", fix_maker, True, story)


def _store(ctx: JobContext, n: int, segment: Segment, outcome: Outcome) -> None:
    """Live and dropped questions are both kept: dropped ones are how we measure the Reviewer (M2c)."""
    if outcome.review.concept_id is None:  # only a dropped question can get here; the log already has its story
        ctx.log(reviewer.AGENT, "info", f"q{n} not stored: it tests no concept of this segment")
        return
    prompt_version, model = outcome.maker
    span, shot = outcome.review.span, outcome.review.shot
    # Where to rewatch: the quote's lines in the transcript, or the moment the screenshot was taken (F21).
    start, end = (shot.at_s, shot.at_s) if shot else (span.start, span.end) if span else (None, None)
    create_item(
        ctx.session,
        concept_id=outcome.review.concept_id,
        segment_id=segment.id,
        question=outcome.question.question,
        options=outcome.question.options,
        key_index=outcome.question.key_index,
        cited_start_s=start,
        cited_end_s=end,
        cited_quote=outcome.question.quote,
        distractor_concepts=outcome.review.option_concept_ids,
        status=outcome.status,
        review_log=outcome.log,
        prompt_version=prompt_version,
        model=model,
        screenshot_id=shot.screenshot_id if shot else None,
    )
