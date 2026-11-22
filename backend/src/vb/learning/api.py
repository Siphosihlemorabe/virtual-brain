"""HTTP routes for the Brain: what to review now (F12)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.core.db import get_session, utcnow
from vb.courses import repository as courses
from vb.learning.reviews import review_items
from vb.quiz.questions import as_quiz_question
from vb.quiz.schemas import QuizQuestion

router = APIRouter(tags=["learning"])

SessionDep = Annotated[Session, Depends(get_session)]
LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.get("/courses/{course_id}/reviews")
def reviews(course_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[QuizQuestion]:
    """The questions due for review now, one per due concept, answered like the quiz (POST /items/{id}/attempts)."""
    _own_course(session, course_id, learner)
    return [as_quiz_question(item) for item in review_items(session, learner.id, course_id, utcnow())]


def _own_course(session: Session, course_id: uuid.UUID, learner: Learner) -> None:
    if courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")
