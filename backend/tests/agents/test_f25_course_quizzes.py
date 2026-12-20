"""F25: each screenshot is labelled (video, quiz, coding exercise, other); a quiz's question and options are written
out, checked against the screenshot alone (what isn't there is dropped), and linked to the course's concepts."""

import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from vb.agents.schemas import QuizCheckReply, QuizConceptsReply, ScreenReading
from vb.agents.screen_reader import read_screenshot_handler
from vb.capture import repository as screenshots
from vb.capture.images import FolderImageStore
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import run_job
from vb.courses.repository import find_or_create_concept
from vb.courses.schemas import Course, Segment
from vb.llm.fake import FakeProvider

NewSegment = Callable[..., tuple[Course, Segment]]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
QUESTION = "Which service stores objects in buckets?"


@pytest.fixture(autouse=True)
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FolderImageStore:
    folder_store = FolderImageStore(tmp_path)
    monkeypatch.setattr("vb.agents.screen_reader.image_store", lambda: folder_store)
    return folder_store


def screenshot(session: Session, store: FolderImageStore, new_segment: NewSegment) -> tuple[Course, uuid.UUID]:
    course, segment = new_segment()
    shot = screenshots.add_screenshot(
        session, segment.lecture_id, 20.0, "auto", "image/png", store.put(PNG, "image/png")
    )
    return course, shot.id


def run(session: Session, screenshot_id: uuid.UUID, provider: FakeProvider) -> None:
    job = jobs.enqueue(session, "read_screenshot", {"screenshot_id": str(screenshot_id)})
    run_job(session, job.id, {"read_screenshot": read_screenshot_handler(provider)})
    done = jobs.get_job(session, job.id)
    assert done is not None and done.status == "done", done and done.error


def reading(kind: str, question: str | None = None, options: list[str] | None = None) -> str:
    return ScreenReading(kind=kind, question=question, options=options or []).model_dump_json()


def test_f25_every_screenshot_is_labelled_and_the_label_is_kept(
    session: Session, store: FolderImageStore, new_segment: NewSegment
) -> None:
    _, shot_id = screenshot(session, store, new_segment)
    provider = FakeProvider({ScreenReading: reading("video")})
    run(session, shot_id, provider)
    assert screenshots.reading_for(session, shot_id) == ("video", None)  # a label, no quiz
    assert provider.images == [["Screenshot (at 0:20)"]]


def test_f25_a_quiz_is_written_out_checked_against_the_screenshot_and_linked_to_concepts(
    session: Session, store: FolderImageStore, new_segment: NewSegment
) -> None:
    course, shot_id = screenshot(session, store, new_segment)
    segment_id = new_segment_id(session, shot_id)
    s3, _ = find_or_create_concept(session, course.id, "Amazon S3", "Object storage.", segment_id)
    provider = FakeProvider(
        {
            ScreenReading: reading("quiz", QUESTION, ["Amazon S3", "Amazon EC2", "Amazon RDS", "AWS Lambda"]),
            QuizCheckReply: QuizCheckReply(
                question_visible=True, options_visible=[True, True, False, True]
            ).model_dump_json(),
            QuizConceptsReply: QuizConceptsReply(
                concepts=["Amazon S3", "Something the course never taught"]
            ).model_dump_json(),
        }
    )
    run(session, shot_id, provider)

    kind, quiz = screenshots.reading_for(session, shot_id)
    assert kind == "quiz" and quiz is not None
    assert quiz.question == QUESTION
    assert quiz.options == ["Amazon S3", "Amazon EC2", "AWS Lambda"]  # "Amazon RDS" wasn't on the screenshot
    assert quiz.concept_ids == [s3.id]  # only concepts the course has
    reader, checker, linker = provider.images
    assert reader == checker == ["Screenshot (at 0:20)"]  # the check sees the screenshot, alone
    assert linker == []  # linking works on the written-out text
    assert "Amazon RDS" in provider.calls[1][1]  # the checker is asked about every option


def test_f25_a_quiz_question_that_is_not_on_the_screenshot_is_dropped(
    session: Session, store: FolderImageStore, new_segment: NewSegment
) -> None:
    _, shot_id = screenshot(session, store, new_segment)
    provider = FakeProvider(
        {
            ScreenReading: reading("quiz", QUESTION, ["Amazon S3", "Amazon EC2"]),
            QuizCheckReply: QuizCheckReply(question_visible=False, options_visible=[True, True]).model_dump_json(),
        }
    )
    run(session, shot_id, provider)
    assert screenshots.reading_for(session, shot_id) == ("quiz", None)  # labelled a quiz, but nothing kept


def test_f25_a_quiz_matching_no_concept_is_kept_as_content_only(
    session: Session, store: FolderImageStore, new_segment: NewSegment
) -> None:
    _, shot_id = screenshot(session, store, new_segment)
    provider = FakeProvider(
        {
            ScreenReading: reading("quiz", QUESTION, ["Amazon S3", "Amazon EC2"]),
            QuizCheckReply: QuizCheckReply(question_visible=True, options_visible=[True, True]).model_dump_json(),
            QuizConceptsReply: QuizConceptsReply(concepts=[]).model_dump_json(),
        }
    )
    run(session, shot_id, provider)
    _, quiz = screenshots.reading_for(session, shot_id)
    assert quiz is not None and quiz.concept_ids == []


def new_segment_id(session: Session, screenshot_id: uuid.UUID) -> uuid.UUID:
    from vb.courses.repository import segments_for

    found = screenshots.get_screenshot(session, screenshot_id)
    assert found is not None
    return segments_for(session, found[0].lecture_id)[0].id


def test_f29_the_screen_reader_also_keeps_the_slides_text_for_search(
    session: Session, store: FolderImageStore, new_segment: NewSegment
) -> None:
    _, shot_id = screenshot(session, store, new_segment)
    reply = ScreenReading(kind="video", question=None, options=[], text="S3 storage classes: Standard, Glacier")
    run(session, shot_id, FakeProvider({ScreenReading: reply.model_dump_json()}))
    found = screenshots.get_screenshot(session, shot_id)
    assert found is not None and found[0].text == "S3 storage classes: Standard, Glacier"
