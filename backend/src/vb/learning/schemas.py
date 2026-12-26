"""What the learning module hands out: the Brain's state, as plain values."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from vb.learning.bkt import is_mastered
from vb.learning.calibration import Answer, gap, is_confirmed
from vb.learning.memory import Card, card_from_dict  # only memory.py imports fsrs itself


class ConceptState(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True)

    learner_id: uuid.UUID
    concept_id: uuid.UUID
    p_mastery: float
    fsrs_card: dict[str, Any]
    first_attempt_at: datetime | None
    last_correct_on_later_day_at: datetime | None
    recent: list[dict[str, Any]]  # [{"confidence": 0.9, "correct": false}, ...], oldest first
    overconfident_seen: int
    updated_at: datetime

    @property
    def card(self) -> Card:
        return card_from_dict(self.fsrs_card)

    @property
    def mastered(self) -> bool:
        """D4: P(L) ≥ 0.95 and a right answer on a later day than the first attempt."""
        later = [self.last_correct_on_later_day_at] if self.last_correct_on_later_day_at else []
        return is_mastered(self.p_mastery, self.first_attempt_at, later)

    @property
    def calibration_gap(self) -> float:
        return gap([Answer(r["confidence"], r["correct"]) for r in self.recent])

    @property
    def overconfident(self) -> bool:
        """Confirmed: flagged on two checks in a row (F10)."""
        return is_confirmed(self.overconfident_seen)


class Confusion(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True)

    learner_id: uuid.UUID
    concept_id: uuid.UUID
    confused_with_id: uuid.UUID
    count: int
    evidence: list[uuid.UUID]

    @property
    def confirmed(self) -> bool:
        """It acts (interleaved practice) only after it has been seen twice (F11)."""
        return is_confirmed(self.count)


# ---------------------------------------------------------------- the Brain page (F13, F14)


class ConceptRef(BaseModel):
    id: uuid.UUID
    name: str


class ConfusedPair(BaseModel):
    concept: str
    confused_with: str
    count: int


class BrainNode(BaseModel):
    """One concept, with every number the 3D view encodes (F14). None where the Brain has no evidence yet."""

    id: uuid.UUID
    name: str
    met: bool  # answered at least once (with answers that still count)
    p_mastery: float | None  # colour
    retrievability: float | None  # glow
    due: bool  # pulse
    overconfident: bool  # amber ring
    mastered: bool


class PrerequisiteLink(BaseModel):
    concept_id: uuid.UUID
    requires_id: uuid.UUID


class ConfusionLink(BaseModel):
    concept_id: uuid.UUID
    confused_with_id: uuid.UUID
    count: int


class BrainSummary(BaseModel):
    """The plain list (F13) and the data for the 3D view (F14), for one course."""

    course: str
    current_lecture: str | None
    learned: float | None  # mean P(L) over concepts met; None before any answer
    recall_today: float | None  # mean retrievability now, over concepts met
    due_now: list[ConceptRef]
    overconfident: list[ConceptRef]
    often_confused: list[ConfusedPair]  # confirmed only (seen twice)
    ready_next: list[ConceptRef]  # not mastered yet, every prerequisite mastered: the outer fringe (KST)
    concepts: list[BrainNode]
    prerequisites: list[PrerequisiteLink]
    confusions: list[ConfusionLink]  # confirmed only
