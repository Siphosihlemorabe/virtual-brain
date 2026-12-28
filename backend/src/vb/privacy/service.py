"""Deleting everything about a learner (F16), in the order of database.md §5: children before the rows they point at
(rule P10), each table in small batches, each batch its own transaction (P9).

First the learner's jobs are emptied, so the worker can't start on material that is about to go; then the rows; then
the screenshots' images, after their rows, so a failure part-way never leaves a row pointing at a missing picture.
Run it again after a failure and it finishes the job: every step starts from what is still there.
"""

import uuid
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from sqlalchemy.orm import Session

from vb.accounts import repository as accounts
from vb.capture import repository as capture
from vb.capture.api import capture_dir
from vb.capture.images import image_store
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.learning import repository as learning
from vb.notes import repository as notes
from vb.quiz import repository as quiz

BATCH = 500  # rows per transaction: well under DSQL's limit (P9)

T = TypeVar("T")
Erase = Callable[[Session, str, list[uuid.UUID]], int]


def delete_learner_data(session: Session, learner_id: uuid.UUID) -> dict[str, int]:
    """Deletes it all and returns how many rows of each table went."""
    material = courses.learner_material(session, learner_id)
    captured = capture.learner_captures(session, learner_id, material["lecture"])
    answers = quiz.learner_answers(
        session, learner_id, material["segment"], material["concept"], captured["course_quiz"]
    )
    brain = learning.learner_brain(session, learner_id, material["concept"])
    note_ids = notes.note_ids_of(session, learner_id)
    images = capture.image_keys(session, captured["screenshot"])

    _forget_jobs(session, material, captured, answers, note_ids)

    steps: list[tuple[str, Erase, list[uuid.UUID]]] = [
        ("study_session", capture.erase, captured["study_session"]),
        ("note", notes.erase, note_ids),
        ("course_quiz_answer", quiz.erase, answers["course_quiz_answer"]),
        ("attempt_exclusion", quiz.erase, answers["attempt_exclusion"]),
        ("item_report", quiz.erase, answers["item_report"]),
        ("attempt", quiz.erase, answers["attempt"]),
        ("confusion", learning.erase, brain["confusion"]),
        ("concept_state", learning.erase, brain["concept_state"]),
        ("explanation", quiz.erase, answers["explanation"]),
        ("item", quiz.erase, answers["item"]),
        ("prerequisite", courses.erase, material["prerequisite"]),
        ("concept", courses.erase, material["concept"]),
        ("course_quiz", capture.erase, captured["course_quiz"]),
        ("screenshot", capture.erase, captured["screenshot"]),
        ("segment", courses.erase, material["segment"]),
        ("lecture", courses.erase, material["lecture"]),
        ("course", courses.erase, material["course"]),
        ("consent", accounts.erase, accounts.consent_ids(session, learner_id)),
        ("learner", accounts.erase, [learner_id]),
    ]
    deleted: dict[str, int] = {}
    for table, erase, ids in steps:
        deleted[table] = 0
        for batch in _batches(ids):
            deleted[table] += erase(session, table, batch)
            session.commit()

    store = image_store()
    for key in images:
        store.delete(key)
    return deleted


def _forget_jobs(
    session: Session,
    material: dict[str, list[uuid.UUID]],
    captured: dict[str, list[uuid.UUID]],
    answers: dict[str, list[uuid.UUID]],
    note_ids: list[uuid.UUID],
) -> None:
    """Empties the jobs about the learner's material, and deletes audio still waiting to be transcribed."""
    subjects = (
        [f"segment:{i}" for i in material["segment"]]
        + [f"capture:{i}" for i in material["lecture"]]
        + [f"screenshot:{i}" for i in captured["screenshot"]]
        + [f"note:{i}" for i in note_ids]
        + [f"report:{i}" for i in answers["item_report"]]
        + [f"spot:{i}" for i in material["course"]]
        + [f"explain:{i}" for i in answers["explanation"]]
    )
    folder = capture_dir().resolve()
    for batch in _batches(subjects):
        found = jobs.jobs_about(session, batch)
        for job in found:
            audio = job.payload.get("path")
            # Only a file in the capture folder: a path read from the database is never trusted further than that.
            if isinstance(audio, str) and Path(audio).resolve().parent == folder:
                Path(audio).unlink(missing_ok=True)
        jobs.forget(session, [job.id for job in found])
        session.commit()


def _batches(items: list[T]) -> list[list[T]]:
    return [items[start : start + BATCH] for start in range(0, len(items), BATCH)]
