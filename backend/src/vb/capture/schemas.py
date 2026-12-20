"""What the capture module hands out."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from vb.core.jobs.schemas import JobStatus


class Screenshot(BaseModel):
    """One picture of the captured tab (F21), kept until the learner deletes it.

    The image itself is at /v1/screenshots/{id}/image.
    """

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    created_at: datetime
    lecture_id: uuid.UUID
    at_s: float  # seconds from the start of the lecture's capture
    trigger: Literal["auto", "manual"]  # the screen changed, or the learner pressed "Add screenshot"
    content_type: str
    kind: str | None = None  # what the screen reader saw (F25); None until read
    hand_kind: str | None = None  # what the learner says it really is (F25); None until labelled
    text: str | None = None  # its visible text, for search (F29); None until read


ScreenKind = Literal["video", "quiz", "coding_exercise", "other"]


class HandLabelIn(BaseModel):
    kind: ScreenKind


class ScreenLabelQuality(BaseModel):
    """How often the screen reader agrees with the learner's own labels (F25). Course-quiz answers stay off until
    this is measured on enough screenshots (spec F25: at least 50)."""

    hand_labelled: int
    compared: int  # labelled by hand AND read by the screen reader
    agreed: int
    accuracy: float | None  # agreed / compared; None with nothing to compare
    quizzes_found: int  # really a quiz, and seen as one
    quizzes_missed: int  # really a quiz, seen as something else
    false_quizzes: int  # seen as a quiz, but isn't one
    measured: bool  # compared >= MIN_HAND_LABELS


class StudySession(BaseModel):
    """One sitting of study (F30)."""

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    created_at: datetime


class SessionLecture(BaseModel):
    id: uuid.UUID
    title: str
    course_id: uuid.UUID
    course_name: str


class StudySessionView(BaseModel):
    """A study session and the lectures recorded in it, one per tab (F30)."""

    id: uuid.UUID
    created_at: datetime
    lectures: list[SessionLecture]


class CourseQuiz(BaseModel):
    """A course's own quiz question, from a screenshot (F25)."""

    id: uuid.UUID
    screenshot_id: uuid.UUID
    lecture_id: uuid.UUID
    question: str
    options: list[str]
    concept_ids: list[uuid.UUID]  # empty: course content only, it tests no concept the course has


class CourseQuizOut(BaseModel):
    id: uuid.UUID
    question: str
    options: list[str]


class ScreenshotReading(BaseModel):
    """What a screenshot showed (F25), and whether the learner should be asked how they did on its quiz."""

    kind: Literal["video", "quiz", "coding_exercise", "other"] | None  # None until it has been read
    course_quiz: CourseQuizOut | None
    ask_learner: bool  # off until quiz detection is measured (setting VB_COURSE_QUIZ_ATTEMPTS)


class Capture(BaseModel):
    """One uploaded stretch of tab audio and its transcription (F3). Its id is the transcription job's id."""

    id: uuid.UUID
    lecture_id: uuid.UUID
    start_s: float  # where it starts in the lecture
    status: JobStatus  # queued | running | done | failed
    error: str | None  # why it failed, after the last try (the audio is then deleted: capture that part again)
    speech_found: bool | None  # once transcribed: False means silence (was the video playing?), so no questions
    segment_id: uuid.UUID | None = None  # the segment it became, once transcribed with speech (F26)
