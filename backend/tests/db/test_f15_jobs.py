"""F15: every job writes its log to the database, and a restart mid-job loses nothing."""

from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from vb.core.db import utcnow
from vb.core.jobs import repository
from vb.core.jobs.runner import Handler, JobContext, run_job, run_pending


def echo(payload: dict[str, Any], ctx: JobContext) -> None:
    ctx.log("Planner", "info", f"got {payload['word']}")


def broken(payload: dict[str, Any], ctx: JobContext) -> None:
    ctx.log("Tutor", "info", "starting")
    raise ValueError("model reply was not JSON")


HANDLERS: dict[str, Handler] = {"echo": echo, "broken": broken}


def test_f15_job_runs_and_its_log_is_stored(session: Session) -> None:
    job = repository.enqueue(session, "echo", {"word": "hello"})
    assert run_pending(session, HANDLERS) == 1
    done = repository.get_job(session, job.id)
    assert done is not None and done.status == "done" and done.attempts == 1 and done.finished_at is not None
    assert [(line.agent, line.message) for line in repository.logs_for(session, job.id)] == [("Planner", "got hello")]


def test_f15_a_failing_job_is_retried_then_marked_failed_with_its_error(session: Session) -> None:
    job = repository.enqueue(session, "broken", {})
    run_pending(session, HANDLERS)  # tries MAX_ATTEMPTS times, re-queued between tries
    failed = repository.get_job(session, job.id)
    assert failed is not None and failed.status == "failed"
    assert failed.attempts == repository.MAX_ATTEMPTS
    assert failed.error == "ValueError: model reply was not JSON"
    # The log written before the crash is kept, plus the error line.
    kinds = [line.kind for line in repository.logs_for(session, job.id)]
    assert kinds.count("error") == repository.MAX_ATTEMPTS and "info" in kinds


def test_f15_a_job_left_running_by_a_crash_is_recovered_and_finished(session: Session) -> None:
    job = repository.enqueue(session, "echo", {"word": "again"})
    assert repository.claim(session, job.id)  # a worker claimed it, then the process died
    session.commit()
    # Later, a new worker treats anything running since before "now + 1 minute" as crashed.
    assert repository.requeue_stale(session, started_before=utcnow() + timedelta(minutes=1)) == 1
    assert run_pending(session, HANDLERS) == 1
    recovered = repository.get_job(session, job.id)
    assert recovered is not None and recovered.status == "done" and recovered.attempts == 2


def test_only_one_runner_can_claim_a_job(session: Session) -> None:
    job = repository.enqueue(session, "echo", {"word": "x"})
    assert repository.claim(session, job.id) is True
    assert repository.claim(session, job.id) is False
    assert run_job(session, job.id, HANDLERS) is False  # already running: not claimed again


def test_unknown_job_kind_fails_with_a_clear_error(session: Session) -> None:
    job = repository.enqueue(session, "no_such_kind", {})
    run_pending(session, HANDLERS)
    result = repository.get_job(session, job.id)
    assert result is not None and result.status == "failed"
    assert result.error is not None and "no handler registered" in result.error


def test_f15_a_handler_gets_the_session_and_its_job_id(session: Session) -> None:
    seen: list[object] = []

    def inspect_context(payload: dict[str, Any], ctx: JobContext) -> None:
        seen.extend([ctx.session, ctx.job_id])

    job = repository.enqueue(session, "inspect", {})
    run_job(session, job.id, {"inspect": inspect_context})
    assert seen == [session, job.id]  # so agents can save their work and link each AI call to the job


def test_f15_log_lines_keep_their_order_even_within_one_clock_tick(session: Session) -> None:
    job = repository.enqueue(session, "demo", {})
    for n in range(30):  # far faster than the clock ticks on Windows, so many lines share a timestamp
        repository.add_log(session, job.id, "Reviewer", "info", f"line {n}")
    assert [line.message for line in repository.logs_for(session, job.id)] == [f"line {n}" for n in range(30)]


def test_f15_a_job_can_be_found_by_what_it_is_about(session: Session) -> None:
    job = repository.enqueue(session, "echo", {"word": "s3"}, subject="segment:abc")
    found = repository.job_for_subject(session, "segment:abc")
    assert found is not None and found.id == job.id and found.subject == "segment:abc"
    assert repository.job_for_subject(session, "segment:other") is None


def test_f15_only_a_failed_job_can_be_retried_and_it_gets_fresh_attempts(session: Session) -> None:
    job = repository.enqueue(session, "broken", {})
    assert repository.retry_failed(session, job.id) is False  # queued, not failed
    run_pending(session, HANDLERS)  # fails for good after 3 tries
    assert repository.retry_failed(session, job.id) is True
    again = repository.get_job(session, job.id)
    assert again is not None and (again.status, again.attempts, again.finished_at) == ("queued", 0, None)
    assert again.error is not None  # the last error is kept until a run succeeds


def test_f15_a_job_can_be_failed_for_good_without_more_tries(session: Session) -> None:
    job = repository.enqueue(session, "demo", {})
    repository.claim(session, job.id)
    repository.fail(session, job.id, "LLMError: timed out", final=True)  # e.g. a tool's one-off job
    failed = repository.get_job(session, job.id)
    assert failed is not None and (failed.status, failed.attempts) == ("failed", 1)
    assert repository.next_queued_id(session) != job.id  # nothing will pick it up again
