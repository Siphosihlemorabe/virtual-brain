"""F19 through the API: asking for a round starts the job; the round's questions come labelled as "Spot the error",
apart from the normal quiz; a caught and fixed error counts as right in the Brain, a missed one as wrong; and the end
always shows what was changed, with the quote and where it was said."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.learning import repository as learning
from vb.quiz import repository as quiz

QUOTE = "AWS is responsible for security of the cloud"
PLANTED = {
    "wrong": "in the cloud",
    "right": "of the cloud",
    "statement": "AWS is responsible for security in the cloud",
}


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


class Course:
    def __init__(self, session: Session, learner: uuid.UUID) -> None:
        self.id = courses.create_course(session, learner, "AWS", None, None).id
        lecture = courses.create_lecture(session, self.id, "Security", "vtt", [[Cue(5, 10, QUOTE + ".")]])
        [self.segment] = courses.segments_for(session, lecture.id)
        self.lecture = lecture.id
        self.concept = courses.find_or_create_concept(session, self.id, "Shared responsibility", "x", self.segment.id)[
            0
        ]
        self.item = self.add(session, planted=None)
        self.spot = self.add(session, planted=PLANTED)

    def add(self, session: Session, planted: dict[str, str] | None) -> uuid.UUID:
        return quiz.create_item(
            session, concept_id=self.concept.id, segment_id=self.segment.id,
            question=f"One thing in this statement is wrong: “{PLANTED['statement']}”" if planted else "Who?",
            options=["of the cloud", "of the code", "of your data", "of the users"], key_index=0, cited_start_s=5.0,
            cited_end_s=10.0, cited_quote=QUOTE, distractor_concepts=[None] * 4, status="live", review_log=[],
            prompt_version="tutor_spot.v1" if planted else "tutor.v3", model="fake", planted=planted,
        ).id  # fmt: skip


def answer(client: TestClient, item: uuid.UUID, chosen: int) -> dict[str, object]:
    body = {"chosen_index": chosen, "confidence": "fairly_sure", "seconds_taken": 4.0}
    response = client.post(f"/v1/items/{item}/attempts", json=body)
    assert response.status_code == 201
    result: dict[str, object] = response.json()
    return result


def test_f19_asking_for_a_round_starts_one_job_until_it_is_done(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    course = courses.create_course(session, me, "AWS", None, None)
    first = client.post(f"/v1/courses/{course.id}/spot-the-error")
    assert first.status_code == 202 and first.json()["preparing"] is True
    client.post(f"/v1/courses/{course.id}/spot-the-error")  # pressed twice
    assert len(jobs.jobs_for_subject(session, f"spot:{course.id}")) == 1
    assert client.get(f"/v1/courses/{course.id}/spot-the-error").json()["preparing"] is True


def test_f19_the_round_is_labelled_and_apart_from_the_normal_quiz(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    course = Course(session, me)

    round_ = client.get(f"/v1/courses/{course.id}/spot-the-error").json()
    assert round_["preparing"] is False
    assert [(q["item_id"], q["spot_error"]) for q in round_["questions"]] == [(str(course.spot), True)]
    lecture_quiz = client.get(f"/v1/lectures/{course.lecture}/quiz").json()
    assert [(q["item_id"], q["spot_error"]) for q in lecture_quiz] == [(str(course.item), False)]


def test_f19_catching_and_fixing_the_error_counts_as_right(client: TestClient, session: Session, me: uuid.UUID) -> None:
    course = Course(session, me)

    result = answer(client, course.spot, 0)

    assert result["correct"] is True
    assert result["planted"] == {"wrong": "in the cloud", "right": "of the cloud"}  # what was changed
    assert (result["cited_quote"], result["cited_start_s"]) == (QUOTE, 5.0)  # the quote, and where it was said
    state = learning.get_state(session, me, course.concept.id)
    assert state is not None and state.recent[-1]["correct"] is True
    assert client.get(f"/v1/courses/{course.id}/spot-the-error").json()["questions"] == []  # answered: done


def test_f19_missing_it_counts_as_wrong_and_still_shows_the_quote(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    course = Course(session, me)

    result = answer(client, course.spot, 2)

    assert result["correct"] is False
    assert result["planted"] == {"wrong": "in the cloud", "right": "of the cloud"}
    assert result["cited_quote"] == QUOTE
    state = learning.get_state(session, me, course.concept.id)
    assert state is not None and state.recent[-1]["correct"] is False


def test_f19_someone_elses_course_has_no_round_for_you(client: TestClient, session: Session) -> None:
    from vb.accounts.repository import create_learner

    theirs = courses.create_course(session, create_learner(session).id, "AWS", None, None)
    assert client.get(f"/v1/courses/{theirs.id}/spot-the-error").status_code == 404
    assert client.post(f"/v1/courses/{theirs.id}/spot-the-error").status_code == 404
