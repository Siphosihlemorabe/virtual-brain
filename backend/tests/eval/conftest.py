"""Fixtures for the evaluation tests: a job to log to, as in tests/agents."""

import pytest
from sqlalchemy.orm import Session

from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import JobContext


@pytest.fixture
def ctx(session: Session) -> JobContext:
    job = jobs.enqueue(session, "evaluate_reviewer", {})
    return JobContext(
        session=session, job_id=job.id, log=lambda agent, kind, msg: jobs.add_log(session, job.id, agent, kind, msg)
    )
