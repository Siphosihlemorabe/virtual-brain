"""F9: memory with FSRS. Each answer becomes a rating; retrievability falls as days pass; the card survives JSON."""

from datetime import UTC, datetime, timedelta

import pytest

from vb.learning.memory import card_from_json, card_to_json, new_card, rating_for, retrievability, review

T0 = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("correct", "confidence", "rating"),
    [
        (False, 0.9, "Again"),  # wrong, whatever the confidence
        (False, 0.25, "Again"),
        (True, 0.25, "Hard"),  # right, but guessing
        (True, 0.6, "Good"),  # right, fairly sure
        (True, 0.9, "Easy"),  # right, sure
    ],
)
def test_f9_each_answer_maps_to_an_fsrs_rating(correct: bool, confidence: float, rating: str) -> None:
    assert rating_for(correct, confidence).name == rating


def test_f9_retrievability_falls_as_days_pass_without_review() -> None:
    card = review(new_card(T0), rating_for(True, 0.6), T0)
    values = [retrievability(card, T0 + timedelta(days=d)) for d in (0, 1, 3, 7)]
    assert values[0] == pytest.approx(1.0)
    assert values == sorted(values, reverse=True) and values[-1] < values[1] < 1.0


def test_f9_an_easy_answer_is_remembered_longer_than_a_hard_one() -> None:
    easy = review(new_card(T0), rating_for(True, 0.9), T0)
    hard = review(new_card(T0), rating_for(True, 0.25), T0)
    week = T0 + timedelta(days=7)
    assert retrievability(easy, week) > retrievability(hard, week)


def test_f9_the_same_answers_give_the_same_card_every_time() -> None:
    # No random "fuzz" in the intervals: the Brain is rebuilt from the attempts and must come out the same.
    once = card_to_json(review(new_card(T0), rating_for(True, 0.6), T0))
    again = card_to_json(review(new_card(T0), rating_for(True, 0.6), T0))
    assert once == again


def test_f9_the_card_round_trips_through_json_unchanged() -> None:
    card = review(review(new_card(T0), rating_for(True, 0.6), T0), rating_for(False, 0.9), T0 + timedelta(days=2))
    text = card_to_json(card)
    assert card_to_json(card_from_json(text)) == text
    assert retrievability(card_from_json(text), T0 + timedelta(days=5)) == retrievability(card, T0 + timedelta(days=5))
