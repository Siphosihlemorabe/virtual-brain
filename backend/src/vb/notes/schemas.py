"""What the notes module hands out, and what its endpoints accept."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]


class Note(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    course_id: uuid.UUID
    lecture_id: uuid.UUID | None  # None: a note on the whole course
    at_s: float | None  # a moment in the lecture
    text: str


class NoteIn(BaseModel):
    text: NoteText
    lecture_id: uuid.UUID | None = None
    at_s: float | None = Field(default=None, ge=0)


class NoteEdit(BaseModel):
    text: NoteText


class NoteQuestions(BaseModel):
    """How the questions from a note are coming along (F29)."""

    status: Literal["none", "queued", "running", "done", "failed"]
    live: int  # questions ready for the note's quiz
    error: str | None
