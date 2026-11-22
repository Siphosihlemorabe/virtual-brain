"""Tables owned by the learning module (docs/design/database.md §3.4): the Brain.

Derived tables: rebuilt from the attempts log (minus excluded answers) whenever needed. They exist so reading the
Brain is fast; the attempts log stays the source of truth.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity, UTCDateTime


class ConceptStateRecord(Entity):
    """What the Brain believes about one learner and one concept (F8-F10)."""

    __tablename__ = "concept_state"
    __table_args__ = (UniqueConstraint("learner_id", "concept_id", name="uq_concept_state_learner_id_concept_id"),)

    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))
    concept_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("concept.id"))
    p_mastery: Mapped[float] = mapped_column(Float)  # BKT P(L) (F8)
    fsrs_card: Mapped[dict[str, Any]] = mapped_column(JSON)  # the FSRS memory card (F9)
    first_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_correct_on_later_day_at: Mapped[datetime | None] = mapped_column(UTCDateTime)  # for "mastered" (D4)
    recent: Mapped[list[Any]] = mapped_column(JSON)  # last 10 {confidence, correct} (F10)
    overconfident_seen: Mapped[int] = mapped_column(Integer)  # checks in a row that found it overconfident
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)


class ConfusionRecord(Entity):
    """One learner mixing up two concepts (F11): answering about concept_id, they chose confused_with_id."""

    __tablename__ = "confusion"
    __table_args__ = (
        UniqueConstraint(
            "learner_id", "concept_id", "confused_with_id", name="uq_confusion_learner_id_concept_id_confused_with_id"
        ),
    )

    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))
    concept_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("concept.id"))
    confused_with_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("concept.id"))
    count: Mapped[int] = mapped_column(Integer)  # acts from 2
    evidence: Mapped[list[Any]] = mapped_column(JSON)  # the attempt ids
