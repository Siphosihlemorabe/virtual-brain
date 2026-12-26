"""What the accounts module hands to the rest of the app: plain Pydantic models, never database rows (rule P2)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Learner(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    created_at: datetime
    email: str | None
    display_name: str | None


class ConsentStatus(BaseModel):
    notice_version: str
    notice: str  # the text to show before the first capture (F1)
    accepted: bool
    accepted_at: datetime | None


class ConsentIn(BaseModel):
    notice_version: str  # the version the learner saw: accepting an older text doesn't count
