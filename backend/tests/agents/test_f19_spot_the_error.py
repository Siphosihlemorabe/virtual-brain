"""F19: a "Spot the error" round. From a quote the Reviewer already checked, one part is swapped; code checks the
swap, the Reviewer confirms the quote contradicts the planted statement and solves the fix blind from the quote; the
planted question never joins the normal quiz, reviews or practice."""

import uuid
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy.orm import Session

from vb.agents.schemas import BlindSolveReply, ContradictionReply, SpotDraft
from vb.agents.spot_error import spot_the_error_handler
from vb.core.db import utcnow
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import run_job
from vb.courses.repository import course_owner, find_or_create_concept
from vb.courses.schemas import Course, Segment
from vb.learning.repository import replace_confusions
from vb.llm.fake import FakeProvider
from vb.quiz import repository as quiz
from vb.quiz.schemas import Item

NewSegment = Callable[..., tuple[Course, Segment]]
CONCEPT = "Shared responsibility model"
QUOTE = "AWS is responsible for security of the cloud"
GOOD = SpotDraft(
    right_part="of the cloud", wrong_part="in the cloud", other_fixes=["of the code", "of your data", "of the users"]
)


class Studied:
    """A course with one concept, a live question about it (with a checked quote) and an answer to it."""

    def __init__(self, session: Session, new_segment: NewSegment, answered_right: bool = True) -> None:
        self.session = session
        self.course, self.segment = new_segment()
        owner = course_owner(session, self.course.id)
        assert owner is not None
        self.learner = owner
        self.concept = find_or_create_concept(session, self.course.id, CONCEPT, "Who secures what.", self.segment.id)[0]
        self.source = quiz.create_item(
            session, concept_id=self.concept.id, segment_id=self.segment.id, question="Who secures the hardware?",
            options=["AWS", "You", "Both", "Neither"], key_index=0, cited_start_s=5.0, cited_end_s=10.0,
            cited_quote=QUOTE, distractor_concepts=[None] * 4, status="live", review_log=[],
            prompt_version="tutor.v3", model="fake",
        )  # fmt: skip
        quiz.record_attempt(
            session, learner_id=self.learner, item_id=self.source.id, chosen_index=0 if answered_right else 1,
            correct=answered_right, confidence=0.6, seconds_taken=5.0, answered_at=utcnow() - timedelta(days=2),
        )  # fmt: skip

    def run(self, provider: FakeProvider) -> list[Item]:
        job = jobs.enqueue(
            self.session, "spot_the_error", {"course_id": str(self.course.id), "learner_id": str(self.learner)}
        )
        handler = spot_the_error_handler(provider, shuffle=lambda n: list(range(n)))
        run_job(self.session, job.id, {"spot_the_error": handler})
        return quiz.spot_items_for_concepts(self.session, [self.concept.id], self.learner, live_only=False)


def replies(draft: SpotDraft = GOOD, blind: str = "A", contradicts: bool = True) -> FakeProvider:
    return FakeProvider(
        {
            SpotDraft: draft.model_dump_json(),
            BlindSolveReply: BlindSolveReply(answer=blind, supported=[blind], reason="The quote.").model_dump_json(),
            ContradictionReply: ContradictionReply(contradicts=contradicts, reason="Of, not in.").model_dump_json(),
        }
    )


def test_f19_one_part_of_a_checked_quote_is_swapped_and_the_round_is_ready(
    session: Session, new_segment: NewSegment
) -> None:
    studied = Studied(session, new_segment)
    [item] = studied.run(replies())

    assert item.status == "live"
    assert item.planted == {
        "wrong": "in the cloud",
        "right": "of the cloud",
        "statement": "AWS is responsible for security in the cloud",
    }
    assert "AWS is responsible for security in the cloud" in item.question
    assert item.options[item.key_index] == "of the cloud"
    assert (item.cited_quote, item.cited_start_s, item.segment_id) == (QUOTE, 5.0, studied.segment.id)  # for the end
    assert item.prompt_version.startswith("tutor_spot.v")


def test_f19_the_reviewer_must_find_that_the_quote_contradicts_the_statement(
    session: Session, new_segment: NewSegment
) -> None:
    [item] = Studied(session, new_segment).run(replies(contradicts=False))
    assert item.status == "dropped"


def test_f19_the_fix_must_be_solved_blind_from_the_quote(session: Session, new_segment: NewSegment) -> None:
    [item] = Studied(session, new_segment).run(replies(blind="C"))
    assert item.status == "dropped"


def test_f19_a_swap_that_fails_in_code_never_reaches_the_reviewer(session: Session, new_segment: NewSegment) -> None:
    provider = replies(SpotDraft(right_part="of the clouds", wrong_part="in it", other_fixes=["a", "b", "c"]))
    [item] = Studied(session, new_segment).run(provider)
    assert item.status == "dropped"
    assert len(provider.calls) == 1  # only the Tutor: no blind solve, no contradiction check


def test_f19_a_concept_never_answered_right_gets_no_round(session: Session, new_segment: NewSegment) -> None:
    provider = replies()
    assert Studied(session, new_segment, answered_right=False).run(provider) == []
    assert provider.calls == []


def test_f19_a_confirmed_confusion_is_what_gets_planted(session: Session, new_segment: NewSegment) -> None:
    studied = Studied(session, new_segment)
    other = find_or_create_concept(session, studied.course.id, "IAM", "Who can do what.", studied.segment.id)[0]
    replace_confusions(session, studied.learner, studied.concept.id, {other.id: [uuid.uuid4(), uuid.uuid4()]})
    provider = replies()  # proposes "in the cloud", not IAM

    [item] = studied.run(provider)

    assert "IAM" in provider.calls[0][1]  # the Tutor was told what to plant
    assert item.status == "dropped" and len(provider.calls) == 1  # it didn't use it, so code turned it down


def test_f19_planted_questions_stay_out_of_the_quiz_reviews_and_practice(
    session: Session, new_segment: NewSegment
) -> None:
    studied = Studied(session, new_segment)
    [item] = studied.run(replies())

    assert item.id not in {i.id for i in quiz.live_items_for_segments(session, [studied.segment.id])}
    live = quiz.live_items_for_concepts(session, [studied.concept.id])
    assert item.id not in {i.id for i in live.get(studied.concept.id, [])}
    assert quiz.live_counts_by_concept(session, [studied.concept.id]) == {studied.concept.id: 1}  # the source only


def test_f19_a_second_round_waits_until_the_first_is_answered(session: Session, new_segment: NewSegment) -> None:
    studied = Studied(session, new_segment)
    studied.run(replies())
    provider = replies()
    assert len(studied.run(provider)) == 1 and provider.calls == []
