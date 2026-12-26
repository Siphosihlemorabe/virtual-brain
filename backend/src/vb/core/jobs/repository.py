"""The only code that reads or writes the job tables (rule P2). Functions never commit; the runner does."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import case, delete, func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from vb.core.db import utcnow
from vb.core.jobs.models import JobLogRecord, JobRecord
from vb.core.jobs.schemas import Job, JobLogLine

MAX_ATTEMPTS = 3


def enqueue(session: Session, kind: str, payload: dict[str, Any], subject: str | None = None) -> Job:
    record = JobRecord(kind=kind, subject=subject, status="queued", payload=payload, attempts=0)
    session.add(record)
    session.flush()
    return Job.model_validate(record)


def jobs_for_subject(session: Session, subject: str) -> list[Job]:
    """Every job about this subject (e.g. "capture:<lecture id>"), oldest first."""
    stmt = select(JobRecord).where(JobRecord.subject == subject).order_by(JobRecord.created_at)
    return [Job.model_validate(r) for r in session.scalars(stmt)]


def job_for_subject(session: Session, subject: str) -> Job | None:
    """The job about this subject (e.g. "segment:<id>"): the most recent one if there are several."""
    stmt = select(JobRecord).where(JobRecord.subject == subject).order_by(JobRecord.created_at.desc()).limit(1)
    record = session.scalars(stmt).first()
    return Job.model_validate(record) if record else None


def retry_failed(session: Session, job_id: uuid.UUID) -> bool:
    """Put a failed job back in the queue with a fresh set of attempts. False if it hadn't failed.

    The last error is kept until a run succeeds, so the learner can still see what went wrong.
    """
    stmt = (
        update(JobRecord)
        .where(JobRecord.id == job_id, JobRecord.status == "failed")
        .values(status="queued", attempts=0, started_at=None, finished_at=None)
    )
    result: CursorResult[Any] = session.execute(stmt)  # type: ignore[assignment]
    session.expire_all()
    return result.rowcount == 1


def get_job(session: Session, job_id: uuid.UUID) -> Job | None:
    record = session.get(JobRecord, job_id)
    return Job.model_validate(record) if record else None


# F26: jobs a learner is waiting on (transcription, questions) go first; these only when nothing else waits.
LOW_PRIORITY = ("read_screenshot",)


def next_queued_id(session: Session) -> uuid.UUID | None:
    """The next queued job, or None: oldest first, but low-priority kinds only after every other kind."""
    later = case((JobRecord.kind.in_(LOW_PRIORITY), 1), else_=0)  # CASE is standard SQL (rule P6)
    stmt = select(JobRecord.id).where(JobRecord.status == "queued").order_by(later, JobRecord.created_at).limit(1)
    return session.scalars(stmt).first()


def claim(session: Session, job_id: uuid.UUID) -> bool:
    """Mark a queued job as running. Returns False if someone else claimed it first.

    The WHERE status = 'queued' makes this safe without database-specific locking (rule P6):
    if two runners race, only one UPDATE changes a row.
    """
    stmt = (
        update(JobRecord)
        .where(JobRecord.id == job_id, JobRecord.status == "queued")
        .values(status="running", started_at=utcnow(), attempts=JobRecord.attempts + 1)
    )
    result: CursorResult[Any] = session.execute(stmt)  # type: ignore[assignment]
    session.expire_all()  # make later reads see the new values
    return result.rowcount == 1


def finish(session: Session, job_id: uuid.UUID) -> None:
    session.execute(
        update(JobRecord).where(JobRecord.id == job_id).values(status="done", finished_at=utcnow(), error=None)
    )
    session.expire_all()


def set_result(session: Session, job_id: uuid.UUID, result: dict[str, Any]) -> None:
    """What the handler found, for whoever follows the job (saved with the handler's other work)."""
    job = session.get(JobRecord, job_id)
    if job is not None:
        job.result = result
        session.flush()


def fail(session: Session, job_id: uuid.UUID, error: str, final: bool = False) -> None:
    """Back to the queue for another try, or failed for good after MAX_ATTEMPTS (or straight away if final)."""
    job = session.get(JobRecord, job_id)
    if job is None:
        return
    job.error = error
    if final or job.attempts >= MAX_ATTEMPTS:
        job.status, job.finished_at = "failed", utcnow()
    else:
        job.status = "queued"
    session.flush()


def requeue_stale(session: Session, started_before: datetime) -> int:
    """After a crash: jobs still 'running' that started before the cut-off go back to the queue."""
    stmt = (
        update(JobRecord)
        .where(JobRecord.status == "running", JobRecord.started_at < started_before)
        .values(status="queued")
    )
    result: CursorResult[Any] = session.execute(stmt)  # type: ignore[assignment]
    session.expire_all()
    return result.rowcount


def add_log(session: Session, job_id: uuid.UUID, agent: str, kind: str, message: str) -> None:
    # Only the job's own runner writes its log, so counting the lines so far gives the next number safely.
    count = session.scalar(select(func.count()).select_from(JobLogRecord).where(JobLogRecord.job_id == job_id))
    session.add(JobLogRecord(job_id=job_id, agent=agent, kind=kind, message=message, seq=(count or 0) + 1))
    session.flush()


def logs_for(session: Session, job_id: uuid.UUID) -> list[JobLogLine]:
    stmt = select(JobLogRecord).where(JobLogRecord.job_id == job_id).order_by(JobLogRecord.created_at, JobLogRecord.seq)
    return [JobLogLine.model_validate(r) for r in session.scalars(stmt)]


# ---------------------------------------------------------------- delete my data (F16)


def jobs_about(session: Session, subjects: list[str]) -> list[Job]:
    if not subjects:
        return []
    return [Job.model_validate(r) for r in session.scalars(select(JobRecord).where(JobRecord.subject.in_(subjects)))]


def forget(session: Session, job_ids: list[uuid.UUID]) -> None:
    """Keeps only a job's bookkeeping (kind, status, times; its model calls' costs stay countable): its inputs,
    findings, error and agent log are about the learner's material, so they go. A job not yet done is failed, never
    to run."""
    if not job_ids:
        return
    session.execute(delete(JobLogRecord).where(JobLogRecord.job_id.in_(job_ids)))
    session.execute(update(JobRecord).where(JobRecord.id.in_(job_ids)).values(payload={}, result=None, error=None))
    unfinished = JobRecord.id.in_(job_ids) & JobRecord.status.in_(("queued", "running"))
    session.execute(update(JobRecord).where(unfinished).values(status="failed", error="Deleted by the learner"))
    session.expire_all()
