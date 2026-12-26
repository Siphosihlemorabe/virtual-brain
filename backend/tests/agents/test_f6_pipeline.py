"""F4-F6 end to end: one segment through the job runner. Planner → Tutor → Reviewer → fix once → re-check."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from vb.agents.pipeline import process_segment_handler
from vb.agents.schemas import (
    BlindSolveReply,
    DraftQuestion,
    PlannerReply,
    ProposedConcept,
    TutorFixReply,
    TutorReply,
)
from vb.core.config import get_settings
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import run_job
from vb.core.jobs.schemas import Job
from vb.courses.schemas import Course, Segment
from vb.llm import repository as llm_calls
from vb.llm.fake import FakeProvider
from vb.llm.service import model_for
from vb.quiz.repository import items_for_segment
from vb.quiz.schemas import Item

NewSegment = Callable[..., tuple[Course, Segment]]


def reverse(n: int) -> list[int]:
    return list(range(n))[::-1]  # options shown last-first to the blind solve: original option 0 is letter D


PLAN = PlannerReply(
    concepts=[
        ProposedConcept(
            name="Shared responsibility model", summary="Who secures what.", lines=[0, 1, 3], task_statement="2.1"
        )
    ],
    prerequisites=[],
)
ASK = "Under the shared responsibility model, who secures {}?"
OPTIONS = ["AWS", "The customer", "Both equally", "Neither"]
SHARED = "Shared responsibility model"

Q1_GOOD = DraftQuestion(
    concept=SHARED,
    question=ASK.format("the hardware that runs the cloud"),
    options=OPTIONS,
    key_index=0,
    quote="AWS is responsible for security of the cloud: the hardware, the network and the facilities",
    option_concepts=[None] * 4,
)
Q2_PARAPHRASED = DraftQuestion(  # the quote was never said like this
    concept=SHARED,
    question=ASK.format("your data"),
    options=OPTIONS,
    key_index=1,
    quote="Customers must protect the data they put in the cloud",
    option_concepts=[None] * 4,
)
Q2_FIXED = Q2_PARAPHRASED.model_copy(
    update={"quote": "You are responsible for security in the cloud, such as your data"}
)
Q3_WRONG_KEY = DraftQuestion(  # the key says the customer secures the facilities: wrong
    concept=SHARED,
    question=ASK.format("the facilities"),
    options=OPTIONS,
    key_index=1,
    quote="AWS is responsible for security of the cloud: the hardware, the network and the facilities",
    option_concepts=[None] * 4,
)


def blind(letter: str) -> str:
    return BlindSolveReply(answer=letter, supported=[letter], reason="From the quote.").model_dump_json()


def scripted_run() -> FakeProvider:
    """The model's side of the whole conversation, in the order the pipeline asks."""
    return FakeProvider(
        {
            PlannerReply: PLAN.model_dump_json(),
            TutorReply: TutorReply(questions=[Q1_GOOD, Q2_PARAPHRASED, Q3_WRONG_KEY]).model_dump_json(),
            BlindSolveReply: [
                blind("D"),  # q1: AWS, the key
                blind("C"),  # q2 after its fix: "The customer", the key (q2's first version never reached the model)
                blind("D"),  # q3: AWS, but the Tutor's key says the customer
                blind("D"),  # q3 after its fix: still AWS
            ],
            TutorFixReply: [
                TutorFixReply(question=Q2_FIXED, what_changed="Quoted the transcript word for word.").model_dump_json(),
                TutorFixReply(question=Q3_WRONG_KEY, what_changed="Reworded the question.").model_dump_json(),
            ],
        }
    )


def stored(session: Session, segment: Segment) -> tuple[Item, Item, Item]:
    """The three stored questions as q1, q2, q3 (looked up by text: rows written in one clock tick share a time)."""
    by_question = {item.question: item for item in items_for_segment(session, segment.id)}
    return by_question[Q1_GOOD.question], by_question[Q2_FIXED.question], by_question[Q3_WRONG_KEY.question]


def run(session: Session, segment: Segment, provider: FakeProvider) -> Job:
    job = jobs.enqueue(session, "process_segment", {"segment_id": str(segment.id)})
    run_job(session, job.id, {"process_segment": process_segment_handler(provider, shuffle=reverse)})
    done = jobs.get_job(session, job.id)
    assert done is not None
    return done


def test_f6_a_segment_becomes_live_questions_with_a_logged_flag_fix_and_recheck(
    session: Session, new_segment: NewSegment
) -> None:
    _, segment = new_segment()
    provider = scripted_run()
    job = run(session, segment, provider)
    assert job.status == "done"

    q1, q2, q3 = stored(session, segment)
    assert [q.status for q in (q1, q2, q3)] == ["live", "live", "dropped"]
    assert q2.cited_quote == Q2_FIXED.quote and (q2.cited_start_s, q2.cited_end_s) == (15.0, 20.0)

    messages = [(line.agent, line.kind, line.message) for line in jobs.logs_for(session, job.id)]
    q2_story = [m for m in messages if "q2" in m[2]]
    assert q2_story == [
        ("Reviewer", "flag", "FLAG q2: the quote was not found in this segment's transcript"),
        ("Tutor", "fix", "fix q2: Quoted the transcript word for word."),
        ("Reviewer", "recheck", "re-check q2: passed"),
    ]
    assert (
        "Reviewer",
        "recheck",
        "re-check q3: still failing (the blind solve chose 'AWS', not the key 'The customer'; the quote does not "
        "support the key; the quote also supports 'AWS'); dropped",
    ) in messages
    assert messages[-1] == (
        "Orchestrator",
        "info",
        "3 questions: 2 live (1 corrected by the Reviewer), 1 dropped",
    )


def test_f5_every_question_records_who_wrote_it_and_why_it_passed_or_failed(
    session: Session, new_segment: NewSegment
) -> None:
    _, segment = new_segment()
    run(session, segment, scripted_run())
    q1, q2, _ = stored(session, segment)
    settings = get_settings()
    assert (q1.prompt_version, q1.model) == ("tutor.v3", model_for("tutor", settings))
    assert (q2.prompt_version, q2.model) == ("tutor_fix.v3", model_for("tutor_fix", settings))  # the fixed version
    assert [entry["step"] for entry in q2.review_log] == ["flag", "fix", "recheck"]
    assert q1.review_log == [{"step": "check", "passed": True, "problems": []}]


def test_f6_every_model_call_is_recorded_against_the_job(session: Session, new_segment: NewSegment) -> None:
    _, segment = new_segment()
    job = run(session, segment, scripted_run())
    prompts = sorted(call.prompt_id for call in llm_calls.calls_for_job(session, job.id))
    # 1 Planner + 1 Tutor + 4 blind solves + 2 fixes; q2's first version failed in code, so no model call
    assert prompts == ["planner"] + ["reviewer_blind"] * 4 + ["tutor"] + ["tutor_fix"] * 2


def test_f6_running_a_segment_again_changes_nothing(session: Session, new_segment: NewSegment) -> None:
    _, segment = new_segment()
    run(session, segment, scripted_run())
    again = FakeProvider({})  # a retry must not ask the model anything
    job = run(session, segment, again)
    assert job.status == "done" and again.calls == []
    assert len(items_for_segment(session, segment.id)) == 3
    assert [line.message for line in jobs.logs_for(session, job.id)] == [
        "questions were already written for this segment; nothing to do"
    ]


def test_f4_a_segment_that_teaches_nothing_gets_no_questions(session: Session, new_segment: NewSegment) -> None:
    _, segment = new_segment()
    provider = FakeProvider({PlannerReply: PlannerReply(concepts=[], prerequisites=[]).model_dump_json()})
    job = run(session, segment, provider)
    assert job.status == "done" and items_for_segment(session, segment.id) == []
    assert jobs.logs_for(session, job.id)[-1].message == "no concepts taught in this segment, so no questions"


def test_f6_a_model_failure_fails_the_job_but_keeps_the_record_of_the_failed_call(
    session: Session, new_segment: NewSegment
) -> None:
    _, segment = new_segment()
    provider = FakeProvider({PlannerReply: PLAN.model_dump_json()})  # no Tutor reply: the Tutor's call fails
    job = run(session, segment, provider)
    assert job.status == "queued" and job.error is not None  # it will be retried (step 4)
    calls = llm_calls.calls_for_job(session, job.id)
    assert sorted((c.prompt_id, c.ok) for c in calls) == [("planner", True), ("tutor", False)]
    assert items_for_segment(session, segment.id) == []
