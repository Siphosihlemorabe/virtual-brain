"""The only code that reads or writes the notes table (rule P2). Functions never commit."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from vb.core.db import utcnow
from vb.notes.models import NoteRecord
from vb.notes.schemas import Note


def add_note(
    session: Session,
    learner_id: uuid.UUID,
    course_id: uuid.UUID,
    text: str,
    lecture_id: uuid.UUID | None = None,
    at_s: float | None = None,
) -> Note:
    record = NoteRecord(
        learner_id=learner_id, course_id=course_id, lecture_id=lecture_id, at_s=at_s, text=text, updated_at=utcnow()
    )
    session.add(record)
    session.flush()
    return Note.model_validate(record)


def notes_for_course(session: Session, course_id: uuid.UUID) -> list[Note]:
    """Newest first."""
    query = select(NoteRecord).where(NoteRecord.course_id == course_id).order_by(NoteRecord.created_at.desc())
    return [Note.model_validate(r) for r in session.scalars(query)]


def get_note(session: Session, note_id: uuid.UUID) -> tuple[Note, uuid.UUID] | None:
    """The note and whose it is."""
    record = session.get(NoteRecord, note_id)
    return (Note.model_validate(record), record.learner_id) if record else None


def edit_note(session: Session, note_id: uuid.UUID, text: str) -> Note | None:
    record = session.get(NoteRecord, note_id)
    if record is None:
        return None
    record.text, record.updated_at = text, utcnow()
    session.flush()
    return Note.model_validate(record)


def delete_note(session: Session, note_id: uuid.UUID) -> None:
    record = session.get(NoteRecord, note_id)
    if record is not None:
        session.delete(record)
        session.flush()
