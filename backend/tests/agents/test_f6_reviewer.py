"""F6: the Reviewer checks a question in code, then solves it blind from the quote alone."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from vb.agents.reviewer import review
from vb.agents.schemas import BlindSolveReply, DraftQuestion
from vb.core.jobs.runner import JobContext
from vb.courses.repository import find_or_create_concept
from vb.courses.schemas import Concept, Course, Segment
from vb.llm.fake import FakeProvider

NewSegment = Callable[..., tuple[Course, Segment]]


def reverse(n: int) -> list[int]:
    """Show the options last-first, so the test proves the blind answer is mapped back to the right option."""
    return list(range(n))[::-1]


GOOD = DraftQuestion(
    concept="Shared responsibility model",
    question="Under the shared responsibility model, who secures the hardware that runs the cloud?",
    options=["AWS", "The customer", "Both equally", "Neither"],
    key_index=0,
    quote="AWS is responsible for security of the cloud: the hardware, the network and the facilities",
    option_concepts=[None, "Security in the cloud", None, None],
)


def blind(answer: str, supported: list[str]) -> FakeProvider:
    reply = BlindSolveReply(answer=answer, supported=supported, reason="From the quote.")
    return FakeProvider({BlindSolveReply: reply.model_dump_json()})


def setup(session: Session, new_segment: NewSegment) -> tuple[Segment, list[Concept], list[Concept]]:
    """A segment teaching the shared responsibility model; the course also knows 'Security in the cloud'."""
    course, segment = new_segment()
    shared, _ = find_or_create_concept(
        session, course.id, "Shared responsibility model", "Who secures what.", segment.id
    )
    inside, _ = find_or_create_concept(session, course.id, "Security in the cloud", "What you secure.", segment.id)
    return segment, [shared], [shared, inside]


def test_f6_a_good_question_passes_with_times_taken_from_the_transcript(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    segment, here, course = setup(session, new_segment)
    # Shown reversed, "AWS" (option 0) is the 4th letter, D.
    result = review(ctx, blind("D", ["D"]), GOOD, segment, here, course, shuffle=reverse)
    assert result.problems == []
    assert (result.span.start, result.span.end) == (5.0, 15.0)  # type: ignore[union-attr]
    assert result.concept_id == here[0].id


def test_f6_the_blind_solve_never_sees_the_key(session: Session, ctx: JobContext, new_segment: NewSegment) -> None:
    segment, here, course = setup(session, new_segment)
    provider = blind("D", ["D"])
    review(ctx, provider, GOOD, segment, here, course, shuffle=reverse)
    [(_, sent)] = provider.calls
    assert "A. Neither\nB. Both equally\nC. The customer\nD. AWS" in sent  # shuffled order
    assert GOOD.quote in sent and GOOD.question in sent
    assert "key" not in sent.lower()  # nothing says which option the Tutor marked correct


def test_f6_a_quote_that_is_not_in_the_transcript_is_flagged_without_spending_a_model_call(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    segment, here, course = setup(session, new_segment)
    paraphrase = GOOD.model_copy(update={"quote": "AWS looks after the physical data centres"})
    no_model = FakeProvider({})  # any call would fail the test
    result = review(ctx, no_model, paraphrase, segment, here, course, shuffle=reverse)
    assert result.problems == ["the quote was not found in this segment's transcript"]
    assert no_model.calls == []


def test_f6_every_code_problem_is_reported_together(session: Session, ctx: JobContext, new_segment: NewSegment) -> None:
    segment, here, course = setup(session, new_segment)
    broken = GOOD.model_copy(update={"concept": "Amazon S3", "options": ["AWS", "aws", "You"], "option_concepts": []})
    result = review(ctx, FakeProvider({}), broken, segment, here, course, shuffle=reverse)
    assert result.problems == [
        "the question is about 'Amazon S3', which is not one of this segment's concepts",
        "needs exactly 4 options, got 3",
        "options 0 and 1 are the same",
        "needs one option concept per option, got 0",
    ]


def test_f6_a_blind_answer_that_differs_from_the_key_is_flagged(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    segment, here, course = setup(session, new_segment)
    wrong_key = GOOD.model_copy(update={"key_index": 1})  # the Tutor marked "The customer" correct
    result = review(ctx, blind("D", ["D"]), wrong_key, segment, here, course, shuffle=reverse)
    assert result.problems == [
        "the blind solve chose 'AWS', not the key 'The customer'",
        "the quote does not support the key",
        "the quote also supports 'AWS'",
    ]


def test_f6_a_quote_that_supports_two_options_is_flagged(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    segment, here, course = setup(session, new_segment)
    result = review(ctx, blind("D", ["D", "B"]), GOOD, segment, here, course, shuffle=reverse)
    assert result.problems == ["the quote also supports 'Both equally'"]


def test_f6_option_concepts_are_linked_for_confusions_and_the_key_has_none(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    segment, here, course = setup(session, new_segment)
    names = ["Shared responsibility model", "security in the cloud", "Never taught", None]
    labelled = GOOD.model_copy(update={"option_concepts": names})
    result = review(ctx, blind("D", ["D"]), labelled, segment, here, course, shuffle=reverse)
    inside = course[1]
    assert result.option_concept_ids == [None, inside.id, None, None]  # key: none; unknown name: none
