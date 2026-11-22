"""F8: mastery by knowledge tracing, with the spec's hand-checked values (P(L0)=0.2, T=0.15, G=0.25, S=0.08)."""

from datetime import UTC, datetime, timedelta

import pytest

from vb.learning.bkt import P_L0, is_mastered, update

DAY1 = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def test_f8_a_correct_answer_from_the_start_gives_0_5573() -> None:
    assert update(P_L0, correct=True) == pytest.approx(0.5573, abs=1e-4)


def test_f8_a_wrong_answer_from_the_start_gives_0_1721() -> None:
    assert update(P_L0, correct=False) == pytest.approx(0.1721, abs=1e-4)


def test_f8_three_correct_answers_climb_to_0_9608() -> None:
    p = P_L0
    steps = []
    for _ in range(3):
        p = update(p, correct=True)
        steps.append(round(p, 4))
    assert steps == [0.5573, 0.8491, 0.9608]


def test_f8_three_correct_in_one_sitting_are_not_mastered_yet() -> None:
    same_day = [DAY1, DAY1 + timedelta(minutes=2), DAY1 + timedelta(minutes=4)]
    assert not is_mastered(0.9608, first_attempt_at=DAY1, correct_at=same_day)


def test_f8_a_correct_answer_on_a_later_day_makes_it_mastered() -> None:
    assert is_mastered(0.9608, first_attempt_at=DAY1, correct_at=[DAY1, DAY1 + timedelta(days=1)])


def test_f8_a_later_day_alone_is_not_enough_below_0_95() -> None:
    assert not is_mastered(0.94, first_attempt_at=DAY1, correct_at=[DAY1 + timedelta(days=3)])


def test_f8_nothing_answered_is_not_mastered() -> None:
    assert not is_mastered(P_L0, first_attempt_at=None, correct_at=[])
