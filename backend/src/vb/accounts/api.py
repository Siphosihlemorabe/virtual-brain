"""HTTP routes for the accounts module."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from vb.accounts import repository
from vb.accounts.auth import current_learner
from vb.accounts.consent import NOTICE, NOTICE_VERSION
from vb.accounts.schemas import ConsentIn, ConsentStatus, Learner
from vb.core.db import get_session

router = APIRouter(tags=["accounts"])

SessionDep = Annotated[Session, Depends(get_session)]
LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.get("/me")
def me(learner: Annotated[Learner, Depends(current_learner)]) -> Learner:
    """Who you are, as the app sees you."""
    return learner


@router.get("/consent")
def get_consent(session: SessionDep, learner: LearnerDep) -> ConsentStatus:
    """The capture notice, and whether you have accepted this version of it (F1)."""
    accepted_at = repository.consent_accepted_at(session, learner.id, NOTICE_VERSION)
    return ConsentStatus(
        notice_version=NOTICE_VERSION, notice=NOTICE, accepted=accepted_at is not None, accepted_at=accepted_at
    )


@router.post("/consent", status_code=status.HTTP_201_CREATED)
def accept_consent(body: ConsentIn, session: SessionDep, learner: LearnerDep) -> ConsentStatus:
    """Accept the notice. Only the current version can be accepted: you must have seen the text that applies."""
    if body.notice_version != NOTICE_VERSION:
        raise HTTPException(status.HTTP_409_CONFLICT, "That notice has changed; read the current one first.")
    accepted_at = repository.record_consent(session, learner.id, NOTICE_VERSION)
    return ConsentStatus(notice_version=NOTICE_VERSION, notice=NOTICE, accepted=True, accepted_at=accepted_at)
