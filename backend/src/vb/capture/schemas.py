"""What the capture module hands out."""

import uuid

from pydantic import BaseModel

from vb.core.jobs.schemas import JobStatus


class Capture(BaseModel):
    """One uploaded stretch of tab audio and its transcription (F3). Its id is the transcription job's id."""

    id: uuid.UUID
    lecture_id: uuid.UUID
    start_s: float  # where it starts in the lecture
    status: JobStatus  # queued | running | done | failed
    error: str | None  # why it failed, after the last try (the audio is then deleted: capture that part again)
