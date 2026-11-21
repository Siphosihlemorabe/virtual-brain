"""HTTP routes for following the agents' work on a lecture (F4-F6), and trying a failed segment again."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.agents import progress
from vb.agents.schemas import LectureConcept, SegmentProgress
from vb.core.db import get_session
from vb.courses import repository as courses

router = APIRouter(tags=["agents"])

SessionDep = Annotated[Session, Depends(get_session)]
LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.get("/lectures/{lecture_id}/progress")
def lecture_progress(lecture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[SegmentProgress]:
    """Per segment: queued, running, done or failed; questions live and dropped; the agents' log."""
    _own_lecture(session, lecture_id, learner)
    return progress.lecture_progress(session, lecture_id)


@router.get("/lectures/{lecture_id}/concepts")
def lecture_concepts(lecture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[LectureConcept]:
    """Concepts first taught in this lecture, with their exam task and prerequisites."""
    course_id = _own_lecture(session, lecture_id, learner)
    return progress.lecture_concepts(session, course_id, lecture_id)


@router.post("/segments/{segment_id}/retry", status_code=status.HTTP_202_ACCEPTED)
def retry_segment(segment_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> SegmentProgress:
    """Try a failed segment again, with a fresh set of attempts. 202: queued, the worker will pick it up."""
    found = courses.get_segment(session, segment_id)
    if found is None or courses.get_course_for(session, found[0].id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Segment not found.")
    retried = progress.retry_segment(session, found[1])
    if retried is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a segment that failed can be tried again.")
    return retried


def _own_lecture(session: Session, lecture_id: uuid.UUID, learner: Learner) -> uuid.UUID:
    """The lecture's course ID. 404 (not 403) for someone else's lecture, so its existence isn't revealed."""
    course_id = courses.lecture_course_id(session, lecture_id)
    if course_id is None or courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lecture not found.")
    return course_id
