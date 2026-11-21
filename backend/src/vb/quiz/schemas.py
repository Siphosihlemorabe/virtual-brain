"""What the quiz module hands out."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class Item(BaseModel):
    """A stored question (F5) with the Reviewer's verdict (F6)."""

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    created_at: datetime
    concept_id: uuid.UUID
    segment_id: uuid.UUID
    question: str
    options: list[str]
    key_index: int
    cited_start_s: float | None
    cited_end_s: float | None
    cited_quote: str
    distractor_concepts: list[uuid.UUID | None]
    status: str  # pending | live | dropped | retired
    review_log: list[dict[str, Any]]
    prompt_version: str
    model: str
