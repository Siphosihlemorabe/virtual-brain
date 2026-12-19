"""The job and job_log tables (docs/design/database.md §3.5)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity, UTCDateTime


class JobRecord(Entity):
    __tablename__ = "job"
    __table_args__ = (
        Index("ix_job_status_created_at", "status", "created_at"),
        Index("ix_job_subject", "subject"),
    )

    kind: Mapped[str] = mapped_column(String(100))  # which handler runs it, e.g. "process_segment"
    # What the job is about, e.g. "segment:<id>", to find it without searching inside the JSON payload (whose query
    # syntax differs between databases, rule P6). Null for jobs before M2c-2 and jobs about nothing in particular.
    subject: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20))  # queued | running | done | failed
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)  # the handler's inputs
    attempts: Mapped[int] = mapped_column(Integer)  # how many times it has been started
    error: Mapped[str | None] = mapped_column(Text)  # the last error, if any
    # What the handler found, for whoever follows the job, e.g. {"speech_found": false} (added 19 Dec, 0031).
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class JobLogRecord(Entity):
    __tablename__ = "job_log"
    __table_args__ = (Index("ix_job_log_job_id_created_at", "job_id", "created_at"),)

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job.id"))
    agent: Mapped[str] = mapped_column(String(50))  # Planner, Tutor, Reviewer, …
    kind: Mapped[str] = mapped_column(String(20))  # info | flag | fix | recheck | error
    message: Mapped[str] = mapped_column(Text)
    # 1, 2, 3… within the job. The clock can give several lines the same created_at (it ticks only every ~0.5 ms
    # on Windows), so this keeps the order. Null on lines written before it existed (added in M2b).
    seq: Mapped[int | None] = mapped_column(Integer)
