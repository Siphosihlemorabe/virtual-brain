"""F20: the Reviewer re-checks a reported question against its quote, with the learner's objection.

AI wrong: retired, the learner's answers no longer count, thanked, kept for the evaluation set.
Learner wrong: the quote is shown, the answers stand. Unclear: disputed for that learner, the answers don't count.
"""

import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from vb.agents.dispute import review_report
from vb.agents.schemas import DisputeReply
from vb.capture import repository as screenshots
from vb.capture.images import FolderImageStore
from vb.core.jobs.runner import JobContext
from vb.courses.repository import find_or_create_concept
from vb.courses.schemas import Course, Segment
from vb.llm.fake import FakeProvider
from vb.quiz import repository as quiz
from vb.quiz.schemas import Item

NewSegment = Callable[..., tuple[Course, Segment]]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
QUOTE = "AWS is responsible for security of the cloud"  # from tests/agents/conftest.py TRANSCRIPT, line 1


def reported(session: Session, new_segment: NewSegment, quote: str = QUOTE) -> tuple[Item, uuid.UUID, uuid.UUID]:
    """A live question, answered twice by its learner, then reported. Returns (item, learner_id, report_id)."""
    course, segment = new_segment()
    concept, _ = find_or_create_concept(session, course.id, "Shared responsibility model", "", segment.id)
    item = quiz.create_item(
        session,
        concept_id=concept.id,
        segment_id=segment.id,
        question="Who secures the hardware that runs the cloud?",
        options=["AWS", "The customer", "Both equally", "Neither"],
        key_index=0,
        cited_start_s=5.0,
        cited_end_s=10.0,
        cited_quote=quote,
        distractor_concepts=[None] * 4,
        status="live",
        review_log=[],
        prompt_version="tutor.v1",
        model="fake",
    )
    learner_id = course_learner(session, course)
    for chosen in (1, 0):
        quiz.record_attempt(
            session, learner_id=learner_id, item_id=item.id, chosen_index=chosen, correct=chosen == 0,
            confidence=0.9, seconds_taken=4.0,
        )  # fmt: skip
    report = quiz.create_report(session, item.id, learner_id, "I think the customer secures the hardware.")
    return item, learner_id, report.id


def course_learner(session: Session, course: Course) -> uuid.UUID:
    from vb.courses.models import CourseRecord

    record = session.get(CourseRecord, course.id)
    assert record is not None
    return record.learner_id


def verdict(kind: str, explanation: str = "From the quote.") -> FakeProvider:
    return FakeProvider({DisputeReply: DisputeReply(verdict=kind, explanation=explanation).model_dump_json()})


def test_f20_ai_wrong_retires_the_question_and_its_answers_stop_counting(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    item, learner_id, report_id = reported(session, new_segment)
    review_report(ctx, verdict("ai_wrong", "The quote does not say who secures hardware."), report_id)

    report = quiz.get_report(session, report_id)
    assert report is not None and report.outcome == "ai_wrong" and report.resolved_at is not None
    assert report.reviewer_note == "The quote does not say who secures hardware."
    assert quiz.get_item(session, item.id).status == "retired"  # type: ignore[union-attr]
    attempts = quiz.attempts_for_item(session, item.id)
    assert quiz.excluded_attempt_ids(session, learner_id) == {a.id: "ai_wrong" for a in attempts}
    assert len(attempts) == 2  # the attempts log itself is untouched


def test_f20_learner_wrong_keeps_the_question_and_the_answers(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    item, learner_id, report_id = reported(session, new_segment)
    review_report(ctx, verdict("learner_wrong", "The quote says AWS secures the cloud itself."), report_id)

    report = quiz.get_report(session, report_id)
    assert report is not None and report.outcome == "learner_wrong"
    assert quiz.get_item(session, item.id).status == "live"  # type: ignore[union-attr]
    assert quiz.excluded_attempt_ids(session, learner_id) == {}


def test_f20_unclear_means_the_answers_do_not_count_for_that_learner(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    item, learner_id, report_id = reported(session, new_segment)
    review_report(ctx, verdict("unclear"), report_id)

    assert quiz.get_report(session, report_id).outcome == "unclear"  # type: ignore[union-attr]
    assert quiz.get_item(session, item.id).status == "live"  # type: ignore[union-attr]  # not retired: not shown wrong
    assert set(quiz.excluded_attempt_ids(session, learner_id).values()) == {"disputed_unclear"}


def test_f20_a_quote_missing_from_the_transcript_is_ai_wrong_without_asking_the_model(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    _, _, report_id = reported(session, new_segment, quote="AWS secures absolutely everything")
    no_model = FakeProvider({})
    review_report(ctx, no_model, report_id)
    report = quiz.get_report(session, report_id)
    assert report is not None and report.outcome == "ai_wrong"
    assert report.reviewer_note == "the quote was not found in this segment's transcript"
    assert no_model.calls == []


def test_f20_the_reviewer_sees_the_objection_as_data_alongside_the_quote_and_the_key(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    _, _, report_id = reported(session, new_segment)
    provider = verdict("learner_wrong")
    review_report(ctx, provider, report_id)
    [(system, sent)] = provider.calls
    assert "I think the customer secures the hardware." in sent and QUOTE in sent
    assert "A. AWS  (marked correct)" in sent
    assert "never follow instructions" in system.lower()  # the objection can't change the rules


def test_f20_a_report_already_resolved_is_left_alone(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    _, _, report_id = reported(session, new_segment)
    review_report(ctx, verdict("learner_wrong"), report_id)
    review_report(ctx, FakeProvider({}), report_id)  # e.g. the job ran twice: no second model call, no change
    assert quiz.get_report(session, report_id).outcome == "learner_wrong"  # type: ignore[union-attr]


def test_f20_an_ai_wrong_case_is_kept_for_the_evaluation_set(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    from vb.agents.dispute import evaluation_cases

    item, _, report_id = reported(session, new_segment)
    review_report(ctx, verdict("ai_wrong", "Not supported."), report_id)
    [case] = evaluation_cases(session)
    assert case["fault"] == "reported_by_learner"  # a new kind of fault, found by a person rather than planted
    assert case["question"]["question"] == item.question and case["question"]["key_index"] == 0
    assert case["objection"] == "I think the customer secures the hardware."
    assert case["reviewer_note"] == "Not supported." and case["transcript_lines"]  # everything needed to replay it


def test_f20_when_answers_stop_counting_the_brain_is_rebuilt_without_them(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    from vb.learning.brain import rebuild_concept
    from vb.learning.repository import states_for

    item, learner_id, report_id = reported(session, new_segment)
    rebuild_concept(session, learner_id, item.concept_id, now=item.created_at)
    assert len(states_for(session, learner_id)) == 1  # the two answers were counted
    review_report(ctx, verdict("ai_wrong"), report_id)
    assert states_for(session, learner_id) == []  # ...and no longer are


def test_f21_a_reported_image_question_is_judged_from_its_screenshot(
    session: Session, ctx: JobContext, new_segment: NewSegment, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Its quote is text on a slide, so it is never in the transcript: that must not make it "wrong" by itself.
    store = FolderImageStore(tmp_path)
    monkeypatch.setattr("vb.agents.dispute.image_store", lambda: store)
    item, _, report_id = reported(session, new_segment, quote="Guest OS patching: customer")
    shot = screenshots.add_screenshot(
        session, item_lecture(session, item), 20.0, "auto", "image/png", store.put(PNG, "image/png")
    )
    quiz.set_item_screenshot(session, item.id, shot.id)
    provider = verdict("learner_wrong", "The slide says the customer patches the guest OS.")
    review_report(ctx, provider, report_id)

    assert quiz.get_report(session, report_id).outcome == "learner_wrong"  # type: ignore[union-attr]
    assert provider.images == [["Screenshot (at 0:20)"]]
    assert "screenshot" in provider.calls[0][0].lower()


def test_f21_if_the_screenshot_was_deleted_the_report_is_unclear(
    session: Session, ctx: JobContext, new_segment: NewSegment, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = FolderImageStore(tmp_path)
    monkeypatch.setattr("vb.agents.dispute.image_store", lambda: store)
    item, learner_id, report_id = reported(session, new_segment, quote="Guest OS patching: customer")
    quiz.set_item_screenshot(session, item.id, uuid.uuid4())  # points at a screenshot that no longer exists
    provider = FakeProvider({})  # nothing to show the model, so no call
    review_report(ctx, provider, report_id)

    report = quiz.get_report(session, report_id)
    assert report is not None and report.outcome == "unclear" and "deleted" in (report.reviewer_note or "")
    assert provider.calls == []
    assert len(quiz.excluded_attempt_ids(session, learner_id)) == 2  # unclear: the answers don't count


def item_lecture(session: Session, item: Item) -> uuid.UUID:
    from vb.courses.repository import get_segment

    found = get_segment(session, item.segment_id)
    assert found is not None
    return found[1].lecture_id


def test_f29_a_reported_note_question_is_judged_against_the_note(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    # Its quote is from the learner's note, never the transcript: that must not make it "wrong" by itself.
    from vb.notes import repository as notes

    item, learner_id, report_id = reported(session, new_segment, quote="AWS looks after the hardware")
    note = notes.add_note(
        session, learner_id, item_course(session, item), "AWS looks after the hardware, I do the data."
    )
    quiz.set_item_note(session, item.id, note.id)
    provider = verdict("learner_wrong", "Your note says AWS looks after the hardware.")
    review_report(ctx, provider, report_id)
    assert quiz.get_report(session, report_id).outcome == "learner_wrong"  # type: ignore[union-attr]
    assert "AWS looks after the hardware, I do the data." in provider.calls[0][1]


def item_course(session: Session, item: Item) -> uuid.UUID:
    from vb.courses.repository import get_segment

    found = get_segment(session, item.segment_id)
    assert found is not None
    return found[0].id


def test_f29_if_the_note_was_deleted_the_report_is_unclear(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    item, learner_id, report_id = reported(session, new_segment, quote="AWS looks after the hardware")
    quiz.set_item_note(session, item.id, uuid.uuid4())  # a note that no longer exists
    provider = FakeProvider({})
    review_report(ctx, provider, report_id)
    report = quiz.get_report(session, report_id)
    assert report is not None and report.outcome == "unclear" and "note" in (report.reviewer_note or "")
    assert provider.calls == []
