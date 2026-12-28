"""F31 through the API: asking why a wrong answer was wrong starts one explanation, kept and reused; the right
answer has nothing to explain; only your own questions; and delete-my-data removes explanations too."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.quiz import repository as quiz


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


def question(session: Session, learner: uuid.UUID) -> uuid.UUID:
    course = courses.create_course(session, learner, "AWS", None, None)
    lecture = courses.create_lecture(session, course.id, "Security", "vtt", [[Cue(5, 10, "AWS secures the cloud.")]])
    [segment] = courses.segments_for(session, lecture.id)
    concept = courses.find_or_create_concept(session, course.id, "Shared responsibility", "x", segment.id)[0]
    return quiz.create_item(
        session, concept_id=concept.id, segment_id=segment.id, question="Who secures the hardware?",
        options=["AWS", "The customer", "Both", "Neither"], key_index=0, cited_start_s=5.0, cited_end_s=10.0,
        cited_quote="AWS secures the cloud", distractor_concepts=[None] * 4, status="live", review_log=[],
        prompt_version="tutor.v3", model="fake",
    ).id  # fmt: skip


def test_f31_asking_starts_one_explanation_and_reuses_it(client: TestClient, session: Session, me: uuid.UUID) -> None:
    item = question(session, me)

    first = client.post(f"/v1/items/{item}/explanations", json={"chosen_index": 1})
    assert first.status_code == 202 and first.json() == {"status": "preparing", "text": None}
    client.post(f"/v1/items/{item}/explanations", json={"chosen_index": 1})  # asked again: no second job
    explanation = quiz.get_explanation(session, item, 1)
    assert explanation is not None
    assert len(jobs.jobs_for_subject(session, f"explain:{explanation.id}")) == 1

    quiz.finish_explanation(session, explanation.id, "ready", "Because the lecture says so.", "tutor_explain.v1", "m")
    ready = client.get(f"/v1/items/{item}/explanations/1")
    assert ready.json() == {"status": "ready", "text": "Because the lecture says so."}


def test_f31_the_right_answer_has_nothing_to_explain(client: TestClient, session: Session, me: uuid.UUID) -> None:
    item = question(session, me)
    assert client.post(f"/v1/items/{item}/explanations", json={"chosen_index": 0}).status_code == 422


def test_f31_only_your_own_questions(client: TestClient, session: Session) -> None:
    theirs = question(session, create_learner(session).id)
    assert client.post(f"/v1/items/{theirs}/explanations", json={"chosen_index": 1}).status_code == 404
    assert client.get(f"/v1/items/{theirs}/explanations/1").status_code == 404


def test_f31_delete_my_data_removes_explanations(client: TestClient, session: Session, me: uuid.UUID) -> None:
    item = question(session, me)
    client.post(f"/v1/items/{item}/explanations", json={"chosen_index": 1})

    deleted = client.delete("/v1/me").json()["deleted"]

    assert deleted["explanation"] == 1
    assert quiz.get_explanation(session, item, 1) is None
