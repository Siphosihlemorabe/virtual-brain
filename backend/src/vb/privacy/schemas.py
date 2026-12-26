"""What the privacy module hands out."""

from pydantic import BaseModel


class DataDeleted(BaseModel):
    """How many rows of each table were deleted, so the learner can see it was done (F16)."""

    deleted: dict[str, int]
