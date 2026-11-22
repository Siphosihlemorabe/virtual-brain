"""The only code that reads or writes the quiz tables (rule P2). Functions never commit."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from vb.core.db import utcnow
from vb.quiz.models import AttemptRecord, ItemRecord
from vb.quiz.schemas import Attempt, Item


def create_item(
    session: Session,
    *,
    concept_id: uuid.UUID,
    segment_id: uuid.UUID,
    question: str,
    options: list[str],
    key_index: int,
    cited_start_s: float | None,
    cited_end_s: float | None,
    cited_quote: str,
    distractor_concepts: list[uuid.UUID | None],
    status: str,
    review_log: list[dict[str, Any]],
    prompt_version: str,
    model: str,
) -> Item:
    record = ItemRecord(
        concept_id=concept_id,
        segment_id=segment_id,
        question=question,
        options=options,
        key_index=key_index,
        cited_start_s=cited_start_s,
        cited_end_s=cited_end_s,
        cited_quote=cited_quote,
        distractor_concepts=[str(c) if c else None for c in distractor_concepts],  # JSON has no UUID type
        status=status,
        review_log=review_log,
        prompt_version=prompt_version,
        model=model,
    )
    session.add(record)
    session.flush()
    return Item.model_validate(record)


def items_for_segment(session: Session, segment_id: uuid.UUID) -> list[Item]:
    """Every question made from a segment, whatever its status."""
    stmt = select(ItemRecord).where(ItemRecord.segment_id == segment_id).order_by(ItemRecord.created_at)
    return [Item.model_validate(r) for r in session.scalars(stmt)]


def live_counts_by_concept(session: Session, concept_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """How many live questions each concept has (concepts with none are left out)."""
    if not concept_ids:
        return {}
    stmt = (
        select(ItemRecord.concept_id, func.count())
        .where(ItemRecord.concept_id.in_(concept_ids), ItemRecord.status == "live")
        .group_by(ItemRecord.concept_id)
    )
    return {concept_id: count for concept_id, count in session.execute(stmt)}


def get_item(session: Session, item_id: uuid.UUID) -> Item | None:
    record = session.get(ItemRecord, item_id)
    return Item.model_validate(record) if record else None


def live_items_for_segments(session: Session, segment_ids: list[uuid.UUID]) -> list[Item]:
    """The questions ready for the quiz, from these segments, grouped by segment in the order given."""
    if not segment_ids:
        return []
    stmt = select(ItemRecord).where(ItemRecord.segment_id.in_(segment_ids), ItemRecord.status == "live")
    by_segment: dict[uuid.UUID, list[Item]] = {}
    for record in session.scalars(stmt.order_by(ItemRecord.created_at)):
        by_segment.setdefault(record.segment_id, []).append(Item.model_validate(record))
    return [item for segment_id in segment_ids for item in by_segment.get(segment_id, [])]


def record_attempt(
    session: Session,
    *,
    learner_id: uuid.UUID,
    item_id: uuid.UUID,
    chosen_index: int,
    correct: bool,
    confidence: float,
    seconds_taken: float,
) -> Attempt:
    """Add an answer to the attempts log. There is deliberately no function to change or delete one."""
    record = AttemptRecord(
        learner_id=learner_id,
        item_id=item_id,
        chosen_index=chosen_index,
        correct=correct,
        confidence=confidence,
        seconds_taken=seconds_taken,
        answered_at=utcnow(),
    )
    session.add(record)
    session.flush()
    return Attempt.model_validate(record)


def attempts_for_item(session: Session, item_id: uuid.UUID) -> list[Attempt]:
    stmt = select(AttemptRecord).where(AttemptRecord.item_id == item_id).order_by(AttemptRecord.answered_at)
    return [Attempt.model_validate(r) for r in session.scalars(stmt)]
