"""F26: a learner never waits for questions because slides are being read. Transcription and question writing run
before screenshot reading; within each group, oldest first."""

from sqlalchemy.orm import Session

from vb.core.jobs import repository as jobs


def test_f26_screenshot_reading_waits_for_transcription_and_questions(session: Session) -> None:
    first_slide = jobs.enqueue(session, "read_screenshot", {"n": 1})
    second_slide = jobs.enqueue(session, "read_screenshot", {"n": 2})
    audio = jobs.enqueue(session, "transcribe_capture", {})
    questions = jobs.enqueue(session, "process_segment", {})

    order = []
    while (job_id := jobs.next_queued_id(session)) is not None:
        order.append(job_id)
        jobs.claim(session, job_id)
    assert order == [audio.id, questions.id, first_slide.id, second_slide.id]
