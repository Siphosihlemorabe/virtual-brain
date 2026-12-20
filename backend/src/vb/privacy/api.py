"""HTTP routes for deleting your data (F16)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.core.db import SessionDep
from vb.privacy.schemas import DataDeleted
from vb.privacy.service import delete_learner_data

router = APIRouter(tags=["privacy"])

LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.delete("/me")
def delete_my_data(session: SessionDep, learner: LearnerDep) -> DataDeleted:
    """Deletes everything about you: courses, lectures and transcripts, questions and answers, the Brain, notes,
    screenshots and their images, course quizzes, study sessions and consent. It can't be undone."""
    return DataDeleted(deleted=delete_learner_data(session, learner.id))
