"""What the quiz module hands out."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Item(BaseModel):
    """A stored question (F5) with the Reviewer's verdict (F6)."""

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    created_at: datetime
    concept_id: uuid.UUID
    segment_id: uuid.UUID
    question: str
    options: list[str]
    key_index: int
    cited_start_s: float | None
    cited_end_s: float | None
    cited_quote: str
    distractor_concepts: list[uuid.UUID | None]
    status: str  # pending | live | dropped | retired
    review_log: list[dict[str, Any]]
    prompt_version: str
    model: str
    screenshot_id: uuid.UUID | None = None  # set: image-based, resting on this screenshot (F21)
    note_id: uuid.UUID | None = None  # set: written from the learner's own note (F29)
    planted: dict[str, str] | None = None  # set: a "Spot the error" question (F19)


# D5: three confidence levels, chosen before the options are shown. 0.25 is chance with four options.
Confidence = Literal["guessing", "fairly_sure", "sure"]
CONFIDENCE_VALUE: dict[str, float] = {"guessing": 0.25, "fairly_sure": 0.6, "sure": 0.9}


class Attempt(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    learner_id: uuid.UUID
    item_id: uuid.UUID
    chosen_index: int
    correct: bool
    confidence: float
    seconds_taken: float
    answered_at: datetime


class QuizOption(BaseModel):
    index: int  # the option's own number, sent back when answering; says nothing about which one is right
    text: str


class QuizQuestion(BaseModel):
    """A question as the learner sees it before answering: no key, no quote (they would give the answer away)."""

    item_id: uuid.UUID
    question: str
    options: list[QuizOption]  # in a fresh random order each time
    spot_error: bool = False  # a "Spot the error" round's question (F19): one thing in its statement is wrong


class AnswerIn(BaseModel):
    confidence: Confidence
    chosen_index: int = Field(ge=0, le=3)
    seconds_taken: float = Field(ge=0)


class PlantedChange(BaseModel):
    """What a "Spot the error" statement said, and what the lecture said (F19)."""

    wrong: str
    right: str


class AnswerResult(BaseModel):
    """Feedback after answering (F7): right or wrong, the evidence, and where to rewatch it."""

    correct: bool
    confident_error: bool  # wrong while Sure: the most valuable moment to correct (hypercorrection, research §2)
    chosen_text: str
    key_index: int
    key_text: str
    cited_quote: str
    cited_start_s: float | None  # None for transcripts without timestamps
    cited_end_s: float | None
    screenshot_id: uuid.UUID | None  # an image-based question (F21): its screenshot is the evidence; show it
    note_id: uuid.UUID | None = None  # a question from the learner's own note (F29): the quote is from it
    planted: PlantedChange | None = None  # "Spot the error" (F19): what was changed, shown at the end


class Explanation(BaseModel):
    """Why a wrong answer is wrong (F31), as stored."""

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    item_id: uuid.UUID
    chosen_index: int
    status: str  # pending | ready | unavailable
    text: str | None
    prompt_version: str | None
    model: str | None


class ExplanationIn(BaseModel):
    chosen_index: int = Field(ge=0, le=3)


class ExplanationView(BaseModel):
    """What the quiz shows: being written, the explanation, or none (it failed a check: the quote is shown)."""

    status: Literal["preparing", "ready", "unavailable"]
    text: str | None


class SpotRound(BaseModel):
    """A "Spot the error" round (F19): its questions, and whether more are being prepared."""

    preparing: bool
    questions: list[QuizQuestion]


ReportOutcome = Literal["pending", "ai_wrong", "learner_wrong", "unclear"]


class ReportIn(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)  # optional, in the learner's words


class ItemReport(BaseModel):
    """A report and, once the Reviewer has checked it, its outcome (F20)."""

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    item_id: uuid.UUID
    learner_id: uuid.UUID
    reason: str | None
    outcome: ReportOutcome
    reviewer_note: str | None
    resolved_at: datetime | None


class DisputeRate(BaseModel):
    """How often one prompt version's questions are reported, and how reports ended (F20 quality tracking)."""

    prompt_version: str
    image_based: bool  # questions resting on a screenshot (F21), counted apart
    questions: int
    reports: int  # each one a human intervention: the learner had to step in
    ai_wrong: int
    learner_wrong: int
    unclear: int
    pending: int
    dispute_rate: float  # reports / questions


class ConceptAttempt(BaseModel):
    """An answer with the parts of its question the Brain needs (M4): the key and each option's concept."""

    model_config = ConfigDict(frozen=True)

    attempt: Attempt
    key_index: int
    distractor_concepts: list[uuid.UUID | None]


class CourseQuizAnswerIn(BaseModel):
    """How a course quiz went, in the learner's own words (F25)."""

    outcome: Literal["right_first_try", "wrong_first_try", "hint_retry_or_skip"]


class CourseQuizAnswerResult(BaseModel):
    counted: bool  # True: it changed the Brain
    concepts: int  # how many concepts it counted for
