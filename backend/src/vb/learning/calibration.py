"""Calibration (F10, slice-1-design §8.4, research §3.2): does how sure you feel match how often you're right?

Fluent lectures raise confidence without raising learning (research §1), so the gap between the two is worth
showing. Pure functions over the last answers of one concept.
"""

from collections.abc import Sequence
from dataclasses import dataclass

WINDOW = 10  # the last 10 answers per concept
OVERCONFIDENT_GAP = 0.2
MIN_ANSWERS = 4
CONFIRMED_AT = 2  # the hackathon rule kept: a pattern acts only after it is seen twice


@dataclass(frozen=True)
class Answer:
    confidence: float  # 0.25, 0.6 or 0.9
    correct: bool


def gap(answers: Sequence[Answer]) -> float:
    """Mean confidence − accuracy over the last 10 answers. Positive: more sure than right."""
    recent = list(answers)[-WINDOW:]
    if not recent:
        return 0.0
    confidence = sum(a.confidence for a in recent) / len(recent)
    accuracy = sum(a.correct for a in recent) / len(recent)
    return confidence - accuracy


def is_overconfident(answers: Sequence[Answer]) -> bool:
    """A gap of at least 0.2, over at least 4 answers (fewer can't tell luck from a pattern)."""
    return len(list(answers)[-WINDOW:]) >= MIN_ANSWERS and gap(answers) >= OVERCONFIDENT_GAP


def next_seen(seen: int, flagged: bool) -> int:
    """How many checks in a row have found it overconfident. It acts from 2; a check that doesn't resets it."""
    return seen + 1 if flagged else 0


def is_confirmed(seen: int) -> bool:
    return seen >= CONFIRMED_AT
