"""F5: the Tutor writes 2-3 questions per segment from the transcript and the segment's concepts."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from vb.agents.schemas import DraftQuestion, TutorFixReply, TutorReply
from vb.agents.tutor import MAX_QUESTIONS, fix_question, write_questions
from vb.core.jobs.runner import JobContext
from vb.courses.repository import find_or_create_concept
from vb.courses.schemas import Course, Segment
from vb.llm.fake import FakeProvider

NewSegment = Callable[..., tuple[Course, Segment]]
ReadLog = Callable[[JobContext], list[tuple[str, str, str]]]

QUESTION = DraftQuestion(
    concept="Shared responsibility model",
    question="Who secures the hardware that runs the cloud?",
    options=["AWS", "The customer", "Both equally", "Neither"],
    key_index=0,
    quote="AWS is responsible for security of the cloud",
    option_concepts=[None, None, None, None],
)


def test_f5_the_tutor_gets_plain_lines_this_segments_concepts_and_the_others(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    course, segment = new_segment()
    shared, _ = find_or_create_concept(
        session, course.id, "Shared responsibility model", "Who secures what.", segment.id
    )
    ec2, _ = find_or_create_concept(session, course.id, "Amazon EC2", "Virtual servers.", segment.id)
    provider = FakeProvider({TutorReply: TutorReply(questions=[QUESTION, QUESTION]).model_dump_json()})

    questions, maker = write_questions(ctx, provider, segment, [shared], [shared, ec2])
    assert questions == [QUESTION, QUESTION]
    assert maker[0] == "tutor.v2"  # the version really used, for storing with each question
    [(_, sent)] = provider.calls
    # No line numbers or times, so a quote copied from the transcript is only words that were said.
    assert "\nAWS is responsible for security of the cloud:\n" in sent and "00:05" not in sent
    assert "- Shared responsibility model: Who secures what." in sent
    assert "- Amazon EC2" in sent  # other concepts, for wrong options that reveal confusions


def test_f5_more_than_three_questions_are_cut_to_three(
    session: Session, ctx: JobContext, new_segment: NewSegment, read_log: ReadLog
) -> None:
    course, segment = new_segment()
    shared, _ = find_or_create_concept(session, course.id, "Shared responsibility model", "", segment.id)
    provider = FakeProvider({TutorReply: TutorReply(questions=[QUESTION] * 5).model_dump_json()})

    questions, _ = write_questions(ctx, provider, segment, [shared], [shared])
    assert len(questions) == MAX_QUESTIONS == 3
    assert ("Tutor", "info", "wrote 5 questions; keeping the first 3") in read_log(ctx)


def test_f6_a_fix_request_carries_the_question_and_the_reviewers_reasons(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    course, segment = new_segment()
    shared, _ = find_or_create_concept(session, course.id, "Shared responsibility model", "", segment.id)
    reply = TutorFixReply(question=QUESTION, what_changed="Quoted the transcript word for word.")
    provider = FakeProvider({TutorFixReply: reply.model_dump_json()})

    problems = ["the quote was not found in this segment's transcript"]
    fixed, maker = fix_question(ctx, provider, segment, [shared], QUESTION, problems)
    assert fixed == reply and maker[0] == "tutor_fix.v2"
    [(_, sent)] = provider.calls
    assert "- the quote was not found in this segment's transcript" in sent
    assert QUESTION.question in sent and '"key_index":0' in sent  # the Tutor sees its own key: it wrote it
