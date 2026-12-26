"""Tables owned by the courses module (docs/design/database.md §3.2)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity, UTCDateTime


class ExamSkeletonRecord(Entity):
    """An official exam outline (F18), shared by every learner. Loaded from courses/skeletons/*.json."""

    __tablename__ = "exam_skeleton"

    code: Mapped[str] = mapped_column(String(20), unique=True)  # e.g. "CLF-C02"
    name: Mapped[str] = mapped_column(String(200))
    guide_version: Mapped[str] = mapped_column(String(200))


class ExamDomainRecord(Entity):
    __tablename__ = "exam_domain"

    skeleton_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exam_skeleton.id"))
    code: Mapped[str] = mapped_column(String(10))  # e.g. "2"
    name: Mapped[str] = mapped_column(String(200))
    weight: Mapped[float] = mapped_column(Float)  # share of the exam, e.g. 0.30


class TaskStatementRecord(Entity):
    __tablename__ = "task_statement"

    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exam_domain.id"))
    code: Mapped[str] = mapped_column(String(10))  # e.g. "2.3"
    text: Mapped[str] = mapped_column(Text)


class CourseRecord(Entity):
    __tablename__ = "course"

    learner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("learner.id"))
    name: Mapped[str] = mapped_column(String(200))
    platform: Mapped[str | None] = mapped_column(String(100))  # free text: "DataCamp", "YouTube"
    skeleton_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("exam_skeleton.id"))  # null = dynamic mode
    # F27 (0037): what the learner is studying and why: {topic, reason, target_date, level}; null = not given.
    goal: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class LectureRecord(Entity):
    __tablename__ = "lecture"

    course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course.id"))
    title: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(20))  # how it arrived: text | vtt | srt | docx (later: capture)
    permission_confirmed_at: Mapped[datetime] = mapped_column(UTCDateTime)  # F24: the learner confirmed permission
    # F28 (0038): does it fit its course? {score, reason, status, really}; null = not judged and not labelled.
    fit: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    # F30 (0044): the study session it was recorded in (one lecture per tab); null: on its own. No foreign key, as
    # for other columns added to an existing table.
    study_session_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class SegmentRecord(Entity):
    __tablename__ = "segment"
    __table_args__ = (Index("ix_segment_lecture_id_position", "lecture_id", "position"),)

    lecture_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lecture.id"))
    position: Mapped[int] = mapped_column(Integer)  # 0, 1, 2… in lecture order
    start_s: Mapped[float | None] = mapped_column(Float)  # seconds from the lecture start; null for untimed text
    end_s: Mapped[float | None] = mapped_column(Float)
    transcript: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # [{start, end, text}, ...]; never the audio
    transcriber: Mapped[str] = mapped_column(String(50))  # e.g. "import:vtt", later "faster-whisper/small"


class ConceptRecord(Entity):
    """An idea a lecture teaches (F4). One per course per normalised name, so concepts are reused, not duplicated."""

    __tablename__ = "concept"
    __table_args__ = (UniqueConstraint("course_id", "normalized_name", name="uq_concept_course_id_normalized_name"),)

    course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course.id"))
    name: Mapped[str] = mapped_column(String(200))  # as the lecture says it
    normalized_name: Mapped[str] = mapped_column(String(200))  # agents.checks.normalize_name: "s3 bucket"
    summary: Mapped[str] = mapped_column(Text)
    first_segment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("segment.id"))  # where it was first taught
    task_statement_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("task_statement.id"))  # null = outside


class PrerequisiteRecord(Entity):
    """A link: "concept requires `requires`" (F4). Never forms a cycle: checked in code before it is added."""

    __tablename__ = "prerequisite"
    __table_args__ = (UniqueConstraint("concept_id", "requires_id", name="uq_prerequisite_concept_id_requires_id"),)

    concept_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("concept.id"))
    requires_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("concept.id"))
    status: Mapped[str] = mapped_column(String(20))  # proposed (by the model) | verified (by learner evidence)
