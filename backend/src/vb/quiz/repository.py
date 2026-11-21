"""The only code that reads or writes the quiz tables (rule P2). Functions never commit."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from vb.quiz.models import ItemRecord
from vb.quiz.schemas import Item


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
