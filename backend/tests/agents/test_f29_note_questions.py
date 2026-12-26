"""F29: "Quiz me on my notes". The Tutor writes questions from a note; the Reviewer checks each quote is in that note
and solves it from the quote alone; questions cite the note and test concepts the course already has."""

import uuid
from collections.abc import Callable

from sqlalchemy.orm import Session

from vb.agents.note_questions import note_questions_handler
from vb.agents.schemas import BlindSolveReply, DraftQuestion, TutorReply
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import run_job
from vb.courses.repository import find_or_create_concept
from vb.courses.schemas import Course, Segment
from vb.llm.fake import FakeProvider
from vb.notes import repository as notes
from vb.quiz.repository import items_for_note

NewSegment = Callable[..., tuple[Course, Segment]]
NOTE = "Shared responsibility: AWS secures the hardware.\nI secure my data and who can access it."
CONCEPT = "Shared responsibility model"


def question(quote: str, concept: str = CONCEPT) -> DraftQuestion:
    return DraftQuestion(
        concept=concept,
        question="Who secures the hardware?",
        options=["AWS", "Me", "Both", "Neither"],
        key_index=0,
        quote=quote,
        option_concepts=[None] * 4,
    )


def blind(letter: str) -> str:
    return BlindSolveReply(answer=letter, supported=[letter], reason="From the quote.").model_dump_json()


def setup(session: Session, new_segment: NewSegment, at_s: float | None = 42.0) -> tuple[uuid.UUID, uuid.UUID, Segment]:
    course, segment = new_segment()
    concept, _ = find_or_create_concept(session, course.id, CONCEPT, "Who secures what.", segment.id)
    note = notes.add_note(session, course_learner(session, course), course.id, NOTE, segment.lecture_id, at_s)
    return note.id, concept.id, segment


def course_learner(session: Session, course: Course) -> uuid.UUID:
    from vb.courses.repository import course_owner

    owner = course_owner(session, course.id)
    assert owner is not None
    return owner


def run(session: Session, note_id: uuid.UUID, provider: FakeProvider) -> None:
    job = jobs.enqueue(session, "note_questions", {"note_id": str(note_id)})
    run_job(session, job.id, {"note_questions": note_questions_handler(provider, shuffle=lambda n: list(range(n)))})


def test_f29_a_question_from_a_note_cites_the_note_and_is_solved_from_its_quote(
    session: Session, new_segment: NewSegment
) -> None:
    note_id, concept_id, segment = setup(session, new_segment)
    provider = FakeProvider(
        {
            TutorReply: TutorReply(questions=[question("AWS secures the hardware")]).model_dump_json(),
            BlindSolveReply: blind("A"),
        }
    )
    run(session, note_id, provider)

    [item] = items_for_note(session, note_id)
    assert (item.status, item.note_id, item.concept_id) == ("live", note_id, concept_id)
    assert item.segment_id == segment.id  # where the concept was first taught
    assert (item.cited_quote, item.cited_start_s) == ("AWS secures the hardware", 42.0)  # the note's moment
    assert NOTE.splitlines()[0] in provider.calls[0][1]  # the Tutor read the note
    assert "AWS secures the hardware" in provider.calls[1][1]  # the blind solve saw the quote, not the key
    assert item.prompt_version.startswith("tutor_note.v")


def test_f29_a_quote_that_isnt_in_the_note_is_dropped(session: Session, new_segment: NewSegment) -> None:
    note_id, _, _ = setup(session, new_segment)
    provider = FakeProvider({TutorReply: TutorReply(questions=[question("AWS buys the servers")]).model_dump_json()})
    run(session, note_id, provider)
    [item] = items_for_note(session, note_id)
    assert item.status == "dropped" and len(provider.calls) == 1  # no blind solve for a quote that isn't there


def test_f29_a_question_about_a_concept_the_course_doesnt_have_is_not_kept(
    session: Session, new_segment: NewSegment
) -> None:
    note_id, _, _ = setup(session, new_segment)
    reply = TutorReply(questions=[question("AWS secures the hardware", concept="Quantum computing")])
    run(session, note_id, FakeProvider({TutorReply: reply.model_dump_json()}))
    assert items_for_note(session, note_id) == []


def test_f29_a_course_with_no_concepts_yet_gets_no_questions(session: Session, new_segment: NewSegment) -> None:
    course, segment = new_segment()
    note = notes.add_note(session, course_learner(session, course), course.id, NOTE)
    provider = FakeProvider({})
    run(session, note.id, provider)
    assert items_for_note(session, note.id) == [] and provider.calls == []
