"""The review queue (F12, slice-1-design §9, research §2): what to review now, and in what order. Pure functions.

Spaced retrieval of what is due, most urgent first; interleaved so the same idea doesn't come twice in a row; and
confused pairs mixed together so the learner practises telling them apart.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypeVar


@dataclass(frozen=True)
class DueConcept:
    concept_id: uuid.UUID
    retrievability: float  # the chance of recalling it now (FSRS)
    confident_error: bool  # the last answer was wrong while Sure
    overconfident: bool  # confirmed (F10)
    exam_weight: float = 0.0  # the concept's exam domain's share of the exam (F18); 0 outside the outline


def order(due: Sequence[DueConcept], by_exam_weight: bool = False) -> list[uuid.UUID]:
    """Confident errors first, then confirmed overconfident, then the lowest chance of recall.

    With an exam date ahead (F27), heavier exam domains come before lower recall: they count for more on the day.
    Confident errors still come first (research §2: they are the most worth correcting).
    """
    weight = (lambda d: -d.exam_weight) if by_exam_weight else (lambda d: 0.0)
    ranked = sorted(due, key=lambda d: (not d.confident_error, not d.overconfident, weight(d), d.retrievability))
    return [d.concept_id for d in ranked]


def with_confused_partners(ordered: Sequence[uuid.UUID], partners: dict[uuid.UUID, list[uuid.UUID]]) -> list[uuid.UUID]:
    """Put each concept's confirmed confused partners right after it, once each (whether due or not)."""
    out: list[uuid.UUID] = []
    for concept in ordered:
        for c in [concept, *partners.get(concept, [])]:
            if c not in out:
                out.append(c)
    return out


Item = TypeVar("Item")


def interleave(sequence: Sequence[tuple[uuid.UUID, Item]]) -> list[tuple[uuid.UUID, Item]]:
    """Reorder as little as possible so no two neighbours share a concept, when another concept is left."""
    remaining = list(sequence)
    out: list[tuple[uuid.UUID, Item]] = []
    while remaining:
        previous = out[-1][0] if out else None
        index = next((i for i, (concept, _) in enumerate(remaining) if concept != previous), 0)
        out.append(remaining.pop(index))
    return out


def pick_item(live_items: Sequence[Item], last: Item | None) -> Item | None:
    """A different question from last time when there is one, so the learner recalls the idea, not one question."""
    if not live_items:
        return None
    return next((item for item in live_items if item != last), live_items[0])
