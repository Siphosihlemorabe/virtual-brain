"""F25 through the API: after a course quiz the learner says how it went; only a first try without a hint counts,
and only once course-quiz answers are switched on (after detection is measured)."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.capture import repository as capture
from vb.core.config import Settings
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.learning import repository as brain


def course_quiz(session: Session, learner_id: uuid.UUID, with_concept: bool = True) -> tuple[str, uuid.UUID]:
    """A course quiz on one of this learner's lectures; returns (course_quiz_id, concept_id)."""
    course = courses.create_course(session, learner_id, "AWS", None, None)
    lecture = courses.create_lecture(session, course.id, "Storage", "text", [[Cue(None, None, "S3 stores objects.")]])
    [segment] = courses.segments_for(session, lecture.id)
    s3, _ = courses.find_or_create_concept(session, course.id, "Amazon S3", "", segment.id)
    shot = capture.add_screenshot(session, lecture.id, 20.0, "auto", "image/png", "0" * 32 + ".png")
    quiz = capture.add_course_quiz(
        session, shot.id, lecture.id, "Which service stores objects?", ["S3", "EBS"], [s3.id] if with_concept else []
    )
    return str(quiz.id), s3.id


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


@pytest.fixture
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("vb.quiz.api.get_settings", lambda: Settings(course_quiz_attempts=True))


def answer(client: TestClient, quiz_id: str, outcome: str) -> Any:
    return client.post(f"/v1/course-quizzes/{quiz_id}/answers", json={"outcome": outcome})


def test_f25_nothing_counts_while_course_quiz_answers_are_switched_off(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    quiz_id, s3 = course_quiz(session, me)
    response = answer(client, quiz_id, "right_first_try")
    assert response.status_code == 409 and "switched off" in response.json()["detail"]
    assert brain.get_state(session, me, s3) is None


@pytest.mark.usefixtures("switched_on")
def test_f25_a_right_first_try_counts_for_its_concept(client: TestClient, session: Session, me: uuid.UUID) -> None:
    quiz_id, s3 = course_quiz(session, me)
    response = answer(client, quiz_id, "right_first_try")
    assert response.status_code == 201 and response.json() == {"counted": True, "concepts": 1}
    state = brain.get_state(session, me, s3)
    assert state is not None and state.p_mastery == pytest.approx(0.5573, abs=1e-4)


@pytest.mark.usefixtures("switched_on")
def test_f25_a_hint_retry_or_skip_is_remembered_but_counts_nothing(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    quiz_id, s3 = course_quiz(session, me)
    assert answer(client, quiz_id, "hint_retry_or_skip").json() == {"counted": False, "concepts": 0}
    assert brain.get_state(session, me, s3) is None
    assert answer(client, quiz_id, "right_first_try").status_code == 409  # one answer per quiz: no second chance


@pytest.mark.usefixtures("switched_on")
def test_f25_a_quiz_testing_no_concept_counts_nothing(client: TestClient, session: Session, me: uuid.UUID) -> None:
    quiz_id, _ = course_quiz(session, me, with_concept=False)
    assert answer(client, quiz_id, "right_first_try").json() == {"counted": False, "concepts": 0}


@pytest.mark.usefixtures("switched_on")
def test_f25_the_learner_is_asked_once(
    client: TestClient, session: Session, me: uuid.UUID, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("vb.capture.api.get_settings", lambda: Settings(course_quiz_attempts=True))
    quiz_id, _ = course_quiz(session, me)
    shot_id = capture.get_course_quiz(session, uuid.UUID(quiz_id)).screenshot_id  # type: ignore[union-attr]
    assert client.get(f"/v1/screenshots/{shot_id}/reading").json()["ask_learner"] is True
    answer(client, quiz_id, "wrong_first_try")
    assert client.get(f"/v1/screenshots/{shot_id}/reading").json()["ask_learner"] is False


@pytest.mark.usefixtures("switched_on")
def test_f25_another_learners_course_quiz_is_not_found(client: TestClient, session: Session) -> None:
    quiz_id, _ = course_quiz(session, create_learner(session).id)
    assert answer(client, quiz_id, "right_first_try").status_code == 404
    assert answer(client, str(uuid.uuid4()), "right_first_try").status_code == 404
