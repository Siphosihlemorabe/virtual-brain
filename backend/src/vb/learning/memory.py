"""Memory by FSRS (F9, slice-1-design §8.3, research §3.1): one card per concept, which decays day by day.

A thin wrapper over the `fsrs` package (6.x), so the rest of the app never imports it directly. Fuzzing (small
random changes to intervals) is off: the Brain is rebuilt from the attempts log and must come out the same.
"""

from datetime import datetime
from typing import Any

from fsrs import Card, Rating, Scheduler

__all__ = [
    "Card",
    "Rating",
    "card_from_dict",
    "card_from_json",
    "card_to_dict",
    "card_to_json",
    "new_card",
    "rating_for",
    "retrievability",
    "review",
]

_SCHEDULER = Scheduler(enable_fuzzing=False)
_CARD_ID = 1  # FSRS makes an id from the clock; a fixed one keeps rebuilt cards identical


def rating_for(correct: bool, confidence: float) -> Rating:
    """Wrong → Again; right while Guessing → Hard; Fairly sure → Good; Sure → Easy (a design choice, §8.3)."""
    if not correct:
        return Rating.Again
    if confidence <= 0.25:
        return Rating.Hard
    if confidence <= 0.6:
        return Rating.Good
    return Rating.Easy


def new_card(at: datetime) -> Card:
    return Card(card_id=_CARD_ID, due=at)


def review(card: Card, rating: Rating, at: datetime) -> Card:
    updated, _ = _SCHEDULER.review_card(card, rating, review_datetime=at)
    return updated


def retrievability(card: Card, at: datetime) -> float:
    """The chance the learner would recall it at this moment (1.0 right after a review, falling every day)."""
    return float(_SCHEDULER.get_card_retrievability(card, current_datetime=at))


def card_to_json(card: Card) -> str:
    return str(card.to_json())


def card_from_json(text: str) -> Card:
    return Card.from_json(text)


def card_to_dict(card: Card) -> dict[str, Any]:
    """For storing in a JSON column (concept_state.fsrs_card)."""
    return dict(card.to_dict())


def card_from_dict(data: dict[str, Any]) -> Card:
    return Card.from_dict(data)  # type: ignore[arg-type]
