"""What the web app shows while and after the agents work on a lecture: per-segment progress, concepts, retries.

Read-only views built from the jobs, courses and quiz repositories. Never returns question text, options or keys.
"""

import uuid

from sqlalchemy.orm import Session

from vb.agents.schemas import LectureConcept, LogLine, SegmentProgress
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.courses.schemas import Segment
from vb.quiz.repository import items_for_segment, live_counts_by_concept


def subject_for(segment_id: uuid.UUID) -> str:
    return f"segment:{segment_id}"


def lecture_progress(session: Session, lecture_id: uuid.UUID) -> list[SegmentProgress]:
    return [segment_progress(session, segment) for segment in courses.segments_for(session, lecture_id)]


def segment_progress(session: Session, segment: Segment) -> SegmentProgress:
    job = jobs.job_for_subject(session, subject_for(segment.id))
    statuses = [item.status for item in items_for_segment(session, segment.id)]
    return SegmentProgress(
        segment_id=segment.id,
        position=segment.position,
        status=job.status if job else "not queued",
        attempts=job.attempts if job else 0,
        error=job.error if job and job.status == "failed" else None,
        live=statuses.count("live"),
        dropped=statuses.count("dropped"),
        log=[LogLine(agent=line.agent, kind=line.kind, message=line.message) for line in jobs.logs_for(session, job.id)]
        if job
        else [],
    )


def retry_segment(session: Session, segment: Segment) -> SegmentProgress | None:
    """Queue a failed segment again. None if its job hadn't failed (nothing to retry)."""
    job = jobs.job_for_subject(session, subject_for(segment.id))
    if job is None or not jobs.retry_failed(session, job.id):
        return None
    return segment_progress(session, segment)


def lecture_concepts(session: Session, course_id: uuid.UUID, lecture_id: uuid.UUID) -> list[LectureConcept]:
    """Concepts first taught in this lecture. Concepts it reuses from earlier lectures are listed there."""
    segment_ids = {s.id for s in courses.segments_for(session, lecture_id)}
    all_concepts = courses.concepts_for(session, course_id)
    names = {c.id: c.name for c in all_concepts}
    here = [c for c in all_concepts if c.first_segment_id in segment_ids]
    codes = {t.id: t.code for t in courses.task_statements_for_course(session, course_id)}
    live = live_counts_by_concept(session, [c.id for c in here])
    links = courses.prerequisites_for(session, course_id)
    return [
        LectureConcept(
            id=c.id,
            name=c.name,
            summary=c.summary,
            task_statement=codes.get(c.task_statement_id) if c.task_statement_id else None,
            live_questions=live.get(c.id, 0),
            requires=[names[link.requires_id] for link in links if link.concept_id == c.id],
        )
        for c in here
    ]
