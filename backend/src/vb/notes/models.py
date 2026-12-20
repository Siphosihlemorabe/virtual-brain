"""Tables owned by the notes module (docs/design/database.md §3.7)."""

import uuid
from datetime import datetime

from sqlalchemy import Float, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity, UTCDateTime


class NoteRecord(Entity):
    """A learner's own note (F29): on a course, or on one of its lectures (optionally at a moment). Kept until
    deleted."""

    __tablename__ = "note"
    __table_args__ = (Index("ix_note_course_id_created_at", "course_id", "created_at"),)

    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))
    course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course.id"))
    lecture_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lecture.id"))  # null: on the whole course
    at_s: Mapped[float | None] = mapped_column(Float)  # a moment in the lecture, seconds from its start
    text: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)
