"""F29 through the API: asking for questions on a note, following them, and taking that note's quiz. Note questions
stay out of the lecture's own quiz, but answer like any other and say they came from a note."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.courses.transcripts import Cue
from vb.notes import repository as notes
from vb.quiz import repository as quiz


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


def note_with_question(session: Session, learner_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """A course, a lecture, a note on it, and one live question from the note; returns (note, item, lecture)."""
    course = courses.create_course(session, learner_id, "AWS", None, None)
    lecture = courses.create_lecture(session, course.id, "Security", "vtt", [[Cue(0, 5, "AWS secures the hardware.")]])
    [segment] = courses.segments_for(session, lecture.id)
    concept, _ = courses.find_or_create_concept(session, course.id, "Shared responsibility", "", segment.id)
    note = notes.add_note(session, learner_id, course.id, "AWS secures the hardware.", lecture.id)
    item = quiz.create_item(
        session,
        concept_id=concept.id,
        segment_id=segment.id,
        question="Who secures the hardware?",
        options=["AWS", "Me", "Both", "Neither"],
        key_index=0,
        cited_start_s=None,
        cited_end_s=None,
        cited_quote="AWS secures the hardware",
        distractor_concepts=[None] * 4,
        status="live",
        review_log=[],
        prompt_version="tutor_note.v1",
        model="fake",
        note_id=note.id,
    )
    return note.id, item.id, lecture.id


def test_f29_asking_for_questions_on_a_note_queues_them_once(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    course = courses.create_course(session, me, "AWS", None, None)
    note = notes.add_note(session, me, course.id, "Glacier is for archives.")
    response = client.post(f"/v1/notes/{note.id}/questions")
    assert response.status_code == 202 and response.json()["status"] == "queued"
    job = jobs.job_for_subject(session, f"note:{note.id}")
    assert job is not None and job.kind == "note_questions"
    assert client.post(f"/v1/notes/{note.id}/questions").json()["status"] == "queued"  # not queued twice
    assert len(jobs.jobs_for_subject(session, f"note:{note.id}")) == 1


def test_f29_a_notes_quiz_has_its_questions_without_answers(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    note_id, item_id, _ = note_with_question(session, me)
    [question] = client.get(f"/v1/notes/{note_id}/quiz").json()
    assert question["item_id"] == str(item_id) and "key_index" not in question
    assert client.get(f"/v1/notes/{note_id}/questions").json() == {"status": "done", "live": 1, "error": None}


def test_f29_note_questions_stay_out_of_the_lectures_own_quiz(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    _, _, lecture_id = note_with_question(session, me)
    assert client.get(f"/v1/lectures/{lecture_id}/quiz").json() == []


def test_f29_answering_a_note_question_says_it_came_from_the_note(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    note_id, item_id, _ = note_with_question(session, me)
    body = {"confidence": "sure", "chosen_index": 0, "seconds_taken": 4.0}
    result = client.post(f"/v1/items/{item_id}/attempts", json=body).json()
    assert result["correct"] is True and result["note_id"] == str(note_id)


def test_f29_someone_elses_note_is_not_found(client: TestClient, session: Session) -> None:
    from vb.accounts.repository import create_learner

    note_id, _, _ = note_with_question(session, create_learner(session).id)
    assert client.post(f"/v1/notes/{note_id}/questions").status_code == 404
    assert client.get(f"/v1/notes/{note_id}/quiz").status_code == 404
