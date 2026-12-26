"""F28: after a captured lecture's first segment, the model scores how well it fits what the course has taught; code
decides, and stores the judgement on the lecture. Nothing moves here: the learner decides."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from vb.agents.pipeline import process_segment_handler
from vb.agents.schemas import BlindSolveReply, CourseFitReply, PlannerReply, ProposedConcept, TutorReply
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import run_job
from vb.courses import repository as courses
from vb.courses.schemas import Course, Segment
from vb.courses.transcripts import Cue
from vb.llm.fake import FakeProvider

NewSegment = Callable[..., tuple[Course, Segment]]


def captured_lecture(session: Session, course: Course, known: int) -> Segment:
    """A course that already knows `known` concepts, and a newly captured lecture in it; returns its first segment."""
    old = courses.create_lecture(session, course.id, "Earlier", "vtt", [[Cue(0, 5, "Earlier lecture.")]])
    [old_segment] = courses.segments_for(session, old.id)
    for n in range(known):
        courses.find_or_create_concept(session, course.id, f"AWS topic {n}", "", old_segment.id)
    lecture = courses.create_lecture(session, course.id, "Live", "capture", [[Cue(0, 5, "A Python list holds items.")]])
    return courses.segments_for(session, lecture.id)[0]


def run(session: Session, segment: Segment, fit: float) -> FakeProvider:
    provider = FakeProvider(
        {
            PlannerReply: PlannerReply(
                concepts=[ProposedConcept(name="Python list", summary="Holds items.", lines=[0], task_statement=None)],
                prerequisites=[],
            ).model_dump_json(),
            CourseFitReply: CourseFitReply(fit=fit, reason="This is about Python, not AWS.").model_dump_json(),
            TutorReply: TutorReply(questions=[]).model_dump_json(),
            BlindSolveReply: BlindSolveReply(answer="A", supported=["A"], reason="-").model_dump_json(),
        }
    )
    job = jobs.enqueue(session, "process_segment", {"segment_id": str(segment.id)})
    run_job(session, job.id, {"process_segment": process_segment_handler(provider)})
    return provider


def test_f28_a_lecture_that_doesnt_fit_is_marked_to_ask_the_learner(session: Session, new_segment: NewSegment) -> None:
    course, _ = new_segment()
    segment = captured_lecture(session, course, known=10)
    provider = run(session, segment, fit=0.1)
    lecture = courses.get_lecture(session, segment.lecture_id)
    assert lecture is not None and lecture.fit is not None
    assert (lecture.fit.status, lecture.fit.score, lecture.fit.reason) == (
        "asked",
        0.1,
        "This is about Python, not AWS.",
    )
    assert courses.lecture_course_id(session, segment.lecture_id) == course.id  # nothing moved
    assert "AWS topic 3" in provider.calls[1][1]  # the model saw what the course has taught


def test_f28_a_lecture_that_fits_is_just_noted(session: Session, new_segment: NewSegment) -> None:
    course, _ = new_segment()
    segment = captured_lecture(session, course, known=12)
    run(session, segment, fit=0.8)
    lecture = courses.get_lecture(session, segment.lecture_id)
    assert lecture is not None and lecture.fit is not None and lecture.fit.status == "fits"


def test_f28_a_young_course_is_not_judged(session: Session, new_segment: NewSegment) -> None:
    course, _ = new_segment()
    segment = captured_lecture(session, course, known=3)
    provider = run(session, segment, fit=0.1)
    lecture = courses.get_lecture(session, segment.lecture_id)
    assert lecture is not None and lecture.fit is None
    assert all("CourseFit" not in str(call) for call in provider.calls)
