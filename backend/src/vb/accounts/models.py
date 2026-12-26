"""Tables owned by the accounts module (docs/design/database.md §3.1)."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity, UTCDateTime


class LearnerRecord(Entity):
    __tablename__ = "learner"

    email: Mapped[str | None] = mapped_column(String(320), unique=True)  # null until login exists (stage 3)
    display_name: Mapped[str | None] = mapped_column(String(200))


class ConsentRecord(Entity):
    """What the learner agreed to, and when (F1). One row per acceptance; the latest one counts."""

    __tablename__ = "consent"

    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))
    notice_version: Mapped[str] = mapped_column(String(50))  # e.g. "capture-2026-11"
    accepted_at: Mapped[datetime] = mapped_column(UTCDateTime)
