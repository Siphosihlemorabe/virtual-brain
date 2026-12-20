"""F27: the learner's goal reaches the Planner and the Tutor (new prompt versions), so a certificate gets exam-style
scenario questions and a skill gets practical ones. The goal is only ever text for the model."""

from collections.abc import Callable
from datetime import date

from sqlalchemy.orm import Session

from vb.agents.goals import goal_text
from vb.agents.pipeline import process_segment_handler
from vb.agents.schemas import BlindSolveReply, DraftQuestion, PlannerReply, ProposedConcept, TutorReply
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import run_job
from vb.courses.repository import set_goal
from vb.courses.schemas import Course, Goal, Segment
from vb.llm.fake import FakeProvider
from vb.quiz.repository import items_for_segment

NewSegment = Callable[..., tuple[Course, Segment]]
SHARED = "Shared responsibility model"
QUESTION = DraftQuestion(
    concept=SHARED,
    question="Who secures the hardware that runs the cloud?",
    options=["AWS", "The customer", "Both equally", "Neither"],
    key_index=0,
    quote="AWS is responsible for security of the cloud: the hardware, the network and the facilities",
    option_concepts=[None] * 4,
)


def run(session: Session, segment: Segment) -> FakeProvider:
    provider = FakeProvider(
        {
            PlannerReply: PlannerReply(
                concepts=[
                    ProposedConcept(name=SHARED, summary="Who secures what.", lines=[1, 2], task_statement="2.1")
                ],
                prerequisites=[],
            ).model_dump_json(),
            TutorReply: TutorReply(questions=[QUESTION]).model_dump_json(),
            BlindSolveReply: BlindSolveReply(answer="D", supported=["D"], reason="Quote.").model_dump_json(),
        }
    )
    job = jobs.enqueue(session, "process_segment", {"segment_id": str(segment.id)})
    run_job(session, job.id, {"process_segment": process_segment_handler(provider, shuffle=lambda n: [3, 2, 1, 0])})
    return provider


def test_f27_the_goal_is_written_out_plainly_for_the_model() -> None:
    certificate = Goal(topic="AWS Cloud Practitioner", reason="certificate", target_date=date(2027, 2, 1), level="new")
    assert goal_text(certificate, "CLF-C02") == (
        "Certificate: AWS Cloud Practitioner (exam outline CLF-C02), exam on 2027-02-01. Starting level: new to it."
    )
    skill = Goal(topic="Python for data analysis", reason="skill", target_date=None, level="some")
    assert goal_text(skill, None) == "Skill: Python for data analysis. Starting level: some experience."
    assert goal_text(None, None) == "No goal given."


def test_f27_the_planner_and_the_tutor_are_told_the_goal(session: Session, new_segment: NewSegment) -> None:
    course, segment = new_segment()
    set_goal(
        session,
        course.id,
        {"topic": "AWS Cloud Practitioner", "reason": "certificate", "target_date": None, "level": "new"},
    )
    provider = run(session, segment)
    planner_prompt, tutor_prompt = provider.calls[0][1], provider.calls[1][1]
    assert "Certificate: AWS Cloud Practitioner" in planner_prompt
    assert "Certificate: AWS Cloud Practitioner" in tutor_prompt
    assert "scenario" in provider.calls[1][0].lower()  # the Tutor's rules say how a certificate goal changes questions
    [item] = items_for_segment(session, segment.id)
    assert item.prompt_version == "tutor.v3"


def test_f27_without_a_goal_the_prompts_say_so(session: Session, new_segment: NewSegment) -> None:
    _, segment = new_segment()
    provider = run(session, segment)
    assert "No goal given." in provider.calls[0][1] and "No goal given." in provider.calls[1][1]
