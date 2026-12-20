"""F30 through the API: a study session groups the lectures recorded in it, one per tab, each in a course (where F28
applies); the capture notice says several tabs can be recorded, each only when chosen, with a new version."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.courses import repository as courses


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


def test_f30_a_study_session_groups_a_lecture_per_tab(client: TestClient, session: Session, me: uuid.UUID) -> None:
    aws = courses.create_course(session, me, "AWS", None, None)
    python = courses.create_course(session, me, "Python", None, None)
    study = client.post("/v1/study-sessions")
    assert study.status_code == 201
    study_id = study.json()["id"]
    video = client.post(
        f"/v1/courses/{aws.id}/lectures", json={"title": "Live: tab 1", "study_session_id": study_id}
    ).json()
    docs = client.post(
        f"/v1/courses/{python.id}/lectures", json={"title": "Live: tab 2", "study_session_id": study_id}
    ).json()

    body = client.get(f"/v1/study-sessions/{study_id}").json()
    assert [(lec["id"], lec["course_name"]) for lec in body["lectures"]] == [
        (video["id"], "AWS"),
        (docs["id"], "Python"),
    ]
    assert video["study_session_id"] == study_id


def test_f30_a_lecture_without_a_session_still_works(client: TestClient, session: Session, me: uuid.UUID) -> None:
    course = courses.create_course(session, me, "AWS", None, None)
    lecture = client.post(f"/v1/courses/{course.id}/lectures", json={"title": "Live"}).json()
    assert lecture["study_session_id"] is None


def test_f30_someone_elses_session_cant_be_used_or_seen(client: TestClient, session: Session, me: uuid.UUID) -> None:
    from vb.capture import repository as capture

    course = courses.create_course(session, me, "AWS", None, None)
    theirs = capture.start_study_session(session, create_learner(session).id)
    body = {"title": "Live", "study_session_id": str(theirs.id)}
    assert client.post(f"/v1/courses/{course.id}/lectures", json=body).status_code == 404
    assert client.get(f"/v1/study-sessions/{theirs.id}").status_code == 404


def test_f30_the_notice_says_several_tabs_can_be_recorded_each_when_chosen(client: TestClient) -> None:
    body = client.get("/v1/consent").json()
    text = body["notice"].lower()
    assert "several tabs" in text and "only when you choose it" in text
    assert body["notice_version"] not in ("capture-2026-11", "capture-2026-12")  # a new version: accept it again
