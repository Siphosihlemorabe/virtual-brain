"""HTTP routes for the learner's own notes (F29)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.core.db import SessionDep
from vb.courses import repository as courses
from vb.notes import repository
from vb.notes.schemas import Note, NoteEdit, NoteIn

router = APIRouter(tags=["notes"])

LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.post("/courses/{course_id}/notes", status_code=status.HTTP_201_CREATED)
def write_note(course_id: uuid.UUID, body: NoteIn, session: SessionDep, learner: LearnerDep) -> Note:
    """A note on the course, or on one of its lectures (optionally at a moment). Kept until you delete it."""
    if courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")
    if body.lecture_id is not None and courses.lecture_course_id(session, body.lecture_id) != course_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That lecture isn't in this course.")
    return repository.add_note(session, learner.id, course_id, body.text, body.lecture_id, body.at_s)


@router.get("/courses/{course_id}/notes")
def list_notes(course_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[Note]:
    """The course's notes, newest first."""
    if courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")
    return repository.notes_for_course(session, course_id)


@router.put("/notes/{note_id}")
def change_note(note_id: uuid.UUID, body: NoteEdit, session: SessionDep, learner: LearnerDep) -> Note:
    _own_note(session, note_id, learner)
    note = repository.edit_note(session, note_id, body.text)
    assert note is not None  # it was just found
    return note


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> None:
    _own_note(session, note_id, learner)
    repository.delete_note(session, note_id)


def _own_note(session: SessionDep, note_id: uuid.UUID, learner: Learner) -> None:
    found = repository.get_note(session, note_id)
    if found is None or found[1] != learner.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found.")
