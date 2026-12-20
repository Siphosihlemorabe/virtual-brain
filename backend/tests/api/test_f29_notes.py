"""F29 through the API: the learner's own notes, on a lecture (optionally at a moment in it) or on a course, kept
until they delete them."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.courses import repository as courses
from vb.courses.transcripts import Cue


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


def course_with_lecture(session: Session, learner_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    course = courses.create_course(session, learner_id, "AWS", None, None)
    lecture = courses.create_lecture(session, course.id, "S3", "vtt", [[Cue(0, 5, "S3 stores objects.")]])
    return course.id, lecture.id


def write(client: TestClient, course_id: uuid.UUID, **note: Any) -> Any:
    return client.post(f"/v1/courses/{course_id}/notes", json=note)


def test_f29_a_note_on_a_lecture_at_a_moment(client: TestClient, session: Session, me: uuid.UUID) -> None:
    course_id, lecture_id = course_with_lecture(session, me)
    response = write(client, course_id, text="S3 = objects, not files.", lecture_id=str(lecture_id), at_s=42.0)
    assert response.status_code == 201
    note = response.json()
    assert (note["text"], note["lecture_id"], note["at_s"]) == ("S3 = objects, not files.", str(lecture_id), 42.0)
    assert [n["id"] for n in client.get(f"/v1/courses/{course_id}/notes").json()] == [note["id"]]


def test_f29_a_note_on_the_whole_course(client: TestClient, session: Session, me: uuid.UUID) -> None:
    course_id, _ = course_with_lecture(session, me)
    note = write(client, course_id, text="Exam: 65 questions, 90 minutes.").json()
    assert (note["lecture_id"], note["at_s"]) == (None, None)


def test_f29_notes_come_newest_first_and_can_be_edited_and_deleted(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    course_id, _ = course_with_lecture(session, me)
    first = write(client, course_id, text="First.").json()
    second = write(client, course_id, text="Second.").json()
    assert [n["text"] for n in client.get(f"/v1/courses/{course_id}/notes").json()] == ["Second.", "First."]

    edited = client.put(f"/v1/notes/{first['id']}", json={"text": "First, corrected."})
    assert edited.status_code == 200 and edited.json()["text"] == "First, corrected."
    assert client.delete(f"/v1/notes/{second['id']}").status_code == 204
    assert [n["text"] for n in client.get(f"/v1/courses/{course_id}/notes").json()] == ["First, corrected."]


def test_f29_an_empty_note_or_a_lecture_from_another_course_is_refused(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    course_id, _ = course_with_lecture(session, me)
    _, other_lecture = course_with_lecture(session, me)
    assert write(client, course_id, text="   ").status_code == 422
    assert write(client, course_id, text="Hi", lecture_id=str(other_lecture)).status_code == 422


def test_f29_another_learners_notes_are_not_found(client: TestClient, session: Session) -> None:
    their_course, _ = course_with_lecture(session, create_learner(session).id)
    assert write(client, their_course, text="Mine?").status_code == 404
    assert client.get(f"/v1/courses/{their_course}/notes").status_code == 404
    assert client.put(f"/v1/notes/{uuid.uuid4()}", json={"text": "x"}).status_code == 404
    assert client.delete(f"/v1/notes/{uuid.uuid4()}").status_code == 404
