"""F13: the Brain page's numbers, each matching what the learning module computes for the same data."""

import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.core.db import utcnow
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.learning import repository as store
from vb.learning.brain import rebuild_concept
from vb.learning.memory import retrievability
from vb.quiz import repository as quiz


class Course:
    def __init__(self, session: Session, learner_id: uuid.UUID) -> None:
        self.session, self.learner = session, learner_id
        self.id = courses.create_course(session, learner_id, "AWS Cloud Practitioner", None, None).id
        lecture = courses.create_lecture(session, self.id, "Storage", "text", [[Cue(None, None, "Text.")]])
        [self.segment] = courses.segments_for(session, lecture.id)
        self.items: dict[uuid.UUID, uuid.UUID] = {}

    def concept(self, name: str, confusable: uuid.UUID | None = None) -> uuid.UUID:
        concept, _ = courses.find_or_create_concept(self.session, self.id, name, "", self.segment.id)
        self.items[concept.id] = quiz.create_item(
            self.session,
            concept_id=concept.id,
            segment_id=self.segment.id,
            question=f"About {name}?",
            options=["right", "other concept", "wrong", "wrong"],
            key_index=0,
            cited_start_s=None,
            cited_end_s=None,
            cited_quote="Text.",
            distractor_concepts=[None, confusable, None, None],
            status="live",
            review_log=[],
            prompt_version="tutor.v1",
            model="fake",
        ).id
        return concept.id

    def answer(self, concept: uuid.UUID, chosen: int, sure: bool, days_ago: float) -> None:
        quiz.record_attempt(
            self.session,
            learner_id=self.learner,
            item_id=self.items[concept],
            chosen_index=chosen,
            correct=chosen == 0,
            confidence=0.9 if sure else 0.6,
            seconds_taken=3.0,
            answered_at=utcnow() - timedelta(days=days_ago),
        )
        rebuild_concept(self.session, self.learner, concept, now=utcnow())


def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


@pytest.fixture
def course(client: TestClient, session: Session) -> Course:
    return Course(session, me(client))


def brain(client: TestClient, course: Course) -> dict:  # type: ignore[type-arg]
    response = client.get(f"/v1/courses/{course.id}/brain")
    assert response.status_code == 200
    return response.json()  # type: ignore[no-any-return]


def test_f13_learned_and_would_recall_today_are_the_module_s_own_means(client: TestClient, course: Course) -> None:
    s3, ebs = course.concept("Amazon S3"), course.concept("Amazon EBS")
    course.concept("Amazon EFS")  # never answered: not "met", so not in the means
    course.answer(s3, 0, sure=False, days_ago=3)
    course.answer(ebs, 1, sure=False, days_ago=1)

    states = store.states_for(course.session, course.learner)
    now = utcnow()
    body = brain(client, course)
    assert body["course"] == "AWS Cloud Practitioner" and body["current_lecture"] == "Storage"
    assert body["learned"] == pytest.approx(sum(s.p_mastery for s in states) / 2, abs=1e-6)
    expected_recall = sum(retrievability(s.card, now) for s in states) / 2
    assert body["recall_today"] == pytest.approx(expected_recall, abs=1e-3)  # a moment later: tiny decay allowed


def test_f13_due_now_and_overconfident_and_often_confused(client: TestClient, course: Course) -> None:
    ebs = course.concept("Amazon EBS")
    s3 = course.concept("Amazon S3", confusable=ebs)
    for days in (10, 9, 8, 7, 6):
        course.answer(s3, 1, sure=True, days_ago=days)  # wrong while sure, picking the EBS option: 5 times
    body = brain(client, course)
    assert [c["name"] for c in body["due_now"]] == ["Amazon S3"]
    assert [c["name"] for c in body["overconfident"]] == ["Amazon S3"]
    assert body["often_confused"] == [{"concept": "Amazon S3", "confused_with": "Amazon EBS", "count": 5}]


def test_f13_ready_to_learn_next_is_the_fringe_of_mastered_prerequisites(client: TestClient, course: Course) -> None:
    vpc, subnet, nat = course.concept("VPC"), course.concept("Subnet"), course.concept("NAT gateway")
    courses.propose_prerequisite(course.session, subnet, vpc)  # a subnet needs the VPC first
    courses.propose_prerequisite(course.session, nat, subnet)  # a NAT gateway needs subnets first
    for days in (3, 2, 1):
        course.answer(vpc, 0, sure=True, days_ago=days)  # right on three different days
    assert store.get_state(course.session, course.learner, vpc).mastered  # type: ignore[union-attr]
    ready = [c["name"] for c in brain(client, course)["ready_next"]]
    assert ready == ["Subnet"]  # its prerequisite is mastered; NAT gateway still waits for Subnet


def test_f13_every_concept_is_listed_for_the_3d_view_with_its_links(client: TestClient, course: Course) -> None:
    vpc, subnet = course.concept("VPC"), course.concept("Subnet")
    courses.propose_prerequisite(course.session, subnet, vpc)
    course.answer(vpc, 0, sure=False, days_ago=1)
    body = brain(client, course)
    nodes = {n["name"]: n for n in body["concepts"]}
    assert nodes["VPC"]["met"] and nodes["VPC"]["p_mastery"] is not None
    assert not nodes["Subnet"]["met"] and nodes["Subnet"]["p_mastery"] is None
    assert body["prerequisites"] == [{"concept_id": str(subnet), "requires_id": str(vpc)}]


def test_f13_an_empty_brain_says_so(client: TestClient, course: Course) -> None:
    course.concept("VPC")
    body = brain(client, course)
    assert (body["learned"], body["recall_today"], body["due_now"]) == (None, None, [])


def test_f13_another_learners_brain_is_not_found(client: TestClient, session: Session) -> None:
    other = Course(session, create_learner(session).id)
    assert client.get(f"/v1/courses/{other.id}/brain").status_code == 404
