"""F4-F6 in the web app: a lecture's progress (per segment), its concepts, and trying a failed segment again.

The API never sends question text, options or keys here: that would spoil the quiz (M3).
"""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.courses import skeletons
from vb.courses.transcripts import Cue
from vb.quiz.repository import create_item

TEXT = "IAM controls who can do what. A role is an identity you take on for a short time."
QUESTION = "Which identity can you take on for a short time?"


@pytest.fixture(autouse=True)
def exam_outlines(session: Session) -> None:
    for data in skeletons.load_all():
        courses.ensure_exam_skeleton(session, data)


def import_lecture(client: TestClient) -> tuple[str, str, list[dict[str, Any]]]:
    """(course_id, lecture_id, segments) for a fresh one-segment lecture on CLF-C02."""
    course = client.post("/v1/courses", json={"name": "AWS", "exam_code": "CLF-C02"}).json()
    lecture = client.post(
        f"/v1/courses/{course['id']}/lectures/paste",
        json={"title": "IAM", "text": TEXT, "permission_confirmed": True},
    ).json()
    segments = client.get(f"/v1/lectures/{lecture['id']}/segments").json()
    return course["id"], lecture["id"], segments


def job_of(session: Session, segment_id: str) -> uuid.UUID:
    job = jobs.job_for_subject(session, f"segment:{segment_id}")
    assert job is not None
    return job.id


def finish_with_questions(session: Session, course_id: str, segment_id: str) -> None:
    """What the agents leave behind: a concept, one live and one dropped question, a log, a finished job."""
    job_id = job_of(session, segment_id)
    jobs.claim(session, job_id)
    statement = {t.code: t.id for t in courses.task_statements_for_course(session, uuid.UUID(course_id))}["2.1"]
    role, _ = courses.find_or_create_concept(
        session, uuid.UUID(course_id), "IAM role", "Short-term identity.", uuid.UUID(segment_id), statement
    )
    iam, _ = courses.find_or_create_concept(session, uuid.UUID(course_id), "IAM", "Access.", uuid.UUID(segment_id))
    courses.propose_prerequisite(session, role.id, iam.id)
    for status in ("live", "dropped"):
        create_item(
            session,
            concept_id=role.id,
            segment_id=uuid.UUID(segment_id),
            question=QUESTION,
            options=["A role", "A group", "A policy", "The root user"],
            key_index=0,
            cited_start_s=None,
            cited_end_s=None,
            cited_quote="A role is an identity you take on for a short time.",
            distractor_concepts=[None] * 4,
            status=status,
            review_log=[],
            prompt_version="tutor.v1",
            model="fake",
        )
    jobs.add_log(session, job_id, "Reviewer", "flag", "FLAG q2: the quote was not found in this segment's transcript")
    jobs.add_log(
        session, job_id, "Orchestrator", "info", "2 questions: 1 live (0 corrected by the Reviewer), 1 dropped"
    )
    jobs.finish(session, job_id)


def fail_for_good(session: Session, segment_id: str) -> None:
    job_id = job_of(session, segment_id)
    for _ in range(jobs.MAX_ATTEMPTS):
        jobs.claim(session, job_id)
        jobs.fail(session, job_id, "LLMError: claude CLI timed out after 180s")


# ---------------------------------------------------------------- progress


def test_f6_a_new_lecture_shows_every_segment_as_preparing(client: TestClient) -> None:
    _, lecture_id, segments = import_lecture(client)
    [progress] = client.get(f"/v1/lectures/{lecture_id}/progress").json()
    assert progress["segment_id"] == segments[0]["id"]
    assert (progress["status"], progress["live"], progress["dropped"], progress["log"]) == ("queued", 0, 0, [])


def test_f6_a_finished_segment_shows_its_counts_and_log_but_no_questions(client: TestClient, session: Session) -> None:
    course_id, lecture_id, segments = import_lecture(client)
    finish_with_questions(session, course_id, segments[0]["id"])

    response = client.get(f"/v1/lectures/{lecture_id}/progress")
    [progress] = response.json()
    assert (progress["status"], progress["live"], progress["dropped"]) == ("done", 1, 1)
    assert [(line["agent"], line["kind"]) for line in progress["log"]] == [
        ("Reviewer", "flag"),
        ("Orchestrator", "info"),
    ]
    assert QUESTION not in response.text and "key_index" not in response.text  # no spoilers before the quiz


def test_f6_a_failed_segment_shows_why(client: TestClient, session: Session) -> None:
    _, lecture_id, segments = import_lecture(client)
    fail_for_good(session, segments[0]["id"])
    [progress] = client.get(f"/v1/lectures/{lecture_id}/progress").json()
    assert progress["status"] == "failed"
    assert progress["error"] == "LLMError: claude CLI timed out after 180s"


# ---------------------------------------------------------------- try again


def test_f6_a_failed_segment_can_be_tried_again(client: TestClient, session: Session) -> None:
    _, lecture_id, segments = import_lecture(client)
    fail_for_good(session, segments[0]["id"])

    response = client.post(f"/v1/segments/{segments[0]['id']}/retry")
    assert response.status_code == 202
    assert (response.json()["status"], response.json()["attempts"]) == ("queued", 0)  # a fresh set of 3 tries
    [progress] = client.get(f"/v1/lectures/{lecture_id}/progress").json()
    assert progress["status"] == "queued"


def test_f6_only_a_failed_segment_can_be_tried_again(client: TestClient) -> None:
    _, _, segments = import_lecture(client)
    response = client.post(f"/v1/segments/{segments[0]['id']}/retry")
    assert response.status_code == 409
    assert response.json()["detail"] == "Only a segment that failed can be tried again."


# ---------------------------------------------------------------- concepts


def test_f4_a_lectures_concepts_show_their_exam_task_live_questions_and_prerequisites(
    client: TestClient, session: Session
) -> None:
    course_id, lecture_id, segments = import_lecture(client)
    finish_with_questions(session, course_id, segments[0]["id"])

    concepts = {c["name"]: c for c in client.get(f"/v1/lectures/{lecture_id}/concepts").json()}
    assert set(concepts) == {"IAM role", "IAM"}
    role = concepts["IAM role"]
    assert (role["task_statement"], role["live_questions"], role["requires"]) == ("2.1", 1, ["IAM"])
    assert concepts["IAM"]["task_statement"] is None  # outside the exam outline


def test_f4_concepts_first_taught_in_another_lecture_are_not_listed(client: TestClient, session: Session) -> None:
    course_id, first_lecture, segments = import_lecture(client)
    finish_with_questions(session, course_id, segments[0]["id"])
    second = client.post(
        f"/v1/courses/{course_id}/lectures/paste", json={"title": "More", "text": TEXT, "permission_confirmed": True}
    ).json()
    assert client.get(f"/v1/lectures/{second['id']}/concepts").json() == []


# ---------------------------------------------------------------- only your own


def test_f6_another_learners_lecture_and_segments_are_not_found(client: TestClient, session: Session) -> None:
    other = create_learner(session)
    course = courses.create_course(session, other.id, "Theirs", None, None)
    lecture = courses.create_lecture(session, course.id, "Theirs", "text", [[Cue(None, None, "S3 stores objects.")]])
    [segment] = courses.segments_for(session, lecture.id)

    assert client.get(f"/v1/lectures/{lecture.id}/progress").status_code == 404
    assert client.get(f"/v1/lectures/{lecture.id}/concepts").status_code == 404
    assert client.post(f"/v1/segments/{segment.id}/retry").status_code == 404
    assert client.post(f"/v1/segments/{uuid.uuid4()}/retry").status_code == 404
