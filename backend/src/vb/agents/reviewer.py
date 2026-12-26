"""The Reviewer (F6): checks a question in code, then has it solved blind from its quote alone.

Code first: the concept, the quote and the options are checked without any model call. Only a question that passes
is solved blind: a separate call that sees the question, the options in shuffled order and the quote, never the key.
Code then compares the blind answer with the key. (Research §5: about 1 in 20 generated questions is unanswerable.)

A question resting on a screenshot (F21) can't have its quote found in the transcript; code checks the screenshot is
one of the segment's instead, and the blind solve sees that screenshot alone (not even the Tutor's reading of it).
"""

import random
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from vb.agents.calls import ask
from vb.agents.checks import CitedSpan, check_options, find_quote, normalize_name
from vb.agents.schemas import BlindSolveReply, DraftQuestion
from vb.agents.screenshots import SegmentShot
from vb.core.jobs.runner import JobContext
from vb.courses.schemas import Concept, Segment
from vb.llm.provider import LLMProvider

AGENT = "Reviewer"
LETTERS = "ABCD"

# shuffle(n) returns the order to show n options in: order[position] = the option's original number.
Shuffle = Callable[[int], list[int]]


def random_order(n: int) -> list[int]:
    """A fresh random order, so the blind solve can't lean on position (e.g. a habit of picking B)."""
    order = list(range(n))
    random.shuffle(order)
    return order


@dataclass(frozen=True)
class Review:
    problems: list[str]  # empty = passed
    span: CitedSpan | None  # where the quote is in the transcript, with its times
    concept_id: uuid.UUID | None  # the segment concept the question tests
    option_concept_ids: list[uuid.UUID | None]  # per option, for confusions (F11); always None for the key
    solved_blind: bool = False  # False when the code checks already failed it, so no model call was made
    shot: SegmentShot | None = None  # the screenshot an image-based question rests on (F21)

    @property
    def passed(self) -> bool:
        return not self.problems


def review(
    ctx: JobContext,
    provider: LLMProvider,
    question: DraftQuestion,
    segment: Segment,
    segment_concepts: list[Concept],
    course_concepts: list[Concept],
    shuffle: Shuffle = random_order,
    *,
    screenshots: Sequence[SegmentShot] = (),
) -> Review:
    problems = []
    concept = {c.normalized_name: c for c in segment_concepts}.get(normalize_name(question.concept))
    if concept is None:
        problems.append(f"the question is about {question.concept!r}, which is not one of this segment's concepts")
    span, shot = None, None
    if question.screenshot is None:
        span = find_quote(question.quote, segment.lines)
        if span is None:
            problems.append("the quote was not found in this segment's transcript")
    else:
        shot = next((s for s in screenshots if s.label == question.screenshot), None)
        if shot is None:
            problems.append(f"the question rests on screenshot {question.screenshot}, which this segment doesn't have")
    problems += check_options(question.options, question.key_index)
    if len(question.option_concepts) != len(question.options):
        problems.append(f"needs one option concept per option, got {len(question.option_concepts)}")

    solved_blind = not problems  # only a question that passes in code is worth a model call
    if solved_blind:
        problems += _blind_solve(ctx, provider, question, shuffle, shot)
    return Review(
        problems=problems,
        span=span,
        concept_id=concept.id if concept else None,
        option_concept_ids=_option_concepts(question, course_concepts),
        solved_blind=solved_blind,
        shot=shot,
    )


def _blind_solve(
    ctx: JobContext, provider: LLMProvider, question: DraftQuestion, shuffle: Shuffle, shot: SegmentShot | None
) -> list[str]:
    order = shuffle(len(question.options))
    inputs = {
        "question": question.question,
        "options": "\n".join(f"{LETTERS[position]}. {question.options[i]}" for position, i in enumerate(order)),
    }
    if shot is None:  # from the quote alone
        reply = ask(ctx, provider, AGENT, "reviewer_blind", {**inputs, "quote": question.quote}, BlindSolveReply).parsed
    else:  # from the screenshot alone
        reply = ask(ctx, provider, AGENT, "reviewer_blind_image", inputs, BlindSolveReply, images=[shot.image]).parsed
    evidence = "quote" if shot is None else "screenshot"

    # Map the letters back to the options' original numbers.
    chosen = order[LETTERS.index(reply.answer)]
    supported = {order[LETTERS.index(letter)] for letter in reply.supported}
    key, options = question.key_index, question.options

    problems = []
    if chosen != key:
        problems.append(f"the blind solve chose {options[chosen]!r}, not the key {options[key]!r}")
    if key not in supported:
        problems.append(f"the {evidence} does not support the key")
    also = sorted(supported - {key})
    if also:
        problems.append(f"the {evidence} also supports " + ", ".join(repr(options[i]) for i in also))
    return problems


def _option_concepts(question: DraftQuestion, course_concepts: list[Concept]) -> list[uuid.UUID | None]:
    """The course concept each wrong option describes. Unknown names become None rather than a flag."""
    if len(question.option_concepts) != len(question.options):
        return [None] * len(question.options)
    by_name = {c.normalized_name: c.id for c in course_concepts}
    return [
        None if i == question.key_index or name is None else by_name.get(normalize_name(name))
        for i, name in enumerate(question.option_concepts)
    ]
