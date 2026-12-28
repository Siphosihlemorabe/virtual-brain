"""What each agent prompt must return (structured output). The provider checks replies against these.

Deliberately loose: no length limits or ranges here. Code checks those afterwards (agents/checks.py) and says what
was wrong, so a bad answer becomes a logged flag the Tutor can fix, not a failed model call.

At the end: what the agents' API endpoints return.
"""

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Letter = Literal["A", "B", "C", "D"]


class ProposedConcept(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(description="Short name, as the lecture says it. Reuse a known concept's exact name if same.")
    summary: str = Field(description="One sentence: what the segment teaches about it.")
    lines: list[int] = Field(description="Numbers of the transcript lines that teach it.")
    task_statement: str | None = Field(description="Code of the one task statement it belongs to, e.g. 2.1, or null.")


class ProposedLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concept: str = Field(description="Concept name.")
    requires: str = Field(description="Name of the concept that must be understood first.")


class PlannerReply(BaseModel):
    """prompts/planner: the concepts a segment teaches, and prerequisite links between concepts."""

    model_config = ConfigDict(extra="forbid")

    concepts: list[ProposedConcept]
    prerequisites: list[ProposedLink]


class DraftQuestion(BaseModel):
    """A question as the Tutor writes it, before the Reviewer's checks."""

    model_config = ConfigDict(extra="forbid")

    concept: str = Field(description="The name of the one segment concept it tests.")
    question: str
    options: list[str] = Field(description="Exactly 4 options.")
    key_index: int = Field(description="Which option is correct, 0-3.")
    quote: str = Field(description="Words copied exactly from the transcript that show the correct answer.")
    option_concepts: list[str | None] = Field(
        description="One per option: the name of the course concept a wrong option describes, or null. Null for "
        "the correct option."
    )
    # F21 (tutor.v2): set when the answer is shown on a screenshot rather than said; the quote is then its visible
    # text. Defaults to None so replies written before screenshots (tutor.v1, recorded tests) still fit.
    screenshot: str | None = Field(
        default=None,
        description="The label of the screenshot that shows the correct answer (e.g. S2), if the answer is on a "
        "screenshot and not in the transcript; otherwise null.",
    )


class TutorReply(BaseModel):
    """prompts/tutor: 2-3 questions for a segment."""

    model_config = ConfigDict(extra="forbid")

    questions: list[DraftQuestion]


class TutorFixReply(BaseModel):
    """prompts/tutor_fix: a corrected question, after the Reviewer flagged it."""

    model_config = ConfigDict(extra="forbid")

    question: DraftQuestion
    what_changed: str = Field(description="One sentence: what was changed and why.")


class ExplainReply(BaseModel):
    """prompts/tutor_explain: why a wrong answer is wrong and the key right (F31)."""

    model_config = ConfigDict(extra="forbid")

    explanation: str = Field(description="2-4 short sentences, to the learner, from the quote only.")
    quoted: list[str] = Field(description="Every phrase the explanation copies from the quote, exactly.")


class ExplanationCheckReply(BaseModel):
    """prompts/reviewer_explain: is the explanation right and faithful to the quote (F31)?"""

    model_config = ConfigDict(extra="forbid")

    agrees_with_key: bool = Field(description="True if it says the key is right and the chosen option wrong.")
    faithful_to_quote: bool = Field(description="True if everything it claims is supported by the quote.")
    reason: str


class SpotDraft(BaseModel):
    """prompts/tutor_spot: which part of a checked quote to swap for a plausible mistake (F19)."""

    model_config = ConfigDict(extra="forbid")

    right_part: str = Field(description="A short part of the quote, copied exactly: the fact to change.")
    wrong_part: str = Field(description="What to put in its place: plausible, but the quote shows it is wrong.")
    other_fixes: list[str] = Field(description="Exactly 3 other replacements for the mistake, all wrong too.")


class ContradictionReply(BaseModel):
    """prompts/reviewer_contradiction: does the quote show the planted statement is wrong (F19)?"""

    model_config = ConfigDict(extra="forbid")

    contradicts: bool = Field(description="True only if the quote shows the statement is wrong.")
    reason: str = Field(description="One sentence, from the quote only.")


class BlindSolveReply(BaseModel):
    """prompts/reviewer_blind: an answer from the quote alone, without the key."""

    model_config = ConfigDict(extra="forbid")

    answer: Letter = Field(description="The option the quote shows is correct.")
    supported: list[Letter] = Field(description="Every option the quote shows to be correct.")
    reason: str = Field(description="One sentence, from the quote only.")


class DisputeReply(BaseModel):
    """prompts/reviewer_dispute: the Reviewer's verdict on a learner's report that a question is wrong (F20)."""

    model_config = ConfigDict(extra="forbid")

    verdict: Literal["ai_wrong", "learner_wrong", "unclear"] = Field(
        description="ai_wrong: the question or its marked answer is wrong or not supported by the quote. "
        "learner_wrong: the quote clearly supports the marked answer. unclear: it can't be settled from the quote."
    )
    explanation: str = Field(description="One or two sentences for the learner, based on the quote.")


# ---------------------------------------------------------------- what the API returns (never questions or keys)


class LogLine(BaseModel):
    agent: str  # Planner, Tutor, Reviewer, Orchestrator
    kind: str  # info | flag | fix | recheck | error
    message: str


class SegmentProgress(BaseModel):
    """How far the agents are with one segment. Counts only: the questions stay hidden until the quiz (M3)."""

    segment_id: uuid.UUID
    position: int
    status: Literal["not queued", "queued", "running", "done", "failed"]  # "not queued": imported before M2c-2
    attempts: int
    error: str | None  # the last error, shown when it failed
    live: int  # questions ready for the quiz
    dropped: int  # questions the Reviewer rejected after one fix
    log: list[LogLine]


class LectureConcept(BaseModel):
    """A concept first taught in this lecture (F4), with its exam task (F18)."""

    id: uuid.UUID
    name: str
    summary: str
    task_statement: str | None  # e.g. "2.1"; None = outside the exam outline, or a course in dynamic mode
    live_questions: int
    requires: list[str]  # names of the concepts it needs first (proposed or verified links)


# ---------------------------------------------------------------- F25: reading a screenshot


class ScreenReading(BaseModel):
    """prompts/screen_reader: what a screenshot shows, and a quiz's question and options if it is one."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["video", "quiz", "coding_exercise", "other"] = Field(
        description="video: a lecture slide, diagram or speaker. quiz: a multiple-choice or short question for the "
        "learner to answer. coding_exercise: a code editor task. other: anything else."
    )
    question: str | None = Field(description="Only for a quiz: its question, copied exactly. Otherwise null.")
    options: list[str] = Field(description="Only for a quiz: each answer option, copied exactly. Otherwise empty.")
    # F29 (screen_reader.v2): the visible text, for search. Defaults to empty so v1 replies still fit.
    text: str = Field(
        default="", description="The main text visible on the screen, copied exactly (at most about 80 words)."
    )


class QuizCheckReply(BaseModel):
    """prompts/reviewer_quiz_check: is each written-out part really on the screenshot?"""

    model_config = ConfigDict(extra="forbid")

    question_visible: bool = Field(description="True only if this exact question is shown on the screenshot.")
    options_visible: list[bool] = Field(description="One per option, in order: True only if it is shown.")


class QuizConceptsReply(BaseModel):
    """prompts/quiz_concepts: which of the course's concepts a course quiz question tests."""

    model_config = ConfigDict(extra="forbid")

    concepts: list[str] = Field(description="Exact names from the list of course concepts; empty if none fit.")


class CourseFitReply(BaseModel):
    """prompts/course_fit: how well a new lecture's first segment fits what the course has taught (F28)."""

    model_config = ConfigDict(extra="forbid")

    fit: float = Field(description="0 to 1: 1 = clearly the same subject as the course, 0 = clearly a different one.")
    reason: str = Field(description="One sentence for the learner, naming both subjects if they differ.")
