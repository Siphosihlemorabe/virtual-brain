"""The only code that reads or writes the accounts tables (rule P2).

Functions take a Session from the caller and never commit: the caller decides when a transaction ends.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from vb.accounts.models import ConsentRecord, LearnerRecord
from vb.accounts.schemas import Learner
from vb.core.db import delete_ids, utcnow


def create_learner(session: Session, email: str | None = None, display_name: str | None = None) -> Learner:
    record = LearnerRecord(email=email, display_name=display_name)
    session.add(record)
    session.flush()  # sends the INSERT now, so id and created_at are filled in and errors surface here
    return Learner.model_validate(record)


def get_learner(session: Session, learner_id: uuid.UUID) -> Learner | None:
    record = session.get(LearnerRecord, learner_id)
    return Learner.model_validate(record) if record else None


def get_or_create_learner_by_email(session: Session, email: str, display_name: str | None = None) -> Learner:
    """The learner with this email, created on first use."""
    record = session.scalars(select(LearnerRecord).where(LearnerRecord.email == email)).first()
    if record is None:
        return create_learner(session, email=email, display_name=display_name)
    return Learner.model_validate(record)


def record_consent(session: Session, learner_id: uuid.UUID, notice_version: str) -> datetime:
    accepted_at = utcnow()
    session.add(ConsentRecord(learner_id=learner_id, notice_version=notice_version, accepted_at=accepted_at))
    session.flush()
    return accepted_at


def consent_accepted_at(session: Session, learner_id: uuid.UUID, notice_version: str) -> datetime | None:
    """When this learner last accepted this version of the notice, or None."""
    stmt = (
        select(ConsentRecord.accepted_at)
        .where(ConsentRecord.learner_id == learner_id, ConsentRecord.notice_version == notice_version)
        .order_by(ConsentRecord.accepted_at.desc())
        .limit(1)
    )
    return session.scalars(stmt).first()


# ---------------------------------------------------------------- delete my data (F16)


def consent_ids(session: Session, learner_id: uuid.UUID) -> list[uuid.UUID]:
    return list(session.scalars(select(ConsentRecord.id).where(ConsentRecord.learner_id == learner_id)))


_ERASABLE: dict[str, Any] = {"consent": ConsentRecord, "learner": LearnerRecord}


def erase(session: Session, table: str, ids: list[uuid.UUID]) -> int:
    return delete_ids(session, _ERASABLE[table], ids)
