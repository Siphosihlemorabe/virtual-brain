"""F7: answering with confidence first. The quiz never sends the answer before it is answered, and every answer is
stored in the attempts log, which is never edited.
"""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.quiz.repository import attempts_for_item, create_item, set_item_screenshot

QUESTION = "Who secures the hardware that runs the cloud?"
OPTIONS = ["AWS", "The customer", "Both equally", "Neither"]
QUOTE = "AWS is responsible for security of the cloud"


def make_item(session: Session, learner_id: uuid.UUID, status: str = "live", times: bool = True) -> tuple[str, str]:
    """A course of this learner with one lecture, one segment and one question; returns (lecture_id, item_id)."""
    course = courses.create_course(session, learner_id, "AWS", None, None)
    lecture = courses.create_lecture(session, course.id, "Security", "vtt", [[Cue(5.0, 15.0, QUOTE + ".")]])
    [segment] = courses.segments_for(session, lecture.id)
    concept, _ = courses.find_or_create_concept(session, course.id, "Shared responsibility", "", segment.id)
    item = create_item(
        session,
        concept_id=concept.id,
        segment_id=segment.id,
        question=QUESTION,
        options=OPTIONS,
        key_index=0,
        cited_start_s=5.0 if times else None,
        cited_end_s=15.0 if times else None,
        cited_quote=QUOTE,
        distractor_concepts=[None] * 4,
        status=status,
        review_log=[],
        prompt_version="tutor.v1",
        model="fake",
    )
    return str(lecture.id), str(item.id)


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


def answer(client: TestClient, item_id: str, chosen: int, confidence: str = "fairly_sure") -> Any:
    return client.post(
        f"/v1/items/{item_id}/attempts",
        json={"confidence": confidence, "chosen_index": chosen, "seconds_taken": 7.5},
    )


# ---------------------------------------------------------------- the quiz


def test_f7_the_quiz_gives_live_questions_without_their_answers(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    lecture_id, item_id = make_item(session, me)
    make_item(session, me, status="dropped")  # another lecture's dropped question: never in any quiz

    response = client.get(f"/v1/lectures/{lecture_id}/quiz")
    [question] = response.json()
    assert (question["item_id"], question["question"]) == (item_id, QUESTION)
    assert sorted(o["text"] for o in question["options"]) == sorted(OPTIONS)
    assert {o["index"] for o in question["options"]} == {0, 1, 2, 3}  # each option keeps its own number
    assert "key_index" not in response.text and QUOTE not in response.text  # no answer before answering


def test_f7_options_are_shown_in_a_fresh_order(client: TestClient, session: Session, me: uuid.UUID) -> None:
    lecture_id, _ = make_item(session, me)
    orders = {
        tuple(o["index"] for o in client.get(f"/v1/lectures/{lecture_id}/quiz").json()[0]["options"]) for _ in range(20)
    }
    assert len(orders) > 1  # 20 draws all in one order: about 1 in 10^27 if shuffled


# ---------------------------------------------------------------- answering


def test_f7_a_right_answer_is_stored_and_explained_with_the_quote_and_times(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    _, item_id = make_item(session, me)
    response = answer(client, item_id, chosen=0, confidence="sure")
    assert response.status_code == 201
    result = response.json()
    assert (result["correct"], result["confident_error"], result["key_index"]) == (True, False, 0)
    assert (result["cited_quote"], result["cited_start_s"], result["cited_end_s"]) == (QUOTE, 5.0, 15.0)

    [attempt] = attempts_for_item(session, uuid.UUID(item_id))
    assert (attempt.learner_id, attempt.chosen_index, attempt.correct) == (me, 0, True)
    assert (attempt.confidence, attempt.seconds_taken) == (0.9, 7.5)  # D5: Sure = 0.9
    assert attempt.answered_at.tzinfo is not None


def test_f7_a_wrong_answer_given_while_sure_is_a_confident_error(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    _, item_id = make_item(session, me)
    result = answer(client, item_id, chosen=1, confidence="sure").json()
    assert (result["correct"], result["confident_error"]) == (False, True)
    assert result["key_text"] == "AWS" and result["chosen_text"] == "The customer"


def test_f7_a_wrong_guess_is_not_a_confident_error(client: TestClient, session: Session, me: uuid.UUID) -> None:
    _, item_id = make_item(session, me)
    result = answer(client, item_id, chosen=1, confidence="guessing").json()
    assert (result["correct"], result["confident_error"]) == (False, False)
    [attempt] = attempts_for_item(session, uuid.UUID(item_id))
    assert attempt.confidence == 0.25  # D5: Guessing = 0.25, chance with four options


def test_f7_every_answer_is_a_new_row_and_old_ones_stay_as_they_were(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    _, item_id = make_item(session, me)
    answer(client, item_id, chosen=1)
    answer(client, item_id, chosen=0)
    first, second = sorted(attempts_for_item(session, uuid.UUID(item_id)), key=lambda a: a.correct)
    assert (first.chosen_index, first.correct) == (1, False)  # the first answer is kept, not overwritten
    assert (second.chosen_index, second.correct) == (0, True)


def test_f7_a_question_without_times_still_gets_its_quote(client: TestClient, session: Session, me: uuid.UUID) -> None:
    _, item_id = make_item(session, me, times=False)
    result = answer(client, item_id, chosen=0).json()
    assert (result["cited_quote"], result["cited_start_s"]) == (QUOTE, None)


# ---------------------------------------------------------------- what is refused


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ({"confidence": "sure", "chosen_index": 4, "seconds_taken": 3}, "chosen_index"),
        ({"confidence": "certain", "chosen_index": 0, "seconds_taken": 3}, "confidence"),
        ({"confidence": "sure", "chosen_index": 0, "seconds_taken": -1}, "seconds_taken"),
    ],
)
def test_f7_an_impossible_answer_is_refused(
    client: TestClient, session: Session, me: uuid.UUID, body: dict[str, Any], reason: str
) -> None:
    _, item_id = make_item(session, me)
    response = client.post(f"/v1/items/{item_id}/attempts", json=body)
    assert response.status_code == 422 and reason in response.text
    assert attempts_for_item(session, uuid.UUID(item_id)) == []


def test_f7_a_dropped_question_cannot_be_answered(client: TestClient, session: Session, me: uuid.UUID) -> None:
    _, item_id = make_item(session, me, status="dropped")
    response = answer(client, item_id, chosen=0)
    assert response.status_code == 409 and response.json()["detail"] == "This question is not in use."


def test_f7_another_learners_questions_are_not_found(client: TestClient, session: Session) -> None:
    other = create_learner(session)
    lecture_id, item_id = make_item(session, other.id)
    assert client.get(f"/v1/lectures/{lecture_id}/quiz").status_code == 404
    assert answer(client, item_id, chosen=0).status_code == 404
    assert answer(client, str(uuid.uuid4()), chosen=0).status_code == 404
    assert attempts_for_item(session, uuid.UUID(item_id)) == []


def test_f8_answering_updates_the_brain_for_that_concept(client: TestClient, session: Session, me: uuid.UUID) -> None:
    from vb.learning.repository import states_for

    _, item_id = make_item(session, me)
    answer(client, item_id, chosen=0)
    [state] = states_for(session, me)
    assert state.p_mastery == pytest.approx(0.5573, abs=1e-4)  # one right answer from the start (F8)


def test_f21_feedback_on_an_image_question_points_at_its_screenshot(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    _, text_item = make_item(session, me)
    _, image_item = make_item(session, me)
    shot_id = uuid.uuid4()
    set_item_screenshot(session, uuid.UUID(image_item), shot_id)
    assert answer(client, text_item, 0).json()["screenshot_id"] is None  # the quote is the evidence
    assert answer(client, image_item, 0).json()["screenshot_id"] == str(shot_id)  # the screenshot is
