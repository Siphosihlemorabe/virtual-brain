"""F28 through the API: the learner is asked where a lecture that doesn't fit belongs (only once asking is switched
on), answers once, and can label lectures to measure the judge's false alarms."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.core.config import Settings
from vb.courses import repository as courses
from vb.courses.transcripts import Cue

ASKED = {"score": 0.1, "reason": "This is about Python, not AWS.", "status": "asked"}


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


@pytest.fixture
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("vb.courses.api.get_settings", lambda: Settings(course_fit_questions=True))


def lecture(session: Session, learner_id: uuid.UUID, fit: dict[str, Any] | None = ASKED) -> tuple[uuid.UUID, uuid.UUID]:
    """An AWS course with one captured lecture, judged as given; returns (course_id, lecture_id)."""
    course = courses.create_course(session, learner_id, "AWS", None, None)
    found = courses.create_lecture(session, course.id, "Live", "capture", [[Cue(0, 5, "A list holds items.")]])
    courses.set_lecture_fit(session, found.id, fit)
    return course.id, found.id


def test_f28_nothing_is_asked_while_asking_is_switched_off(client: TestClient, session: Session, me: uuid.UUID) -> None:
    _, lecture_id = lecture(session, me)
    body = client.get(f"/v1/lectures/{lecture_id}/fit").json()
    assert (body["status"], body["ask_learner"]) == ("asked", False)


@pytest.mark.usefixtures("switched_on")
def test_f28_the_learner_is_asked_with_the_reason_and_their_other_courses(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    _, lecture_id = lecture(session, me)
    python = courses.create_course(session, me, "Python", None, None)
    body = client.get(f"/v1/lectures/{lecture_id}/fit").json()
    assert body["ask_learner"] is True and body["reason"] == ASKED["reason"]
    assert body["course_name"] == "AWS" and body["other_courses"] == [{"id": str(python.id), "name": "Python"}]


@pytest.mark.usefixtures("switched_on")
def test_f28_keep_it_here_is_remembered(client: TestClient, session: Session, me: uuid.UUID) -> None:
    course_id, lecture_id = lecture(session, me)
    response = client.post(f"/v1/lectures/{lecture_id}/fit-answer", json={"choice": "keep"})
    assert response.status_code == 200 and response.json()["course_id"] == str(course_id)
    assert client.get(f"/v1/lectures/{lecture_id}/fit").json()["ask_learner"] is False  # asked once
    assert client.post(f"/v1/lectures/{lecture_id}/fit-answer", json={"choice": "keep"}).status_code == 409


@pytest.mark.usefixtures("switched_on")
def test_f28_move_it_to_another_course(client: TestClient, session: Session, me: uuid.UUID) -> None:
    _, lecture_id = lecture(session, me)
    python = courses.create_course(session, me, "Python", None, None)
    body = {"choice": "move", "course_id": str(python.id)}
    assert client.post(f"/v1/lectures/{lecture_id}/fit-answer", json=body).json()["course_id"] == str(python.id)
    assert courses.lecture_course_id(session, lecture_id) == python.id


@pytest.mark.usefixtures("switched_on")
def test_f28_move_it_to_a_new_course(client: TestClient, session: Session, me: uuid.UUID) -> None:
    _, lecture_id = lecture(session, me)
    body = {"choice": "new_course", "new_course_name": "Python"}
    moved = client.post(f"/v1/lectures/{lecture_id}/fit-answer", json=body).json()
    assert [c["name"] for c in client.get("/v1/courses").json()] == ["AWS", "Python"]
    assert courses.lecture_course_id(session, lecture_id) == uuid.UUID(moved["course_id"])


@pytest.mark.usefixtures("switched_on")
def test_f28_a_lecture_cant_move_to_someone_elses_course(client: TestClient, session: Session, me: uuid.UUID) -> None:
    _, lecture_id = lecture(session, me)
    theirs = courses.create_course(session, create_learner(session).id, "Theirs", None, None)
    body = {"choice": "move", "course_id": str(theirs.id)}
    assert client.post(f"/v1/lectures/{lecture_id}/fit-answer", json=body).status_code == 404
    _, their_lecture = lecture(session, create_learner(session).id)
    assert client.get(f"/v1/lectures/{their_lecture}/fit").status_code == 404


def test_f28_the_judges_false_alarms_are_measured_against_hand_labels(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    # (what the judge said, what the learner says)
    for judged, really in [("asked", "fits"), ("asked", "different"), ("fits", "fits"), ("fits", "different")]:
        _, lecture_id = lecture(session, me, {**ASKED, "status": judged})
        assert client.put(f"/v1/lectures/{lecture_id}/fit-label", json={"really": really}).status_code == 200
    _, unjudged = lecture(session, me, None)
    client.put(f"/v1/lectures/{unjudged}/fit-label", json={"really": "fits"})

    body = client.get("/v1/quality/course-fit").json()
    assert (body["labelled"], body["compared"], body["agreed"]) == (5, 4, 2)
    assert (body["false_alarms"], body["missed"], body["measured"]) == (1, 1, False)  # needs 20 (spec F28)
