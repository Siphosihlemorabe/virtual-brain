"""F25: a course quiz answered right or wrong on the first try, without a hint, counts in the Brain as a "platform"
answer: it moves mastery (F8) and memory (F9), never calibration (F10: the platform asks no confidence). Its weight
is a setting (default: like one of our own answers)."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from tests.db.test_f8_f11_brain import DAY1, World
from vb.capture import repository as capture
from vb.core.config import Settings
from vb.courses.repository import get_segment
from vb.quiz import repository as quiz


@pytest.fixture
def world(session: Session) -> World:
    return World(session)  # a learner with the S3 concept (as in the F8-F11 tests)


def platform(world: World, outcome: str, at: object = DAY1) -> None:
    found = get_segment(world.session, world.s3.first_segment_id)
    assert found is not None
    course_quiz = capture.add_course_quiz(
        world.session, uuid.uuid4(), found[1].lecture_id, "Where are objects stored?", ["S3", "EBS"], [world.s3.id]
    )
    quiz.record_course_quiz_answer(world.session, world.learner, course_quiz.id, outcome, [world.s3.id], at)  # type: ignore[arg-type]


def test_f25_a_right_first_try_counts_like_one_of_our_answers(world: World) -> None:
    platform(world, "right_first_try")
    world.rebuild()
    state = world.state()
    assert state is not None and state.p_mastery == pytest.approx(0.5573, abs=1e-4)  # as F8's one right answer
    assert state.card.last_review is not None  # memory was reviewed too
    assert state.recent == []  # but nothing for calibration: no confidence was given


def test_f25_a_wrong_first_try_counts_as_wrong(world: World) -> None:
    platform(world, "wrong_first_try")
    world.rebuild()
    state = world.state()
    assert state is not None and state.p_mastery == pytest.approx(0.1721, abs=1e-4)  # as F8's one wrong answer


def test_f25_a_hint_retry_or_skip_counts_nothing(world: World) -> None:
    platform(world, "hint_retry_or_skip")
    world.rebuild()
    assert world.state() is None  # no evidence at all for this concept


def test_f25_platform_answers_join_our_own_in_time_order_but_never_calibration(world: World) -> None:
    world.answer(1, 0.9, DAY1)  # ours: wrong while Sure
    platform(world, "right_first_try", DAY1 + timedelta(hours=1))
    world.rebuild()
    state = world.state()
    assert state is not None
    assert state.recent == [{"confidence": 0.9, "correct": False}]  # only our own answer
    assert state.p_mastery == pytest.approx(_after_right(0.1721), abs=1e-4)  # wrong, then right


def test_f25_the_weight_setting_scales_a_platform_answer(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("vb.learning.brain.get_settings", lambda: Settings(course_quiz_weight=0.5))
    platform(world, "right_first_try")
    world.rebuild()
    state = world.state()
    assert state is not None and state.p_mastery == pytest.approx(0.2 + 0.5 * (0.5573 - 0.2), abs=1e-4)


def _after_right(p: float) -> float:
    from vb.learning.bkt import update

    return update(p, True)
