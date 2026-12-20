"""F12 through the API: the questions due for review now, for one course, most urgent first."""

import uuid
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.core.db import utcnow
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.learning.brain import rebuild_concept
from vb.quiz import repository as quiz


class Course:
    def __init__(self, session: Session, learner_id: uuid.UUID, skeleton_id: uuid.UUID | None = None) -> None:
        self.session, self.learner = session, learner_id
        record = courses.create_course(session, learner_id, "AWS", None, skeleton_id)
        self.id = record.id
        lecture = courses.create_lecture(session, record.id, "L", "text", [[Cue(None, None, "Text.")]])
        [self.segment] = courses.segments_for(session, lecture.id)

    def concept(self, name: str, questions: int = 1) -> tuple[uuid.UUID, list[uuid.UUID]]:
        concept, _ = courses.find_or_create_concept(self.session, self.id, name, "", self.segment.id)
        items = [
            quiz.create_item(
                self.session,
                concept_id=concept.id,
                segment_id=self.segment.id,
                question=f"{name} question {n}?",
                options=["right", "wrong 1", "wrong 2", "wrong 3"],
                key_index=0,
                cited_start_s=None,
                cited_end_s=None,
                cited_quote="Text.",
                distractor_concepts=[None] * 4,
                status="live",
                review_log=[],
                prompt_version="tutor.v1",
                model="fake",
            ).id
            for n in range(1, questions + 1)
        ]
        return concept.id, items

    def answered(self, concept_id: uuid.UUID, item_id: uuid.UUID, days_ago: float, correct: bool, sure: bool) -> None:
        quiz.record_attempt(
            self.session,
            learner_id=self.learner,
            item_id=item_id,
            chosen_index=0 if correct else 1,
            correct=correct,
            confidence=0.9 if sure else 0.6,
            seconds_taken=4.0,
            answered_at=utcnow() - timedelta(days=days_ago),
        )
        rebuild_concept(self.session, self.learner, concept_id, now=utcnow())


def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


def reviews(client: TestClient, course_id: uuid.UUID) -> list[str]:
    return [q["question"] for q in client.get(f"/v1/courses/{course_id}/reviews").json()]


def test_f12_only_concepts_due_now_come_back(client: TestClient, session: Session) -> None:
    course = Course(session, me(client))
    old, [old_q] = course.concept("IAM")
    fresh, [fresh_q] = course.concept("VPC")
    course.answered(old, old_q, days_ago=10, correct=True, sure=False)  # long ago: due again
    course.answered(fresh, fresh_q, days_ago=0, correct=True, sure=True)  # just now: not due yet
    course.concept("S3")  # never answered: nothing to review yet (it's still in the lecture's quiz)
    assert reviews(client, course.id) == ["IAM question 1?"]


def test_f12_a_confident_error_comes_first(client: TestClient, session: Session) -> None:
    course = Course(session, me(client))
    calm, [calm_q] = course.concept("Calm")
    error, [error_q] = course.concept("Error")
    course.answered(calm, calm_q, days_ago=30, correct=True, sure=False)  # long forgotten: low recall
    course.answered(error, error_q, days_ago=3, correct=False, sure=True)  # wrong while Sure
    assert reviews(client, course.id) == ["Error question 1?", "Calm question 1?"]


def test_f12_a_review_uses_a_different_question_from_last_time(client: TestClient, session: Session) -> None:
    course = Course(session, me(client))
    concept, [first, _] = course.concept("RDS", questions=2)
    course.answered(concept, first, days_ago=10, correct=True, sure=False)
    assert reviews(client, course.id) == ["RDS question 2?"]


def test_f12_review_questions_come_without_their_answers(client: TestClient, session: Session) -> None:
    course = Course(session, me(client))
    concept, [item] = course.concept("IAM")
    course.answered(concept, item, days_ago=10, correct=True, sure=False)
    response = client.get(f"/v1/courses/{course.id}/reviews")
    assert "key_index" not in response.text and "cited_quote" not in response.text


def test_f12_another_learners_course_is_not_found(client: TestClient, session: Session) -> None:
    other = Course(session, create_learner(session).id)
    assert client.get(f"/v1/courses/{other.id}/reviews").status_code == 404
