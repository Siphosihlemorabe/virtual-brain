"""The only code that reads or writes the learning tables (rule P2). Functions never commit."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from vb.core.db import delete_ids
from vb.learning.models import ConceptStateRecord, ConfusionRecord
from vb.learning.schemas import ConceptState, Confusion


def get_state(session: Session, learner_id: uuid.UUID, concept_id: uuid.UUID) -> ConceptState | None:
    record = _state_record(session, learner_id, concept_id)
    return ConceptState.model_validate(record) if record else None


def states_for(session: Session, learner_id: uuid.UUID) -> list[ConceptState]:
    stmt = select(ConceptStateRecord).where(ConceptStateRecord.learner_id == learner_id)
    return [ConceptState.model_validate(r) for r in session.scalars(stmt)]


def save_state(session: Session, values: dict[str, Any]) -> None:
    """Insert or replace the state of (learner_id, concept_id): it is derived, so the new one simply wins."""
    record = _state_record(session, values["learner_id"], values["concept_id"])
    if record is None:
        session.add(ConceptStateRecord(**values))
    else:
        for name, value in values.items():
            setattr(record, name, value)
    session.flush()


def delete_state(session: Session, learner_id: uuid.UUID, concept_id: uuid.UUID) -> None:
    """When no answers about the concept count any more (all excluded), the Brain knows nothing about it."""
    record = _state_record(session, learner_id, concept_id)
    if record is not None:
        session.delete(record)
        session.flush()


def replace_confusions(
    session: Session, learner_id: uuid.UUID, concept_id: uuid.UUID, evidence: dict[uuid.UUID, list[uuid.UUID]]
) -> None:
    """Set the confusions of one concept to exactly these (confused_with -> attempt ids). Derived, so replaced."""
    stmt = select(ConfusionRecord).where(
        ConfusionRecord.learner_id == learner_id, ConfusionRecord.concept_id == concept_id
    )
    for record in session.scalars(stmt):
        session.delete(record)
    session.flush()
    session.add_all(
        ConfusionRecord(
            learner_id=learner_id,
            concept_id=concept_id,
            confused_with_id=other,
            count=len(attempt_ids),
            evidence=[str(a) for a in attempt_ids],  # JSON has no UUID type
        )
        for other, attempt_ids in evidence.items()
    )
    session.flush()


def confusions_for(session: Session, learner_id: uuid.UUID) -> list[Confusion]:
    stmt = (
        select(ConfusionRecord).where(ConfusionRecord.learner_id == learner_id).order_by(ConfusionRecord.count.desc())
    )
    return [Confusion.model_validate(r) for r in session.scalars(stmt)]


def _state_record(session: Session, learner_id: uuid.UUID, concept_id: uuid.UUID) -> ConceptStateRecord | None:
    stmt = select(ConceptStateRecord).where(
        ConceptStateRecord.learner_id == learner_id, ConceptStateRecord.concept_id == concept_id
    )
    return session.scalars(stmt).first()


def delete_concept_data(session: Session, concept_id: uuid.UUID) -> None:
    """Every learner's state and confusions about a concept that no longer exists (F28: emptied by a merge)."""
    for state in session.scalars(select(ConceptStateRecord).where(ConceptStateRecord.concept_id == concept_id)):
        session.delete(state)
    query = select(ConfusionRecord).where(
        (ConfusionRecord.concept_id == concept_id) | (ConfusionRecord.confused_with_id == concept_id)
    )
    for confusion in session.scalars(query):
        session.delete(confusion)
    session.flush()


# ---------------------------------------------------------------- delete my data (F16)


def learner_brain(session: Session, learner_id: uuid.UUID, concept_ids: list[uuid.UUID]) -> dict[str, list[uuid.UUID]]:
    """The ids of this learner's Brain rows, and of any row about these concepts."""
    confusions = select(ConfusionRecord.id).where(
        (ConfusionRecord.learner_id == learner_id)
        | ConfusionRecord.concept_id.in_(concept_ids)
        | ConfusionRecord.confused_with_id.in_(concept_ids)
    )
    states = select(ConceptStateRecord.id).where(
        (ConceptStateRecord.learner_id == learner_id) | ConceptStateRecord.concept_id.in_(concept_ids)
    )
    return {"confusion": list(session.scalars(confusions)), "concept_state": list(session.scalars(states))}


_ERASABLE: dict[str, Any] = {"confusion": ConfusionRecord, "concept_state": ConceptStateRecord}


def erase(session: Session, table: str, ids: list[uuid.UUID]) -> int:
    return delete_ids(session, _ERASABLE[table], ids)
