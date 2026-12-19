"""What the capture module hands out."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from vb.core.jobs.schemas import JobStatus


class Screenshot(BaseModel):
    """One picture of the captured tab (F21), kept until the learner deletes it.

    The image itself is at /v1/screenshots/{id}/image.
    """

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: uuid.UUID
    created_at: datetime
    lecture_id: uuid.UUID
    at_s: float  # seconds from the start of the lecture's capture
    trigger: Literal["auto", "manual"]  # the screen changed, or the learner pressed "Add screenshot"
    content_type: str


class Capture(BaseModel):
    """One uploaded stretch of tab audio and its transcription (F3). Its id is the transcription job's id."""

    id: uuid.UUID
    lecture_id: uuid.UUID
    start_s: float  # where it starts in the lecture
    status: JobStatus  # queued | running | done | failed
    error: str | None  # why it failed, after the last try (the audio is then deleted: capture that part again)
    speech_found: bool | None  # once transcribed: False means silence (was the video playing?), so no questions
