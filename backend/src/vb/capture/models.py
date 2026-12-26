"""Tables owned by the capture module (docs/design/database.md §3.6). Audio is never a table: it waits on disk only
until transcribed (F3)."""

import uuid
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity


class ScreenshotRecord(Entity):
    """One picture of the captured tab (F21). The image itself is in the ImageStore, under image_key."""

    __tablename__ = "screenshot"
    __table_args__ = (Index("ix_screenshot_lecture_id_at_s", "lecture_id", "at_s"),)

    lecture_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lecture.id"))
    at_s: Mapped[float] = mapped_column(Float)  # seconds from the start of the lecture's capture
    trigger: Mapped[str] = mapped_column(String(10))  # auto (the screen changed) | manual ("Add screenshot")
    content_type: Mapped[str] = mapped_column(String(50))  # image/png | image/jpeg | image/webp
    image_key: Mapped[str] = mapped_column(String(200))  # where the ImageStore keeps it
    # F25 (0033): what the screen reader saw: video | quiz | coding_exercise | other; null until it is read.
    kind: Mapped[str | None] = mapped_column(String(20))
    # F25 (0035): what the learner says it really is, to measure the screen reader against; null: not labelled.
    hand_kind: Mapped[str | None] = mapped_column(String(20))
    # F29 (0042): the text the screen reader copied from it, for search; null until read (or read by v1).
    text: Mapped[str | None] = mapped_column(Text)


class StudySessionRecord(Entity):
    """One sitting of study (F30): the lectures recorded in it, one per tab, point at it."""

    __tablename__ = "study_session"

    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))


class CourseQuizRecord(Entity):
    """A course's own quiz question, written out from a screenshot and checked against it (F25).

    Kept as course content even if its screenshot is deleted later (like a transcript outlives its audio), so the
    screenshot id has no foreign key.
    """

    __tablename__ = "course_quiz"

    screenshot_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    lecture_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lecture.id"))
    question: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON)  # only those the Reviewer found on the screenshot
    concept_ids: Mapped[list[Any]] = mapped_column(JSON)  # concepts it tests (as text); empty: content only
