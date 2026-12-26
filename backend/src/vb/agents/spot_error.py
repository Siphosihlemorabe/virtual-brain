"""Spot the error (F19): a clearly labelled round in which one fact in a statement is wrong. Runs as the
"spot_the_error" job.

Research §13: finding and fixing a planted error helps memory a week later (McLaren et al., 2015), but only once the
learner knows the topic: before that, errors confuse (Große & Renkl, 2007). So only concepts the learner has already
answered right are used, confusions first (a confirmed mix-up, F11, is the most useful error to catch).

Each statement starts from a quote the Reviewer already found in the transcript, word for word (a live question's).
The Tutor proposes which part to swap and three other wrong fixes; code checks the swap (one part, really different,
not said elsewhere in the quote) and builds the statement itself; then the Reviewer confirms the quote contradicts the
statement, and solves the fix blind from the quote. A proposal that fails is dropped: a round can be smaller.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from vb.agents.calls import ask
from vb.agents.goals import goal_text
from vb.agents.reviewer import AGENT as REVIEWER
from vb.agents.reviewer import Shuffle, random_order, review
from vb.agents.schemas import ContradictionReply, DraftQuestion, SpotDraft
from vb.agents.tutor import AGENT as TUTOR
from vb.core.config import get_settings
from vb.core.jobs.runner import Handler, JobContext
from vb.courses import repository as courses
from vb.courses.schemas import Concept
from vb.learning import repository as learning
from vb.learning.confusions import is_confirmed
from vb.llm.provider import LLMProvider
from vb.llm.service import provider_from_settings
from vb.quiz import repository as quiz
from vb.quiz.schemas import Item

NEVER = datetime.max.replace(tzinfo=UTC)  # sorts after every real answer time
ROUND = 3  # statements per round: a short, separate activity, not a second quiz


@dataclass(frozen=True)
class Candidate:
    """A concept, with what the learner's answers say about it."""

    concept_id: uuid.UUID
    name: str
    answered_right: bool
    last_answered: datetime | None
    confused_with: str | None  # the concept it is confirmed to be mixed up with, if any
    waiting: bool  # it already has a planted question the learner hasn't answered


def choose_concepts(candidates: Sequence[Candidate], limit: int = ROUND) -> list[Candidate]:
    """Only concepts answered right at least once (prior knowledge first), none with a round waiting; confusions
    first, then the ones answered longest ago (the benefit shows a week later, so older is better)."""
    ready = [c for c in candidates if c.answered_right and not c.waiting]
    ready.sort(key=lambda c: (c.confused_with is None, c.last_answered or NEVER))
    return ready[:limit]


def plant(quote: str, right: str, wrong: str) -> str:
    """The quote with its first `right` swapped for `wrong`: one fact changed, everything else word for word."""
    return quote.replace(right, wrong, 1)


def _same(a: str, b: str) -> bool:
    return " ".join(a.lower().split()) == " ".join(b.lower().split())


def _says(text: str, part: str) -> bool:
    return " ".join(part.lower().split()) in " ".join(text.lower().split())


def check_plant(quote: str, right: str, wrong: str, fixes: Sequence[str], must_use: str | None = None) -> list[str]:
    """What is wrong with a proposed swap, in code, before any model checks it. Empty: it can be planted."""
    problems = []
    if not right.strip() or right not in quote:
        problems.append(f"the right part {right!r} is not in the quote word for word")
    if not wrong.strip():
        problems.append("the planted part is empty")
    elif _same(wrong, right):
        problems.append(f"the planted part {wrong!r} is the same as the right part, so nothing would be wrong")
    elif _says(quote, wrong):
        problems.append(f"the quote also says {wrong!r}, so the statement may still be true")
    if len(fixes) != 3:
        problems.append(f"needs 3 other fixes, got {len(fixes)}")
    for fix in fixes:
        if not fix.strip() or _same(fix, right) or _same(fix, wrong):
            problems.append(f"the fix {fix!r} is empty or the same as the right or the planted part")
    if must_use is not None and not _same(wrong, must_use):
        problems.append(f"a confirmed confusion: the planted part must be {must_use!r}, not {wrong!r}")
    return problems


def spot_the_error_handler(provider: LLMProvider | None = None, shuffle: Shuffle = random_order) -> Handler:
    def handle(payload: dict[str, Any], ctx: JobContext) -> None:
        chosen = provider or provider_from_settings(get_settings())
        spot_the_error(ctx, chosen, uuid.UUID(payload["course_id"]), uuid.UUID(payload["learner_id"]), shuffle)

    return handle


def spot_the_error(
    ctx: JobContext, provider: LLMProvider, course_id: uuid.UUID, learner_id: uuid.UUID, shuffle: Shuffle
) -> None:
    course = courses.get_course_for(ctx.session, course_id, learner_id)
    if course is None:
        ctx.log(TUTOR, "info", "the course is gone, so there is no round to make")
        return
    concepts = courses.concepts_for(ctx.session, course_id)
    chosen = choose_concepts(_candidates(ctx, concepts, learner_id))
    if not chosen:
        ctx.log(TUTOR, "info", "no concept answered right yet without a round waiting: answer some questions first")
        return
    by_id = {c.id: c for c in concepts}
    made = 0
    for candidate in chosen:
        made += _plant_one(
            ctx,
            provider,
            by_id[candidate.concept_id],
            concepts,
            candidate,
            goal_text(course.goal, course.exam_code),
            shuffle,
        )
    ctx.log(TUTOR, "info", f'{made} "Spot the error" statement(s) ready')


def _candidates(ctx: JobContext, concepts: list[Concept], learner_id: uuid.UUID) -> list[Candidate]:
    excluded = quiz.excluded_attempt_ids(ctx.session, learner_id)
    names = {c.id: c.name for c in concepts}
    confusions: dict[uuid.UUID, tuple[int, str]] = {}
    for confusion in learning.confusions_for(ctx.session, learner_id):
        other = names.get(confusion.confused_with_id)
        if (
            other
            and is_confirmed(confusion.count)
            and confusion.count > confusions.get(confusion.concept_id, (0, ""))[0]
        ):
            confusions[confusion.concept_id] = (confusion.count, other)
    waiting = {i.concept_id for i in quiz.spot_items_for_concepts(ctx.session, list(names), learner_id)}
    candidates = []
    for concept in concepts:
        attempts = [a.attempt for a in quiz.attempts_for_concept(ctx.session, learner_id, concept.id)]
        attempts = [a for a in attempts if a.id not in excluded]  # a disputed answer is no evidence either way
        candidates.append(
            Candidate(
                concept_id=concept.id,
                name=concept.name,
                answered_right=any(a.correct for a in attempts),
                last_answered=max((a.answered_at for a in attempts), default=None),
                confused_with=confusions.get(concept.id, (0, None))[1],
                waiting=concept.id in waiting,
            )
        )
    return candidates


def _source(ctx: JobContext, concept_id: uuid.UUID) -> Item | None:
    """A live question about the concept whose quote is in the transcript (not a screenshot's or a note's)."""
    items = quiz.live_items_for_concepts(ctx.session, [concept_id]).get(concept_id, [])
    return next((i for i in items if i.screenshot_id is None and i.note_id is None), None)


def _plant_one(
    ctx: JobContext,
    provider: LLMProvider,
    concept: Concept,
    concepts: list[Concept],
    candidate: Candidate,
    goal: str,
    shuffle: Shuffle,
) -> int:
    source = _source(ctx, concept.id)
    found = courses.get_segment(ctx.session, source.segment_id) if source else None
    if source is None or found is None:
        ctx.log(TUTOR, "info", f"{concept.name}: no checked quote to start from")
        return 0
    segment, quote = found[1], source.cited_quote
    must_use = candidate.confused_with
    inputs = {
        "goal": goal,
        "concept": f"{concept.name}: {concept.summary}",
        "quote": quote,
        "must_use": (
            f'The learner mixes up {concept.name} with {must_use}: the wrong part must be exactly "{must_use}".'
            if must_use
            else "Choose the wrong part yourself."
        ),
    }
    answer = ask(ctx, provider, TUTOR, "tutor_spot", inputs, SpotDraft)
    draft = answer.parsed
    prompt_version, model = answer.maker
    problems = check_plant(quote, draft.right_part, draft.wrong_part, draft.other_fixes, must_use)
    statement = plant(quote, draft.right_part, draft.wrong_part) if not problems else ""
    options = [draft.right_part, *draft.other_fixes]
    question = f"One thing in this statement is wrong: “{statement}” What should it say instead?"
    if not problems:
        as_question = DraftQuestion(
            concept=concept.name, question=question, options=options, key_index=0, quote=quote,
            option_concepts=[None] * len(options),
        )  # fmt: skip
        problems += review(ctx, provider, as_question, segment, [concept], concepts, shuffle).problems
    if not problems:
        verdict = ask(
            ctx,
            provider,
            REVIEWER,
            "reviewer_contradiction",
            {"quote": quote, "statement": statement},
            ContradictionReply,
        ).parsed
        if not verdict.contradicts:
            problems.append(f"the quote doesn't contradict the planted statement: {verdict.reason}")
    status = "dropped" if problems else "live"
    ctx.log(REVIEWER, "flag" if problems else "info", f"{concept.name}: {status}: {'; '.join(problems) or 'ok'}")
    quiz.create_item(
        ctx.session,
        concept_id=concept.id,
        segment_id=source.segment_id,
        question=question,
        options=options,
        key_index=0,
        cited_start_s=source.cited_start_s,
        cited_end_s=source.cited_end_s,
        cited_quote=quote,
        distractor_concepts=[None] * len(options),
        status=status,
        review_log=[{"step": "check", "passed": not problems, "problems": problems}],
        prompt_version=prompt_version,
        model=model,
        planted={"wrong": draft.wrong_part, "right": draft.right_part, "statement": statement},
    )
    return 0 if problems else 1
