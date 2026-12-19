"""F20 through the API: "This is wrong" is recorded, checked in the background, and its outcome can be read."""

import uuid
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.quiz import repository as quiz

QUOTE = "AWS is responsible for security of the cloud"


def make_item(session: Session, learner_id: uuid.UUID) -> tuple[str, str]:
    """(lecture_id, item_id): one live question in a course of this learner."""
    course = courses.create_course(session, learner_id, "AWS", None, None)
    lecture = courses.create_lecture(session, course.id, "Security", "vtt", [[Cue(5.0, 15.0, QUOTE + ".")]])
    [segment] = courses.segments_for(session, lecture.id)
    concept, _ = courses.find_or_create_concept(session, course.id, "Shared responsibility", "", segment.id)
    item = quiz.create_item(
        session,
        concept_id=concept.id,
        segment_id=segment.id,
        question="Who secures the hardware?",
        options=["AWS", "The customer", "Both equally", "Neither"],
        key_index=0,
        cited_start_s=5.0,
        cited_end_s=15.0,
        cited_quote=QUOTE,
        distractor_concepts=[None] * 4,
        status="live",
        review_log=[],
        prompt_version="tutor.v1",
        model="fake",
    )
    return str(lecture.id), str(item.id)


def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


def report(client: TestClient, item_id: str, reason: str | None = "Both options say the same thing.") -> Any:
    return client.post(f"/v1/items/{item_id}/reports", json={"reason": reason})


def test_f20_a_report_is_recorded_as_pending_and_queued_for_the_reviewer(client: TestClient, session: Session) -> None:
    _, item_id = make_item(session, me(client))
    response = report(client, item_id)
    assert response.status_code == 202
    body = response.json()
    assert (body["outcome"], body["reason"], body["reviewer_note"]) == (
        "pending",
        "Both options say the same thing.",
        None,
    )
    job = jobs.job_for_subject(session, f"report:{body['id']}")
    assert job is not None and (job.kind, job.status) == ("review_report", "queued")


def test_f20_a_reason_is_optional(client: TestClient, session: Session) -> None:
    _, item_id = make_item(session, me(client))
    assert report(client, item_id, reason=None).json()["reason"] is None


def test_f20_the_outcome_can_be_read_back(client: TestClient, session: Session) -> None:
    _, item_id = make_item(session, me(client))
    report_id = report(client, item_id).json()["id"]
    assert client.get(f"/v1/reports/{report_id}").json()["outcome"] == "pending"


def test_f20_a_reported_question_leaves_the_quiz_while_it_is_checked(client: TestClient, session: Session) -> None:
    lecture_id, item_id = make_item(session, me(client))
    report(client, item_id)
    assert client.get(f"/v1/lectures/{lecture_id}/quiz").json() == []


def test_f20_dispute_rates_are_kept_per_prompt_version(client: TestClient, session: Session) -> None:
    learner = me(client)
    _, reported = make_item(session, learner)
    make_item(session, learner)  # a second question from the same prompt, not reported
    report(client, reported)
    [rate] = client.get("/v1/quality/disputes").json()
    assert (rate["prompt_version"], rate["questions"], rate["reports"], rate["pending"]) == ("tutor.v1", 2, 1, 1)
    assert rate["dispute_rate"] == 0.5


def test_f20_another_learners_question_or_report_is_not_found(client: TestClient, session: Session) -> None:
    other = create_learner(session)
    _, theirs = make_item(session, other.id)
    assert report(client, theirs).status_code == 404
    their_report = quiz.create_report(session, uuid.UUID(theirs), other.id, "no")
    assert client.get(f"/v1/reports/{their_report.id}").status_code == 404
    assert client.get("/v1/quality/disputes").json() == []  # only your own questions count


def test_f21_image_questions_are_counted_apart_in_the_dispute_rate(client: TestClient, session: Session) -> None:
    learner = me(client)
    _, text_item = make_item(session, learner)
    _, image_item = make_item(session, learner)
    quiz.set_item_screenshot(session, uuid.UUID(image_item), uuid.uuid4())
    report(client, image_item)
    rates = {(r["prompt_version"], r["image_based"]): r for r in client.get("/v1/quality/disputes").json()}
    assert rates[("tutor.v1", False)]["reports"] == 0 and rates[("tutor.v1", False)]["questions"] == 1
    assert rates[("tutor.v1", True)]["reports"] == 1 and rates[("tutor.v1", True)]["dispute_rate"] == 1.0
