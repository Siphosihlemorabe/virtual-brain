"""F3: the worker transcribes a capture into timestamped lines, adds them as a segment for the agents, and deletes
the audio, including when transcription fails (after its last try)."""

import uuid
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.capture.transcribe import transcribe_capture_handler
from vb.capture.transcriber import FakeTranscriber
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import run_job
from vb.courses import repository as courses
from vb.courses.transcripts import Cue

LINES = [Cue(0.0, 4.0, "Amazon EC2 gives you virtual servers."), Cue(4.0, 9.0, "You choose an instance type.")]


def queued_capture(session: Session, tmp_path: Path, start_s: float = 300.0) -> tuple[uuid.UUID, uuid.UUID, Path]:
    learner = create_learner(session)
    course = courses.create_course(session, learner.id, "AWS", None, None)
    lecture = courses.create_lecture(session, course.id, "Live", "capture", [])
    audio = tmp_path / f"{uuid.uuid4()}.webm"
    audio.write_bytes(b"audio")
    job = jobs.enqueue(
        session,
        "transcribe_capture",
        {"lecture_id": str(lecture.id), "path": str(audio), "start_s": start_s},
        subject=f"capture:{lecture.id}",
    )
    return lecture.id, job.id, audio


def run(session: Session, job_id: uuid.UUID, transcriber: FakeTranscriber) -> None:
    run_job(session, job_id, {"transcribe_capture": transcribe_capture_handler(transcriber)})


def test_f3_lines_become_a_segment_at_the_right_time_and_the_audio_is_deleted(session: Session, tmp_path: Path) -> None:
    lecture_id, job_id, audio = queued_capture(session, tmp_path, start_s=300.0)
    run(session, job_id, FakeTranscriber(LINES))

    [segment] = courses.segments_for(session, lecture_id)
    assert [(line.start, line.end, line.text) for line in segment.lines] == [
        (300.0, 304.0, "Amazon EC2 gives you virtual servers."),  # times are from the lecture's start
        (304.0, 309.0, "You choose an instance type."),
    ]
    assert not audio.exists()  # the audio is never kept
    done = jobs.get_job(session, job_id)
    assert done is not None and done.status == "done"


def test_f3_the_new_segment_goes_to_the_agents(session: Session, tmp_path: Path) -> None:
    lecture_id, job_id, _ = queued_capture(session, tmp_path)
    run(session, job_id, FakeTranscriber(LINES))
    [segment] = courses.segments_for(session, lecture_id)
    follow_up = jobs.job_for_subject(session, f"segment:{segment.id}")
    assert follow_up is not None and follow_up.kind == "process_segment"


def test_f3_a_failed_try_keeps_the_audio_for_the_next_try(session: Session, tmp_path: Path) -> None:
    _, job_id, audio = queued_capture(session, tmp_path)
    run(session, job_id, FakeTranscriber(error="the model could not be loaded"))
    job = jobs.get_job(session, job_id)
    assert job is not None and job.status == "queued"  # it will be tried again
    assert audio.exists()


def test_f3_after_the_last_try_the_audio_is_deleted_and_the_error_is_clear(session: Session, tmp_path: Path) -> None:
    _, job_id, audio = queued_capture(session, tmp_path)
    for _ in range(jobs.MAX_ATTEMPTS):
        run(session, job_id, FakeTranscriber(error="the model could not be loaded"))
    job = jobs.get_job(session, job_id)
    assert job is not None and job.status == "failed"
    assert job.error is not None and "the model could not be loaded" in job.error
    assert not audio.exists()  # deleted even though transcription failed


def test_f3_silence_adds_no_segment_and_still_deletes_the_audio(session: Session, tmp_path: Path) -> None:
    lecture_id, job_id, audio = queued_capture(session, tmp_path)
    run(session, job_id, FakeTranscriber([]))
    assert courses.segments_for(session, lecture_id) == [] and not audio.exists()


@pytest.mark.parametrize("position", [0, 1])
def test_f3_segments_are_numbered_in_the_order_they_arrive(session: Session, tmp_path: Path, position: int) -> None:
    lecture_id, first_job, _ = queued_capture(session, tmp_path, start_s=0.0)
    run(session, first_job, FakeTranscriber(LINES))
    audio = tmp_path / "second.webm"
    audio.write_bytes(b"audio")
    second = jobs.enqueue(
        session, "transcribe_capture", {"lecture_id": str(lecture_id), "path": str(audio), "start_s": 300.0}
    )
    run(session, second.id, FakeTranscriber(LINES))
    assert [s.position for s in courses.segments_for(session, lecture_id)][position] == position


def test_f3_the_capture_records_whether_speech_was_heard(session: Session, tmp_path: Path) -> None:
    # Found in the first real test (19 Dec): a 3.6 s capture had no speech, and nothing told the learner.
    _, quiet_job, _ = queued_capture(session, tmp_path)
    run(session, quiet_job, FakeTranscriber([]))
    quiet = jobs.get_job(session, quiet_job)
    assert quiet is not None and quiet.result == {"speech_found": False}

    lecture_id, spoken_job, _ = queued_capture(session, tmp_path)
    run(session, spoken_job, FakeTranscriber(LINES))
    spoken = jobs.get_job(session, spoken_job)
    [segment] = courses.segments_for(session, lecture_id)
    assert spoken is not None and spoken.result == {"speech_found": True, "segment_id": str(segment.id)}
