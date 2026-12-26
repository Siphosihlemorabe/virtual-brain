"""F16 through the API: one action deletes everything about me (transcripts, questions, answers, the Brain, notes,
screenshots and their images, course quizzes, study sessions, consent, and audio still waiting to be transcribed),
says what was deleted, and leaves other learners alone. Jobs keep only their bookkeeping (database.md §5)."""

import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from vb.accounts.consent import NOTICE_VERSION
from vb.accounts.models import ConsentRecord, LearnerRecord
from vb.accounts.repository import create_learner
from vb.capture import repository as capture
from vb.capture.images import FolderImageStore
from vb.capture.models import CourseQuizRecord, ScreenshotRecord, StudySessionRecord
from vb.core.db import utcnow
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.courses.models import ConceptRecord, CourseRecord, LectureRecord, PrerequisiteRecord, SegmentRecord
from vb.courses.transcripts import Cue
from vb.learning import repository as learning
from vb.learning.brain import rebuild_concept
from vb.learning.models import ConceptStateRecord, ConfusionRecord
from vb.notes import repository as notes
from vb.notes.models import NoteRecord
from vb.quiz import repository as quiz
from vb.quiz.models import (
    AttemptExclusionRecord,
    AttemptRecord,
    CourseQuizAnswerRecord,
    ItemRecord,
    ItemReportRecord,
)


@pytest.fixture
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FolderImageStore:
    folder_store = FolderImageStore(tmp_path / "images")
    monkeypatch.setattr("vb.privacy.service.image_store", lambda: folder_store)
    return folder_store


@pytest.fixture
def audio_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "captures"
    folder.mkdir()
    monkeypatch.setattr("vb.privacy.service.capture_dir", lambda: folder)
    return folder


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


class Studied:
    """Everything one learner can have: a course with a lecture, its concepts, questions and answers, a dispute, the
    Brain, a screenshot and a course quiz, a note, a study session, consent, and the jobs that made them."""

    def __init__(self, session: Session, learner_id: uuid.UUID, store: FolderImageStore, audio_dir: Path) -> None:
        self.learner = learner_id
        self.course = courses.create_course(session, learner_id, "AWS", None, None).id
        lecture = courses.create_lecture(
            session, self.course, "EC2", "capture", [[Cue(0, 5, "EC2 runs servers.")], [Cue(5, 9, "S3 keeps files.")]]
        )
        self.lecture = lecture.id
        segments = courses.segments_for(session, lecture.id)
        ec2 = courses.find_or_create_concept(session, self.course, "EC2", "Servers.", segments[0].id)[0].id
        s3 = courses.find_or_create_concept(session, self.course, "S3", "Storage.", segments[1].id)[0].id
        courses.propose_prerequisite(session, s3, ec2)
        item = quiz.create_item(
            session, concept_id=ec2, segment_id=segments[0].id, question="What runs servers?",
            options=["EC2", "S3", "IAM", "VPC"], key_index=0, cited_start_s=0, cited_end_s=5,
            cited_quote="EC2 runs servers.", distractor_concepts=[None, s3, None, None], status="live",
            review_log=[], prompt_version="tutor.v3", model="fake",
        )  # fmt: skip
        quiz.record_attempt(
            session, learner_id=learner_id, item_id=item.id, chosen_index=1, correct=False, confidence=0.9,
            seconds_taken=4.0, answered_at=utcnow() - timedelta(days=1),
        )  # fmt: skip
        rebuild_concept(session, learner_id, ec2, now=utcnow())  # before the dispute, which takes the answer out
        report = quiz.create_report(session, item.id, learner_id, "The answer is wrong")
        quiz.exclude_attempts(session, learner_id, item.id, "ai_wrong", report.id)
        learning.replace_confusions(session, learner_id, ec2, {s3: []})

        self.image_key = store.put(b"RIFF....WEBP", "image/webp")
        shot = capture.add_screenshot(session, lecture.id, 3.0, "auto", "image/webp", self.image_key)
        course_quiz = capture.add_course_quiz(session, shot.id, lecture.id, "Which runs servers?", ["EC2", "S3"], [ec2])
        quiz.record_course_quiz_answer(session, learner_id, course_quiz.id, "right_first_try", [ec2])
        self.note = notes.add_note(session, learner_id, self.course, "EC2 = servers.", lecture.id, 3.0).id
        capture.start_study_session(session, learner_id)

        self.segment_job = jobs.enqueue(
            session, "process_segment", {"segment_id": str(segments[0].id)}, subject=f"segment:{segments[0].id}"
        )
        jobs.add_log(session, self.segment_job.id, "Tutor", "info", "Wrote a question about EC2")
        self.audio = audio_dir / f"{uuid.uuid4()}.webm"
        self.audio.write_bytes(b"audio")
        self.capture_job = jobs.enqueue(
            session,
            "transcribe_capture",
            {"lecture_id": str(lecture.id), "path": str(self.audio), "start_s": 0},
            subject=f"capture:{lecture.id}",
        )
        session.flush()


def rows(session: Session, model: Any, **where: Any) -> int:
    query = select(func.count()).select_from(model)
    for column, value in where.items():
        query = query.where(getattr(model, column) == value)
    return session.scalar(query) or 0


def test_f16_one_action_deletes_everything_about_me(
    client: TestClient, session: Session, me: uuid.UUID, store: FolderImageStore, audio_dir: Path
) -> None:
    client.post("/v1/consent", json={"notice_version": NOTICE_VERSION})
    mine = Studied(session, me, store, audio_dir)

    response = client.delete("/v1/me")

    assert response.status_code == 200
    for model in (CourseRecord, NoteRecord, StudySessionRecord, AttemptRecord, ConceptStateRecord, ConfusionRecord,
                  ItemReportRecord, CourseQuizAnswerRecord, ConsentRecord):  # fmt: skip
        assert rows(session, model, learner_id=me) == 0, model.__tablename__
    assert rows(session, LectureRecord, course_id=mine.course) == 0
    assert rows(session, SegmentRecord, lecture_id=mine.lecture) == 0
    assert rows(session, ConceptRecord, course_id=mine.course) == 0
    assert rows(session, ScreenshotRecord, lecture_id=mine.lecture) == 0
    assert rows(session, CourseQuizRecord, lecture_id=mine.lecture) == 0
    assert rows(session, LearnerRecord, id=me) == 0
    assert list(store.root.iterdir()) == []  # the picture itself, not only its row
    assert not mine.audio.exists()  # audio that was still waiting to be transcribed


def test_f16_it_says_what_was_deleted(
    client: TestClient, session: Session, me: uuid.UUID, store: FolderImageStore, audio_dir: Path
) -> None:
    Studied(session, me, store, audio_dir)

    deleted = client.delete("/v1/me").json()["deleted"]

    assert deleted["course"] == 1 and deleted["lecture"] == 1 and deleted["segment"] == 2
    assert deleted["concept"] == 2 and deleted["prerequisite"] == 1 and deleted["item"] == 1
    assert deleted["attempt"] == 1 and deleted["attempt_exclusion"] == 1 and deleted["item_report"] == 1
    assert deleted["concept_state"] >= 1 and deleted["confusion"] == 1
    assert deleted["screenshot"] == 1 and deleted["course_quiz"] == 1 and deleted["course_quiz_answer"] == 1
    assert deleted["note"] == 1 and deleted["study_session"] == 1 and deleted["learner"] == 1


def test_f16_jobs_keep_their_bookkeeping_but_no_content(
    client: TestClient, session: Session, me: uuid.UUID, store: FolderImageStore, audio_dir: Path
) -> None:
    mine = Studied(session, me, store, audio_dir)

    client.delete("/v1/me")

    done = jobs.get_job(session, mine.segment_job.id)
    waiting = jobs.get_job(session, mine.capture_job.id)
    assert done is not None and done.payload == {} and done.result is None
    assert jobs.logs_for(session, mine.segment_job.id) == []  # the agent log said what the lecture was about
    assert waiting is not None and waiting.status == "failed"  # never picked up again: its audio is gone


def test_f16_other_learners_keep_everything(
    client: TestClient, session: Session, me: uuid.UUID, store: FolderImageStore, audio_dir: Path
) -> None:
    other = create_learner(session).id
    theirs = Studied(session, other, store, audio_dir)
    Studied(session, me, store, audio_dir)

    client.delete("/v1/me")

    assert rows(session, CourseRecord, learner_id=other) == 1
    assert rows(session, AttemptRecord, learner_id=other) == 1
    assert rows(session, ItemRecord) == 1  # theirs
    assert rows(session, NoteRecord, learner_id=other) == 1
    assert rows(session, AttemptExclusionRecord) == 1
    assert rows(session, PrerequisiteRecord) == 1
    assert store.get(theirs.image_key) == b"RIFF....WEBP"
    assert theirs.audio.exists()
    job = jobs.get_job(session, theirs.segment_job.id)
    assert job is not None and job.payload != {}


def test_f16_deleting_again_or_with_nothing_stored_is_fine(
    client: TestClient, session: Session, me: uuid.UUID, store: FolderImageStore, audio_dir: Path
) -> None:
    assert client.delete("/v1/me").status_code == 200
    again = client.delete("/v1/me")
    assert again.status_code == 200
    assert {table: n for table, n in again.json()["deleted"].items() if n} == {"learner": 1}  # only the fresh login
    assert client.get("/v1/courses").json() == []
