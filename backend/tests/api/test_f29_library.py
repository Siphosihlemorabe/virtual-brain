"""F29 through the API: the course library, practice per section, and plain-text search. Research §12.4: the library
starts from practice ("Test yourself"), and holds the material as sources, not as something to reread."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.capture import repository as capture
from vb.courses import repository as courses
from vb.courses import skeletons
from vb.courses.transcripts import Cue
from vb.notes import repository as notes
from vb.quiz import repository as quiz


@pytest.fixture
def me(client: TestClient) -> uuid.UUID:
    return uuid.UUID(client.get("/v1/me").json()["id"])


class Library:
    """A CLF-C02 course: one lecture with two segments, two concepts (Compute in domain 3, Glacier outside the outline),
    a slide in the first segment, a note on the lecture and one on the course, and a live question per concept."""

    def __init__(self, session: Session, learner_id: uuid.UUID, outline: bool = True) -> None:
        for data in skeletons.load_all():
            courses.ensure_exam_skeleton(session, data)
        skeleton = courses.skeleton_id_for(session, "CLF-C02") if outline else None
        self.course = courses.create_course(session, learner_id, "AWS", None, skeleton).id
        lecture = courses.create_lecture(
            session,
            self.course,
            "Compute and storage",
            "capture",
            [[Cue(0, 5, "EC2 gives you virtual servers.")], [Cue(300, 305, "Glacier keeps archives cheaply.")]],
        )
        self.lecture = lecture.id
        first, second = courses.segments_for(session, lecture.id)
        tasks = {t.code: t.id for t in courses.task_statements_for_course(session, self.course)}
        self.compute = courses.find_or_create_concept(
            session, self.course, "Compute", "Virtual servers.", first.id, tasks.get("3.3")
        )[0].id
        self.glacier = courses.find_or_create_concept(session, self.course, "Glacier", "Archives.", second.id)[0].id
        self.slide = capture.add_screenshot(session, lecture.id, 3.0, "auto", "image/png", "b" * 32 + ".png").id
        capture.set_reading(session, self.slide, "video", "EC2 instance types: general purpose, compute optimised")
        notes.add_note(session, learner_id, self.course, "Glacier retrieval takes hours.", lecture.id, 301.0)
        notes.add_note(session, learner_id, self.course, "Book the exam for March.")
        for concept, segment in ((self.compute, first), (self.glacier, second)):
            quiz.create_item(
                session,
                concept_id=concept,
                segment_id=segment.id,
                question=f"Question on {concept}?",
                options=["a", "b", "c", "d"],
                key_index=0,
                cited_start_s=None,
                cited_end_s=None,
                cited_quote="x",
                distractor_concepts=[None] * 4,
                status="live",
                review_log=[],
                prompt_version="tutor.v3",
                model="fake",
            )


def get(client: TestClient, path: str) -> Any:
    return client.get(path).json()


def test_f29_the_library_is_grouped_by_exam_domain_with_its_material(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    lib = Library(session, me)
    body = get(client, f"/v1/courses/{lib.course}/library")
    assert body["grouped_by"] == "domain"
    [technology, outside] = body["sections"]  # only sections that have concepts
    assert (technology["key"], technology["title"], technology["weight"]) == (
        "3",
        "Cloud Technology and Services",
        0.34,
    )
    assert [c["name"] for c in technology["concepts"]] == ["Compute"]
    assert technology["passages"][0]["text"].startswith("EC2 gives you virtual servers")
    assert technology["passages"][0]["at_s"] == 0.0
    assert [s["id"] for s in technology["slides"]] == [str(lib.slide)]
    assert technology["questions"] == 1
    assert outside["title"] == "Outside the exam outline" and [c["name"] for c in outside["concepts"]] == ["Glacier"]
    assert [n["text"] for n in outside["notes"]] == ["Glacier retrieval takes hours."]  # a note on that lecture
    assert [n["text"] for n in body["course_notes"]] == ["Book the exam for March."]


def test_f29_without_an_outline_the_library_is_grouped_by_concept(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    lib = Library(session, me, outline=False)
    body = get(client, f"/v1/courses/{lib.course}/library")
    assert body["grouped_by"] == "concept"
    assert [s["title"] for s in body["sections"]] == ["Compute", "Glacier"]


def test_f29_test_yourself_gives_that_sections_questions_without_answers(
    client: TestClient, session: Session, me: uuid.UUID
) -> None:
    lib = Library(session, me)
    by_domain = get(client, f"/v1/courses/{lib.course}/practice?domain=3")
    assert [q["question"] for q in by_domain] == [f"Question on {lib.compute}?"] and "key_index" not in by_domain[0]
    by_concept = get(client, f"/v1/courses/{lib.course}/practice?concept={lib.glacier}")
    assert [q["question"] for q in by_concept] == [f"Question on {lib.glacier}?"]


def test_f29_search_finds_transcripts_notes_and_slide_text(client: TestClient, session: Session, me: uuid.UUID) -> None:
    lib = Library(session, me)
    found = get(client, f"/v1/courses/{lib.course}/search?q=glacier")
    assert {(r["kind"], r["at_s"]) for r in found} == {("transcript", 300.0), ("note", 301.0)}
    [slide] = get(client, f"/v1/courses/{lib.course}/search?q=COMPUTE optimised")
    assert (slide["kind"], slide["at_s"], slide["lecture_title"]) == ("slide", 3.0, "Compute and storage")
    assert client.get(f"/v1/courses/{lib.course}/search?q=a").status_code == 422  # too short to mean anything


def test_f29_another_learners_library_is_not_found(client: TestClient, session: Session) -> None:
    lib = Library(session, create_learner(session).id)
    for path in ("library", "practice?domain=3", "search?q=glacier"):
        assert client.get(f"/v1/courses/{lib.course}/{path}").status_code == 404
