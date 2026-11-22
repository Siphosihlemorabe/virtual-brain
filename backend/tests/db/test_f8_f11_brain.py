"""F8-F11 together: the Brain's state per concept, rebuilt from the attempts log (minus excluded answers)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.learning import repository as brain_store
from vb.learning.brain import rebuild_concept
from vb.learning.memory import retrievability
from vb.learning.schemas import ConceptState
from vb.quiz import repository as quiz

DAY1 = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


class World:
    """A learner with one concept (S3) and one question about it whose option 1 describes EBS."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.learner = create_learner(session).id
        course = courses.create_course(session, self.learner, "AWS", None, None)
        lecture = courses.create_lecture(session, course.id, "Storage", "text", [[Cue(None, None, "S3 stores.")]])
        [segment] = courses.segments_for(session, lecture.id)
        self.s3, _ = courses.find_or_create_concept(session, course.id, "Amazon S3", "", segment.id)
        self.ebs, _ = courses.find_or_create_concept(session, course.id, "Amazon EBS", "", segment.id)
        self.item = quiz.create_item(
            session,
            concept_id=self.s3.id,
            segment_id=segment.id,
            question="Where are objects stored?",
            options=["In S3 buckets", "On EBS volumes", "In a VPC", "In IAM"],
            key_index=0,
            cited_start_s=None,
            cited_end_s=None,
            cited_quote="S3 stores.",
            distractor_concepts=[None, self.ebs.id, None, None],
            status="live",
            review_log=[],
            prompt_version="tutor.v1",
            model="fake",
        )

    def answer(self, chosen: int, confidence: float, at: datetime) -> uuid.UUID:
        attempt = quiz.record_attempt(
            self.session,
            learner_id=self.learner,
            item_id=self.item.id,
            chosen_index=chosen,
            correct=chosen == 0,
            confidence=confidence,
            seconds_taken=5.0,
            answered_at=at,
        )
        return attempt.id

    def rebuild(self) -> None:
        rebuild_concept(self.session, self.learner, self.s3.id, now=DAY1 + timedelta(days=30))

    def state(self) -> ConceptState | None:
        return brain_store.get_state(self.session, self.learner, self.s3.id)


@pytest.fixture
def world(session: Session) -> World:
    return World(session)


def test_f8_one_right_answer_gives_0_5573(world: World) -> None:
    world.answer(0, 0.6, DAY1)
    world.rebuild()
    state = world.state()
    assert state is not None and state.p_mastery == pytest.approx(0.5573, abs=1e-4)
    assert state.first_attempt_at == DAY1 and not state.mastered


def test_f8_mastered_needs_a_right_answer_on_a_later_day(world: World) -> None:
    for minute in (0, 2, 4):
        world.answer(0, 0.9, DAY1 + timedelta(minutes=minute))
    world.rebuild()
    assert world.state().p_mastery == pytest.approx(0.9608, abs=1e-4) and not world.state().mastered  # type: ignore[union-attr]

    world.answer(0, 0.9, DAY1 + timedelta(days=1))
    world.rebuild()
    state = world.state()
    assert state is not None and state.mastered and state.last_correct_on_later_day_at == DAY1 + timedelta(days=1)


def test_f9_the_memory_card_is_stored_and_decays(world: World) -> None:
    world.answer(0, 0.6, DAY1)
    world.rebuild()
    card = world.state().card  # type: ignore[union-attr]
    assert retrievability(card, DAY1 + timedelta(days=7)) < retrievability(card, DAY1 + timedelta(days=1)) < 1.0


def test_f10_recent_answers_and_the_overconfidence_count_are_kept(world: World) -> None:
    for minute in range(5):
        world.answer(1, 0.9, DAY1 + timedelta(minutes=minute))  # wrong while sure, five times
    world.rebuild()
    state = world.state()
    assert state is not None and len(state.recent) == 5
    assert state.overconfident_seen == 2  # flagged after the 4th and 5th answers: confirmed


def test_f11_choosing_a_tagged_distractor_counts_a_confusion(world: World) -> None:
    first = world.answer(1, 0.6, DAY1)
    second = world.answer(1, 0.6, DAY1 + timedelta(minutes=1))
    world.answer(2, 0.6, DAY1 + timedelta(minutes=2))  # untagged wrong option: no confusion
    world.rebuild()
    [confusion] = brain_store.confusions_for(world.session, world.learner)
    assert (confusion.concept_id, confusion.confused_with_id, confusion.count) == (world.s3.id, world.ebs.id, 2)
    assert confusion.evidence == [first, second] and confusion.confirmed


def test_f20_excluded_answers_are_left_out_of_the_rebuild(world: World) -> None:
    world.answer(1, 0.9, DAY1)
    report = quiz.create_report(world.session, world.item.id, world.learner, "wrong")
    quiz.exclude_attempts(world.session, world.learner, world.item.id, "ai_wrong", report.id)
    world.rebuild()
    assert world.state() is None  # no answers left that count
    assert brain_store.confusions_for(world.session, world.learner) == []


def test_f8_rebuilding_twice_gives_the_same_brain(world: World) -> None:
    world.answer(0, 0.6, DAY1)
    world.answer(1, 0.9, DAY1 + timedelta(days=2))
    world.rebuild()
    first = world.state()
    world.rebuild()
    assert world.state() == first
