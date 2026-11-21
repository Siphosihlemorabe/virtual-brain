"""Tables owned by the quiz module (docs/design/database.md §3.3)."""

import uuid
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity


class ItemRecord(Entity):
    """A question (F5), checked by the Reviewer before anyone sees it (F6). Never deleted: retired ones keep history."""

    __tablename__ = "item"
    __table_args__ = (Index("ix_item_concept_id_status", "concept_id", "status"),)

    concept_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("concept.id"))
    segment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("segment.id"))
    question: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON)  # exactly 4
    key_index: Mapped[int] = mapped_column(Integer)  # 0-3
    # The evidence for the answer. The times come from finding the quote in the transcript (agents.checks.find_quote),
    # not from the model; they are null for transcripts without timestamps.
    cited_start_s: Mapped[float | None] = mapped_column(Float)
    cited_end_s: Mapped[float | None] = mapped_column(Float)
    cited_quote: Mapped[str] = mapped_column(Text)
    # Per option: the concept a wrong option belongs to, or null (always null for the key). For confusions (F11).
    distractor_concepts: Mapped[list[Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20))  # pending | live | dropped (failed review) | retired (F20)
    review_log: Mapped[list[Any]] = mapped_column(JSON)  # the Reviewer's flags, fixes and re-checks
    prompt_version: Mapped[str] = mapped_column(String(100))  # e.g. "tutor.v1"
    model: Mapped[str] = mapped_column(String(100))
