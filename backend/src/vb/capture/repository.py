"""The only code that reads or writes the capture tables (rule P2).

Functions take a Session from the caller and never commit: the caller decides when a transaction ends.
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from vb.capture.models import CourseQuizRecord, ScreenshotRecord, StudySessionRecord
from vb.capture.schemas import CourseQuiz, Screenshot, StudySession
from vb.core.db import delete_ids


def add_screenshot(
    session: Session, lecture_id: uuid.UUID, at_s: float, trigger: str, content_type: str, image_key: str
) -> Screenshot:
    record = ScreenshotRecord(
        lecture_id=lecture_id, at_s=at_s, trigger=trigger, content_type=content_type, image_key=image_key
    )
    session.add(record)
    session.flush()
    return Screenshot.model_validate(record)


def screenshots_for(session: Session, lecture_id: uuid.UUID) -> list[Screenshot]:
    """A lecture's screenshots in time order."""
    query = select(ScreenshotRecord).where(ScreenshotRecord.lecture_id == lecture_id).order_by(ScreenshotRecord.at_s)
    return [Screenshot.model_validate(r) for r in session.scalars(query)]


def screenshots_between(
    session: Session, lecture_id: uuid.UUID, after_s: float | None, upto_s: float | None
) -> list[Screenshot]:
    """A lecture's screenshots taken after `after_s` (None: from the start) up to `upto_s` (None: to the end)."""
    query = select(ScreenshotRecord).where(ScreenshotRecord.lecture_id == lecture_id)
    if after_s is not None:
        query = query.where(ScreenshotRecord.at_s > after_s)
    if upto_s is not None:
        query = query.where(ScreenshotRecord.at_s <= upto_s)
    return [Screenshot.model_validate(r) for r in session.scalars(query.order_by(ScreenshotRecord.at_s))]


def get_screenshot(session: Session, screenshot_id: uuid.UUID) -> tuple[Screenshot, str] | None:
    """The screenshot and its image key (the key stays inside the backend: it is never handed out)."""
    record = session.get(ScreenshotRecord, screenshot_id)
    return (Screenshot.model_validate(record), record.image_key) if record else None


def set_kind(session: Session, screenshot_id: uuid.UUID, kind: str) -> None:
    record = session.get(ScreenshotRecord, screenshot_id)
    if record is not None:
        record.kind = kind
        session.flush()


def set_reading(session: Session, screenshot_id: uuid.UUID, kind: str, text: str | None) -> None:
    """What the screen reader saw: its kind (F25) and its visible text (F29)."""
    record = session.get(ScreenshotRecord, screenshot_id)
    if record is not None:
        record.kind, record.text = kind, text or None
        session.flush()


def set_hand_kind(session: Session, screenshot_id: uuid.UUID, kind: str) -> Screenshot | None:
    record = session.get(ScreenshotRecord, screenshot_id)
    if record is None:
        return None
    record.hand_kind = kind
    session.flush()
    return Screenshot.model_validate(record)


def labels_for_lectures(session: Session, lecture_ids: list[uuid.UUID]) -> list[tuple[str | None, str]]:
    """(screen reader's kind, hand label) for every hand-labelled screenshot of these lectures."""
    if not lecture_ids:
        return []
    query = select(ScreenshotRecord.kind, ScreenshotRecord.hand_kind).where(
        ScreenshotRecord.lecture_id.in_(lecture_ids), ScreenshotRecord.hand_kind.is_not(None)
    )
    return [(kind, hand) for kind, hand in session.execute(query) if hand is not None]


def add_course_quiz(
    session: Session,
    screenshot_id: uuid.UUID,
    lecture_id: uuid.UUID,
    question: str,
    options: list[str],
    concept_ids: list[uuid.UUID],
) -> CourseQuiz:
    record = CourseQuizRecord(
        screenshot_id=screenshot_id,
        lecture_id=lecture_id,
        question=question,
        options=options,
        concept_ids=[str(c) for c in concept_ids],  # JSON has no UUID type
    )
    session.add(record)
    session.flush()
    return _course_quiz(record)


def reading_for(session: Session, screenshot_id: uuid.UUID) -> tuple[str | None, CourseQuiz | None]:
    """What the screen reader saw (None until read) and the course quiz written out from it, if any."""
    record = session.get(ScreenshotRecord, screenshot_id)
    quiz = session.scalars(select(CourseQuizRecord).where(CourseQuizRecord.screenshot_id == screenshot_id)).first()
    return (record.kind if record else None), (_course_quiz(quiz) if quiz else None)


def get_course_quiz(session: Session, course_quiz_id: uuid.UUID) -> CourseQuiz | None:
    record = session.get(CourseQuizRecord, course_quiz_id)
    return _course_quiz(record) if record else None


def _course_quiz(record: CourseQuizRecord) -> CourseQuiz:
    return CourseQuiz(
        id=record.id,
        screenshot_id=record.screenshot_id,
        lecture_id=record.lecture_id,
        question=record.question,
        options=record.options,
        concept_ids=[uuid.UUID(c) for c in record.concept_ids],
    )


def delete_screenshot(session: Session, screenshot_id: uuid.UUID) -> None:
    record = session.get(ScreenshotRecord, screenshot_id)
    if record is not None:
        session.delete(record)
        session.flush()


def course_quizzes_for_lectures(session: Session, lecture_ids: list[uuid.UUID]) -> list[CourseQuiz]:
    if not lecture_ids:
        return []
    query = select(CourseQuizRecord).where(CourseQuizRecord.lecture_id.in_(lecture_ids))
    return [_course_quiz(r) for r in session.scalars(query)]


def remap_course_quizzes(session: Session, lecture_id: uuid.UUID, mapping: dict[uuid.UUID, uuid.UUID | None]) -> None:
    """Point a lecture's course quizzes at other concepts (F28, when the lecture moves course)."""
    for record in session.scalars(select(CourseQuizRecord).where(CourseQuizRecord.lecture_id == lecture_id)):
        record.concept_ids = [str(mapping.get(uuid.UUID(c)) or c) for c in record.concept_ids]
    session.flush()


# ---------------------------------------------------------------- F30: study sessions


def start_study_session(session: Session, learner_id: uuid.UUID) -> StudySession:
    record = StudySessionRecord(learner_id=learner_id)
    session.add(record)
    session.flush()
    return StudySession.model_validate(record)


def get_study_session(session: Session, study_session_id: uuid.UUID) -> tuple[StudySession, uuid.UUID] | None:
    """The session and whose it is."""
    record = session.get(StudySessionRecord, study_session_id)
    return (StudySession.model_validate(record), record.learner_id) if record else None


# ---------------------------------------------------------------- delete my data (F16)


def learner_captures(
    session: Session, learner_id: uuid.UUID, lecture_ids: list[uuid.UUID]
) -> dict[str, list[uuid.UUID]]:
    """The ids of this learner's study sessions, and of the screenshots and course quizzes of these lectures."""
    sittings = select(StudySessionRecord.id).where(StudySessionRecord.learner_id == learner_id)
    shots = select(ScreenshotRecord.id).where(ScreenshotRecord.lecture_id.in_(lecture_ids))
    quizzes = select(CourseQuizRecord.id).where(CourseQuizRecord.lecture_id.in_(lecture_ids))
    return {
        "study_session": list(session.scalars(sittings)),
        "screenshot": list(session.scalars(shots)),
        "course_quiz": list(session.scalars(quizzes)),
    }


def image_keys(session: Session, screenshot_ids: list[uuid.UUID]) -> list[str]:
    if not screenshot_ids:
        return []
    return list(session.scalars(select(ScreenshotRecord.image_key).where(ScreenshotRecord.id.in_(screenshot_ids))))


_ERASABLE: dict[str, Any] = {
    "study_session": StudySessionRecord,
    "screenshot": ScreenshotRecord,
    "course_quiz": CourseQuizRecord,
}


def erase(session: Session, table: str, ids: list[uuid.UUID]) -> int:
    return delete_ids(session, _ERASABLE[table], ids)
