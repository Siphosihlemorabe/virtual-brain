"""Fixtures for the agent tests: a course on the CLF-C02 outline, a short lecture segment, and a job to log to."""

from collections.abc import Callable

import pytest
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import JobContext
from vb.courses import skeletons
from vb.courses.repository import create_course, create_lecture, ensure_exam_skeleton, segments_for, skeleton_id_for
from vb.courses.schemas import Course, Segment
from vb.courses.transcripts import Cue

# A short segment, in our own words (no course content). Quotes in the tests are taken from these lines.
TRANSCRIPT = [
    Cue(0.0, 5.0, "Welcome back. Today we look at the shared responsibility model."),
    Cue(5.0, 10.0, "AWS is responsible for security of the cloud:"),
    Cue(10.0, 15.0, "the hardware, the network and the facilities that run it."),
    Cue(15.0, 20.0, "You are responsible for security in the cloud, such as your data and who can access it."),
    Cue(20.0, 26.0, "So patching the guest operating system on an EC2 instance is your job, not the job of AWS."),
]

NewSegment = Callable[..., tuple[Course, Segment]]


@pytest.fixture
def new_segment(session: Session) -> NewSegment:
    """Make a course (on CLF-C02 unless exam_code=None) with a one-segment lecture; returns (course, segment)."""

    def make(exam_code: str | None = "CLF-C02", transcript: list[Cue] = TRANSCRIPT) -> tuple[Course, Segment]:
        for data in skeletons.load_all():
            ensure_exam_skeleton(session, data)
        skeleton_id = skeleton_id_for(session, exam_code) if exam_code else None
        learner = create_learner(session)
        course = create_course(session, learner.id, "AWS Cloud Practitioner", "DataCamp", skeleton_id)
        lecture = create_lecture(session, course.id, "Shared responsibility", "vtt", [transcript])
        [segment] = segments_for(session, lecture.id)
        return course, segment

    return make


@pytest.fixture
def ctx(session: Session) -> JobContext:
    """A job context like the runner's, but its log only flushes (the test's transaction is rolled back)."""
    job = jobs.enqueue(session, "process_segment", {})

    def log(agent: str, kind: str, message: str) -> None:
        jobs.add_log(session, job.id, agent, kind, message)

    return JobContext(session=session, job_id=job.id, log=log)


def log_lines(session: Session, ctx: JobContext) -> list[tuple[str, str, str]]:
    return [(line.agent, line.kind, line.message) for line in jobs.logs_for(session, ctx.job_id)]


@pytest.fixture
def read_log(session: Session) -> Callable[[JobContext], list[tuple[str, str, str]]]:
    """The job's log as (agent, kind, message) lines."""
    return lambda ctx: log_lines(session, ctx)
