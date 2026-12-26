"""What the library hands out (F29)."""

import uuid
from typing import Literal

from pydantic import BaseModel

from vb.notes.schemas import Note


class LibraryConcept(BaseModel):
    id: uuid.UUID
    name: str
    summary: str
    mastery: float | None  # P(learned) from the Brain; None before any answer


class Passage(BaseModel):
    """Where a concept was first taught: the start of that segment's transcript."""

    lecture_id: uuid.UUID
    lecture_title: str
    at_s: float | None
    text: str


class LibrarySlide(BaseModel):
    id: uuid.UUID
    lecture_id: uuid.UUID
    at_s: float


class LibrarySection(BaseModel):
    """One exam domain (or one concept, without an outline). The page leads with "Test yourself" (research §12.4)."""

    key: str  # the domain's code, "outside", or the concept's id
    title: str
    weight: float | None  # the domain's share of the exam
    concepts: list[LibraryConcept]
    passages: list[Passage]
    slides: list[LibrarySlide]
    notes: list[Note]  # notes on the lectures that taught these concepts
    questions: int  # live questions to practise with


class Library(BaseModel):
    grouped_by: Literal["domain", "concept"]
    sections: list[LibrarySection]
    course_notes: list[Note]  # notes on the whole course


class SearchResult(BaseModel):
    kind: Literal["transcript", "note", "slide"]
    lecture_id: uuid.UUID | None
    lecture_title: str | None
    at_s: float | None
    text: str  # the matching line, note or slide text (trimmed)
