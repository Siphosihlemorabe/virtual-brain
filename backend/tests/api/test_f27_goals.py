"""F27 through the API: a course knows what the learner is studying and why; the goal shapes questions and review
order, never marking or the Brain."""

import uuid
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.api.test_f12_reviews import Course, me, reviews
from vb.accounts.repository import create_learner
from vb.core.db import utcnow
from vb.courses import repository as courses
from vb.courses import skeletons
from vb.learning import repository as brain
from vb.quiz import repository as quiz

GOAL: dict[str, Any] = {"topic": "AWS Cloud Practitioner", "reason": "certificate", "target_date": None, "level": "new"}


def load_outlines(session: Session) -> None:
    for data in skeletons.load_all():  # the loaded exam outlines, as at startup
        courses.ensure_exam_skeleton(session, data)


def create(client: TestClient, exam_code: str | None = "CLF-C02", **goal: Any) -> Any:
    return client.post("/v1/courses", json={"name": "AWS", "exam_code": exam_code, "goal": {**GOAL, **goal}})


def test_f27_a_course_keeps_its_goal_and_says_how_many_days_are_left(client: TestClient, session: Session) -> None:
    load_outlines(session)
    exam_day = (utcnow().date() + timedelta(days=42)).isoformat()
    assert create(client, target_date=exam_day).status_code == 201
    [course] = client.get("/v1/courses").json()
    assert course["goal"] == {**GOAL, "target_date": exam_day}
    assert (course["exam_code"], course["days_left"]) == ("CLF-C02", 42)


def test_f27_a_skill_goal_needs_no_date_or_outline(client: TestClient) -> None:
    response = create(client, exam_code=None, reason="skill", topic="Python for data analysis", level="some")
    assert response.status_code == 201 and response.json()["days_left"] is None


def test_f27_a_certificate_without_a_loaded_outline_still_works_without_one(client: TestClient) -> None:
    response = create(client, exam_code=None, topic="Python (PCEP)")  # no PCEP outline is loaded
    assert response.status_code == 201 and response.json()["exam_code"] is None


def test_f27_a_goal_must_say_why_and_where_you_start(client: TestClient) -> None:
    assert create(client, exam_code=None, reason="fun").status_code == 422
    assert create(client, exam_code=None, level="genius").status_code == 422


def test_f27_the_goal_can_change_later_and_questions_already_written_stay(client: TestClient, session: Session) -> None:
    course = Course(session, me(client))
    _, [item_id] = course.concept("Amazon S3")
    new_goal = {**GOAL, "reason": "skill", "level": "some"}
    response = client.put(f"/v1/courses/{course.id}/goal", json=new_goal)
    assert response.status_code == 200 and response.json()["goal"] == new_goal
    item = quiz.get_item(session, item_id)
    assert item is not None and (item.status, item.prompt_version) == ("live", "tutor.v1")  # untouched


def test_f27_another_learners_course_goal_is_not_found(client: TestClient, session: Session) -> None:
    theirs = courses.create_course(session, create_learner(session).id, "Theirs", None, None)
    assert client.put(f"/v1/courses/{theirs.id}/goal", json=GOAL).status_code == 404
    assert client.put(f"/v1/courses/{uuid.uuid4()}/goal", json=GOAL).status_code == 404


def test_f27_with_an_exam_date_reviews_put_heavier_exam_domains_first(client: TestClient, session: Session) -> None:
    load_outlines(session)
    course = Course(session, me(client), courses.skeleton_id_for(session, "CLF-C02"))
    task = {t.code: t.id for t in courses.task_statements_for_course(session, course.id)}
    # Billing (domain 4, 12% of the exam) is more forgotten than Compute (domain 3, 34%).
    for name, code, days_ago in (("Billing", "4.1", 40), ("Compute", "3.3", 20)):
        courses.find_or_create_concept(session, course.id, name, "", course.segment.id, task[code])
        concept_id, [item_id] = course.concept(name)  # the same concept, now with a question
        course.answered(concept_id, item_id, days_ago=days_ago, correct=True, sure=False)

    assert reviews(client, course.id)[0].startswith("Billing")  # no date: the most forgotten first
    exam_day = (utcnow().date() + timedelta(days=30)).isoformat()
    courses.set_goal(session, course.id, {**GOAL, "target_date": exam_day})
    assert reviews(client, course.id)[0].startswith("Compute")  # an exam date: the heavier domain first


def test_f27_the_goal_never_changes_how_answers_count(client: TestClient, session: Session) -> None:
    learner = me(client)
    states = []
    for goal in ({**GOAL, "reason": "certificate"}, {**GOAL, "reason": "skill", "level": "experienced"}):
        course = Course(session, learner)
        courses.set_goal(session, course.id, goal)
        concept, [item_id] = course.concept("Amazon S3")
        course.answered(concept, item_id, days_ago=1, correct=True, sure=True)
        state = brain.get_state(session, learner, concept)
        assert state is not None
        states.append((state.p_mastery, state.fsrs_card["stability"], state.recent))
    assert states[0] == states[1]
