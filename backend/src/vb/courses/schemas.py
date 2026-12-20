"""What the courses module hands out, and what its endpoints accept."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TaskStatement(BaseModel):
    code: str
    text: str


class ExamDomain(BaseModel):
    code: str
    name: str
    weight: float
    task_statements: list[TaskStatement]


class ExamSkeleton(BaseModel):
    code: str
    name: str
    guide_version: str
    domains: list[ExamDomain]


class Goal(BaseModel):
    """What the learner is studying and why (F27). Shapes questions and review order; never marking or the Brain."""

    topic: str = Field(min_length=1, max_length=200)  # "AWS Cloud Practitioner", "Python for data analysis"
    reason: Literal["skill", "certificate"]
    target_date: date | None = None  # the exam, or the learner's own deadline
    level: Literal["new", "some", "experienced"]  # where they start


class Course(BaseModel):
    id: uuid.UUID
    created_at: datetime
    name: str
    platform: str | None
    exam_code: str | None  # None means dynamic mode, shown as "less certain" (F18)
    goal: Goal | None = None  # F27
    days_left: int | None = None  # until the goal's target date, counted on the server's (UTC) date


class CourseIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    platform: str | None = Field(default=None, max_length=100)
    exam_code: str | None = None
    goal: Goal | None = None  # F27


class Lecture(BaseModel):
    id: uuid.UUID
    created_at: datetime
    course_id: uuid.UUID
    title: str
    source: str
    segment_count: int


class PastedLectureIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1)
    permission_confirmed: bool


class TranscriptLine(BaseModel):
    model_config = ConfigDict(frozen=True)

    start: float | None
    end: float | None
    text: str


class Segment(BaseModel):
    id: uuid.UUID
    lecture_id: uuid.UUID
    position: int
    start_s: float | None
    end_s: float | None
    lines: list[TranscriptLine]


class Concept(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    name: str
    normalized_name: str
    summary: str
    first_segment_id: uuid.UUID
    task_statement_id: uuid.UUID | None  # None = outside the exam, or a course in dynamic mode (F18)


class Prerequisite(BaseModel):
    concept_id: uuid.UUID
    requires_id: uuid.UUID  # "concept_id requires requires_id"
    status: str  # proposed | verified


class CourseTaskStatement(BaseModel):
    """A task statement of the course's exam outline, with its ID, for mapping concepts to it (F18)."""

    id: uuid.UUID
    code: str  # e.g. "2.1"
    text: str


class CaptureLectureIn(BaseModel):
    """A lecture to capture into (F3): it starts empty, and each captured stretch becomes a segment."""

    title: str = Field(min_length=1, max_length=300)
