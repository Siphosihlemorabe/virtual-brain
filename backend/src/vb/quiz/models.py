"""Tables owned by the quiz module (docs/design/database.md §3.3)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity, UTCDateTime


class ItemRecord(Entity):
    """A question (F5), checked by the Reviewer before anyone sees it (F6). Never deleted: retired ones keep history."""

    __tablename__ = "item"
    __table_args__ = (Index("ix_item_concept_id_status", "concept_id", "status"),)

    concept_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("concept.id"))
    segment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("segment.id"))
    question: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON)  # exactly 4
    key_index: Mapped[int] = mapped_column(Integer)  # 0-3
    # The evidence for the answer. The times come from finding the quote in the transcript (agents.checks.find_quote),
    # not from the model; they are null for transcripts without timestamps.
    cited_start_s: Mapped[float | None] = mapped_column(Float)
    cited_end_s: Mapped[float | None] = mapped_column(Float)
    cited_quote: Mapped[str] = mapped_column(Text)
    # Per option: the concept a wrong option belongs to, or null (always null for the key). For confusions (F11).
    distractor_concepts: Mapped[list[Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20))  # pending | live | dropped (failed review) | retired (F20)
    review_log: Mapped[list[Any]] = mapped_column(JSON)  # the Reviewer's flags, fixes and re-checks
    prompt_version: Mapped[str] = mapped_column(String(100))  # e.g. "tutor.v1"
    model: Mapped[str] = mapped_column(String(100))
    # F21: the screenshot an image-based question rests on (null: it rests on the transcript). No foreign key: added
    # to an existing table (0032), and a deleted screenshot only loses its picture, never the question's history.
    screenshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # F29 (0041): the learner's note a question was written from (null: from the lecture). No foreign key, for the
    # same reason: deleting the note keeps the question's history.
    note_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # F19 (0045): a "Spot the error" question: {"wrong", "right", "statement"}. Null for every other question,
    # and those are the only ones the quiz, reviews and practice ever show.
    planted: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))  # None → SQL NULL, not JSON null


class AttemptRecord(Entity):
    """Every answer (F7). Append-only: rows are never changed or deleted (except by delete-my-data, F16).

    The Brain (M4) is rebuilt from these rows, so they are the evidence; a wrong question is handled by excluding an
    attempt (F20), never by editing it.
    """

    __tablename__ = "attempt"
    __table_args__ = (
        Index("ix_attempt_learner_id_answered_at", "learner_id", "answered_at"),
        Index("ix_attempt_item_id", "item_id"),
    )

    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("item.id"))
    chosen_index: Mapped[int] = mapped_column(Integer)  # the option's own number (0-3), whatever order it was shown in
    correct: Mapped[bool] = mapped_column(Boolean)  # computed in code from the item's key_index
    confidence: Mapped[float] = mapped_column(Float)  # 0.25, 0.6 or 0.9, chosen before the options were shown (D5)
    seconds_taken: Mapped[float] = mapped_column(Float)  # from the options appearing to the answer
    answered_at: Mapped[datetime] = mapped_column(UTCDateTime)


class ItemReportRecord(Entity):
    """A learner's "This question is wrong" (F20), and the Reviewer's verdict on it."""

    __tablename__ = "item_report"

    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("item.id"))
    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))
    reason: Mapped[str | None] = mapped_column(Text)  # the learner's words, optional
    outcome: Mapped[str] = mapped_column(String(20))  # pending | ai_wrong | learner_wrong | unclear
    reviewer_note: Mapped[str | None] = mapped_column(Text)  # why, in one sentence, shown to the learner
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class AttemptExclusionRecord(Entity):
    """How F20 takes an answer out of the Brain without editing the attempts log: a separate row says "skip it"."""

    __tablename__ = "attempt_exclusion"

    attempt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("attempt.id"), unique=True)
    reason: Mapped[str] = mapped_column(String(20))  # ai_wrong | disputed_unclear
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("item_report.id"))


class CourseQuizAnswerRecord(Entity):
    """How the learner did on one of the course's own quizzes, in their own words (F25). Append-only, one per quiz.

    Only "right_first_try" and "wrong_first_try" count in the Brain (research §11.2: answers after a hint or a retry
    are weak evidence); "hint_retry_or_skip" is kept so the learner isn't asked again. The quiz's concepts are copied
    here so the Brain never has to read the capture module's tables (rule P2).
    """

    __tablename__ = "course_quiz_answer"
    __table_args__ = (
        UniqueConstraint("learner_id", "course_quiz_id", name="uq_course_quiz_answer_learner_id_course_quiz_id"),
    )

    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))
    course_quiz_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course_quiz.id"))
    outcome: Mapped[str] = mapped_column(String(30))  # right_first_try | wrong_first_try | hint_retry_or_skip
    concept_ids: Mapped[list[Any]] = mapped_column(JSON)  # the quiz's concepts when answered (as text)
    answered_at: Mapped[datetime] = mapped_column(UTCDateTime)


class ExplanationRecord(Entity):
    """Why a wrong answer is wrong (F31): one per question and wrong option, written once and reused."""

    __tablename__ = "explanation"
    __table_args__ = (UniqueConstraint("item_id", "chosen_index"),)

    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("item.id"))
    chosen_index: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20))  # pending | ready | unavailable (failed a check)
    text: Mapped[str | None] = mapped_column(Text)  # only when ready
    prompt_version: Mapped[str | None] = mapped_column(String(100))
    model: Mapped[str | None] = mapped_column(String(100))
