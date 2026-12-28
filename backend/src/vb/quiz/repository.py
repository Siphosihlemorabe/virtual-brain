"""The only code that reads or writes the quiz tables (rule P2). Functions never commit."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from vb.core.db import delete_ids, utcnow
from vb.quiz.models import (
    AttemptExclusionRecord,
    AttemptRecord,
    CourseQuizAnswerRecord,
    ExplanationRecord,
    ItemRecord,
    ItemReportRecord,
)
from vb.quiz.schemas import Attempt, ConceptAttempt, DisputeRate, Explanation, Item, ItemReport


def create_item(
    session: Session,
    *,
    concept_id: uuid.UUID,
    segment_id: uuid.UUID,
    question: str,
    options: list[str],
    key_index: int,
    cited_start_s: float | None,
    cited_end_s: float | None,
    cited_quote: str,
    distractor_concepts: list[uuid.UUID | None],
    status: str,
    review_log: list[dict[str, Any]],
    prompt_version: str,
    model: str,
    screenshot_id: uuid.UUID | None = None,
    note_id: uuid.UUID | None = None,
    planted: dict[str, str] | None = None,
) -> Item:
    record = ItemRecord(
        concept_id=concept_id,
        segment_id=segment_id,
        question=question,
        options=options,
        key_index=key_index,
        cited_start_s=cited_start_s,
        cited_end_s=cited_end_s,
        cited_quote=cited_quote,
        distractor_concepts=[str(c) if c else None for c in distractor_concepts],  # JSON has no UUID type
        status=status,
        review_log=review_log,
        prompt_version=prompt_version,
        model=model,
        screenshot_id=screenshot_id,
        note_id=note_id,
        planted=planted,
    )
    session.add(record)
    session.flush()
    return Item.model_validate(record)


def items_for_segment(session: Session, segment_id: uuid.UUID) -> list[Item]:
    """Every question made from a segment, whatever its status."""
    stmt = select(ItemRecord).where(ItemRecord.segment_id == segment_id).order_by(ItemRecord.created_at)
    return [Item.model_validate(r) for r in session.scalars(stmt)]


def live_counts_by_concept(session: Session, concept_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """How many live questions each concept has (concepts with none are left out)."""
    if not concept_ids:
        return {}
    stmt = (
        select(ItemRecord.concept_id, func.count())
        .where(ItemRecord.concept_id.in_(concept_ids), ItemRecord.status == "live", ItemRecord.planted.is_(None))
        .group_by(ItemRecord.concept_id)
    )
    return {concept_id: count for concept_id, count in session.execute(stmt)}


def get_item(session: Session, item_id: uuid.UUID) -> Item | None:
    record = session.get(ItemRecord, item_id)
    return Item.model_validate(record) if record else None


def item_ids_for_segments(session: Session, segment_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Every question made from these segments, whatever its status."""
    if not segment_ids:
        return []
    return list(session.scalars(select(ItemRecord.id).where(ItemRecord.segment_id.in_(segment_ids))))


def live_items_for_segments(session: Session, segment_ids: list[uuid.UUID]) -> list[Item]:
    """The questions ready for the quiz, from these segments, grouped by segment in the order given."""
    if not segment_ids:
        return []
    stmt = select(ItemRecord).where(
        ItemRecord.segment_id.in_(segment_ids),
        ItemRecord.status == "live",
        ItemRecord.note_id.is_(None),
        ItemRecord.planted.is_(None),
    )  # questions from notes (F29) and "Spot the error" (F19) have their own rounds, not the lecture's quiz
    by_segment: dict[uuid.UUID, list[Item]] = {}
    for record in session.scalars(stmt.order_by(ItemRecord.created_at)):
        by_segment.setdefault(record.segment_id, []).append(Item.model_validate(record))
    return [item for segment_id in segment_ids for item in by_segment.get(segment_id, [])]


def record_attempt(
    session: Session,
    *,
    learner_id: uuid.UUID,
    item_id: uuid.UUID,
    chosen_index: int,
    correct: bool,
    confidence: float,
    seconds_taken: float,
    answered_at: datetime | None = None,  # now, unless given (tests and imports use an injected clock)
) -> Attempt:
    """Add an answer to the attempts log. There is deliberately no function to change or delete one."""
    record = AttemptRecord(
        learner_id=learner_id,
        item_id=item_id,
        chosen_index=chosen_index,
        correct=correct,
        confidence=confidence,
        seconds_taken=seconds_taken,
        answered_at=answered_at or utcnow(),
    )
    session.add(record)
    session.flush()
    return Attempt.model_validate(record)


def attempts_for_item(session: Session, item_id: uuid.UUID) -> list[Attempt]:
    stmt = select(AttemptRecord).where(AttemptRecord.item_id == item_id).order_by(AttemptRecord.answered_at)
    return [Attempt.model_validate(r) for r in session.scalars(stmt)]


# ---------------------------------------------------------------- reports (F20)


def create_report(session: Session, item_id: uuid.UUID, learner_id: uuid.UUID, reason: str | None) -> ItemReport:
    record = ItemReportRecord(item_id=item_id, learner_id=learner_id, reason=reason, outcome="pending")
    session.add(record)
    session.flush()
    return ItemReport.model_validate(record)


def get_report(session: Session, report_id: uuid.UUID) -> ItemReport | None:
    record = session.get(ItemReportRecord, report_id)
    return ItemReport.model_validate(record) if record else None


def resolve_report(session: Session, report_id: uuid.UUID, outcome: str, note: str) -> None:
    """Record the Reviewer's verdict. Only a pending report changes, so a verdict is never overwritten."""
    record = session.get(ItemReportRecord, report_id)
    if record is not None and record.outcome == "pending":
        record.outcome, record.reviewer_note, record.resolved_at = outcome, note, utcnow()
        session.flush()


def retire_item(session: Session, item_id: uuid.UUID) -> None:
    """Take a question out of use (AI wrong). Never deleted: its history stays."""
    record = session.get(ItemRecord, item_id)
    if record is not None:
        record.status = "retired"
        session.flush()


def exclude_attempts(
    session: Session, learner_id: uuid.UUID, item_id: uuid.UUID, reason: str, report_id: uuid.UUID
) -> int:
    """Mark a learner's answers to a question as not counting for the Brain. The attempts stay as they were."""
    already = select(AttemptExclusionRecord.attempt_id)
    stmt = select(AttemptRecord.id).where(
        AttemptRecord.learner_id == learner_id, AttemptRecord.item_id == item_id, AttemptRecord.id.not_in(already)
    )
    attempt_ids = list(session.scalars(stmt))
    session.add_all(AttemptExclusionRecord(attempt_id=a, reason=reason, report_id=report_id) for a in attempt_ids)
    session.flush()
    return len(attempt_ids)


def excluded_attempt_ids(session: Session, learner_id: uuid.UUID) -> dict[uuid.UUID, str]:
    """attempt id -> why it doesn't count, for this learner. The Brain (M4) leaves these out."""
    stmt = (
        select(AttemptExclusionRecord.attempt_id, AttemptExclusionRecord.reason)
        .join(AttemptRecord, AttemptRecord.id == AttemptExclusionRecord.attempt_id)
        .where(AttemptRecord.learner_id == learner_id)
    )
    return {attempt_id: reason for attempt_id, reason in session.execute(stmt)}


def reported_item_ids(session: Session, learner_id: uuid.UUID, outcomes: tuple[str, ...]) -> set[uuid.UUID]:
    """Questions this learner reported, with one of these outcomes (e.g. still pending, or unclear)."""
    stmt = select(ItemReportRecord.item_id).where(
        ItemReportRecord.learner_id == learner_id, ItemReportRecord.outcome.in_(outcomes)
    )
    return set(session.scalars(stmt))


def set_item_screenshot(session: Session, item_id: uuid.UUID, screenshot_id: uuid.UUID | None) -> None:
    """Point a question at the screenshot it rests on (F21), or at none."""
    record = session.get(ItemRecord, item_id)
    if record is not None:
        record.screenshot_id = screenshot_id
        session.flush()


def dispute_rates(session: Session, item_ids: list[uuid.UUID]) -> list[DisputeRate]:
    """Reports per prompt version, over these questions (a learner's own). Image-based questions (F21) are counted
    apart: an image can't be checked word for word in code, so their quality is watched on its own."""
    if not item_ids:
        return []
    stmt = select(ItemRecord.id, ItemRecord.prompt_version, ItemRecord.screenshot_id).where(ItemRecord.id.in_(item_ids))
    versions: dict[uuid.UUID, tuple[str, bool]] = {
        item_id: (version, shot is not None) for item_id, version, shot in session.execute(stmt)
    }
    outcomes = session.execute(
        select(ItemReportRecord.item_id, ItemReportRecord.outcome).where(ItemReportRecord.item_id.in_(item_ids))
    )
    counts: dict[tuple[str, bool], dict[str, int]] = {}
    for version in versions.values():
        counts.setdefault(
            version, {"questions": 0, "reports": 0, "ai_wrong": 0, "learner_wrong": 0, "unclear": 0, "pending": 0}
        )
        counts[version]["questions"] += 1
    for item_id, outcome in outcomes:
        row = counts[versions[item_id]]
        row["reports"] += 1
        row[outcome] += 1
    return [
        DisputeRate(prompt_version=v, image_based=image, dispute_rate=round(c["reports"] / c["questions"], 3), **c)
        for (v, image), c in sorted(counts.items())
    ]


def reports_with_outcome(session: Session, outcome: str) -> list[ItemReport]:
    stmt = select(ItemReportRecord).where(ItemReportRecord.outcome == outcome).order_by(ItemReportRecord.resolved_at)
    return [ItemReport.model_validate(r) for r in session.scalars(stmt)]


def attempts_for_concept(session: Session, learner_id: uuid.UUID, concept_id: uuid.UUID) -> list[ConceptAttempt]:
    """A learner's answers about one concept, oldest first, each with what the Brain needs from its question."""
    stmt = (
        select(AttemptRecord, ItemRecord.key_index, ItemRecord.distractor_concepts)
        .join(ItemRecord, ItemRecord.id == AttemptRecord.item_id)
        .where(AttemptRecord.learner_id == learner_id, ItemRecord.concept_id == concept_id)
        .order_by(AttemptRecord.answered_at, AttemptRecord.created_at)
    )
    return [
        ConceptAttempt(
            attempt=Attempt.model_validate(record),
            key_index=key_index,
            distractor_concepts=[uuid.UUID(c) if c else None for c in distractor_concepts],
        )
        for record, key_index, distractor_concepts in session.execute(stmt)
    ]


def live_items_for_concepts(session: Session, concept_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Item]]:
    """Each concept's live questions, oldest first."""
    if not concept_ids:
        return {}
    stmt = (
        select(ItemRecord)
        .where(ItemRecord.concept_id.in_(concept_ids), ItemRecord.status == "live", ItemRecord.planted.is_(None))
        .order_by(ItemRecord.created_at)
    )
    by_concept: dict[uuid.UUID, list[Item]] = {}
    for record in session.scalars(stmt):
        by_concept.setdefault(record.concept_id, []).append(Item.model_validate(record))
    return by_concept


COUNTED_OUTCOMES = {"right_first_try": True, "wrong_first_try": False}  # outcome → correct (F25)


def record_course_quiz_answer(
    session: Session,
    learner_id: uuid.UUID,
    course_quiz_id: uuid.UUID,
    outcome: str,
    concept_ids: list[uuid.UUID],
    answered_at: datetime | None = None,
) -> None:
    session.add(
        CourseQuizAnswerRecord(
            learner_id=learner_id,
            course_quiz_id=course_quiz_id,
            outcome=outcome,
            concept_ids=[str(c) for c in concept_ids],
            answered_at=answered_at or utcnow(),
        )
    )
    session.flush()


def has_answered_course_quiz(session: Session, learner_id: uuid.UUID, course_quiz_id: uuid.UUID) -> bool:
    stmt = select(CourseQuizAnswerRecord.id).where(
        CourseQuizAnswerRecord.learner_id == learner_id, CourseQuizAnswerRecord.course_quiz_id == course_quiz_id
    )
    return session.scalars(stmt).first() is not None


def platform_answers_for_concept(
    session: Session, learner_id: uuid.UUID, concept_id: uuid.UUID
) -> list[tuple[bool, datetime]]:
    """(correct, when) for each counted course-quiz answer about this concept, oldest first (F25).

    The concept ids are JSON, whose queries differ between databases (rule P6), so they are matched here in Python;
    a learner has few course-quiz answers.
    """
    stmt = (
        select(CourseQuizAnswerRecord)
        .where(
            CourseQuizAnswerRecord.learner_id == learner_id,
            CourseQuizAnswerRecord.outcome.in_(list(COUNTED_OUTCOMES)),
        )
        .order_by(CourseQuizAnswerRecord.answered_at)
    )
    wanted = str(concept_id)
    return [(COUNTED_OUTCOMES[r.outcome], r.answered_at) for r in session.scalars(stmt) if wanted in r.concept_ids]


# ---------------------------------------------------------------- F28: moving a lecture to another course


def items_for_segments(session: Session, segment_ids: list[uuid.UUID]) -> list[Item]:
    if not segment_ids:
        return []
    return [
        Item.model_validate(r)
        for r in session.scalars(select(ItemRecord).where(ItemRecord.segment_id.in_(segment_ids)))
    ]


def concept_has_items_outside(session: Session, concept_id: uuid.UUID, segment_ids: list[uuid.UUID]) -> bool:
    query = select(ItemRecord.id).where(ItemRecord.concept_id == concept_id, ItemRecord.segment_id.not_in(segment_ids))
    return session.scalars(query).first() is not None


def remap_items(session: Session, item_ids: list[uuid.UUID], mapping: dict[uuid.UUID, uuid.UUID | None]) -> None:
    """Point these questions at other concepts: their concept, and each wrong option's concept (None if unmapped)."""
    for record in session.scalars(select(ItemRecord).where(ItemRecord.id.in_(item_ids))):
        record.concept_id = mapping.get(record.concept_id) or record.concept_id
        record.distractor_concepts = [
            None if c is None else (str(mapping[uuid.UUID(c)]) if mapping.get(uuid.UUID(c)) else None)
            for c in record.distractor_concepts
        ]
    session.flush()


def remap_course_quiz_answers(
    session: Session, course_quiz_ids: list[uuid.UUID], mapping: dict[uuid.UUID, uuid.UUID | None]
) -> None:
    if not course_quiz_ids:
        return
    query = select(CourseQuizAnswerRecord).where(CourseQuizAnswerRecord.course_quiz_id.in_(course_quiz_ids))
    for record in session.scalars(query):
        record.concept_ids = [str(mapping.get(uuid.UUID(c)) or c) for c in record.concept_ids]
    session.flush()


# ---------------------------------------------------------------- F29: questions from the learner's notes


def items_for_note(session: Session, note_id: uuid.UUID) -> list[Item]:
    query = select(ItemRecord).where(ItemRecord.note_id == note_id).order_by(ItemRecord.created_at)
    return [Item.model_validate(r) for r in session.scalars(query)]


def set_item_note(session: Session, item_id: uuid.UUID, note_id: uuid.UUID | None) -> None:
    record = session.get(ItemRecord, item_id)
    if record is not None:
        record.note_id = note_id
        session.flush()


# ---------------------------------------------------------------- spot the error (F19)


def spot_items_for_concepts(
    session: Session, concept_ids: list[uuid.UUID], learner_id: uuid.UUID, live_only: bool = True
) -> list[Item]:
    """The learner's "Spot the error" questions about these concepts that they haven't answered yet, oldest first."""
    if not concept_ids:
        return []
    answered = select(AttemptRecord.item_id).where(AttemptRecord.learner_id == learner_id)
    stmt = select(ItemRecord).where(
        ItemRecord.concept_id.in_(concept_ids), ItemRecord.planted.is_not(None), ItemRecord.id.not_in(answered)
    )
    if live_only:
        stmt = stmt.where(ItemRecord.status == "live")
    return [Item.model_validate(r) for r in session.scalars(stmt.order_by(ItemRecord.created_at))]


# ---------------------------------------------------------------- explain my mistake (F31)


def get_explanation(session: Session, item_id: uuid.UUID, chosen_index: int) -> Explanation | None:
    stmt = select(ExplanationRecord).where(
        ExplanationRecord.item_id == item_id, ExplanationRecord.chosen_index == chosen_index
    )
    record = session.scalars(stmt).first()
    return Explanation.model_validate(record) if record else None


def get_explanation_by_id(session: Session, explanation_id: uuid.UUID) -> Explanation | None:
    record = session.get(ExplanationRecord, explanation_id)
    return Explanation.model_validate(record) if record else None


def request_explanation(session: Session, item_id: uuid.UUID, chosen_index: int) -> Explanation:
    """The explanation for this wrong option: the one already asked for, or a new one waiting to be written."""
    found = get_explanation(session, item_id, chosen_index)
    if found is not None:
        return found
    record = ExplanationRecord(item_id=item_id, chosen_index=chosen_index, status="pending")
    session.add(record)
    session.flush()
    return Explanation.model_validate(record)


def finish_explanation(
    session: Session, explanation_id: uuid.UUID, status: str, text: str | None, prompt_version: str, model: str
) -> None:
    record = session.get(ExplanationRecord, explanation_id)
    if record is not None:
        record.status, record.text, record.prompt_version, record.model = status, text, prompt_version, model
        session.flush()


# ---------------------------------------------------------------- delete my data (F16)


def learner_answers(
    session: Session,
    learner_id: uuid.UUID,
    segment_ids: list[uuid.UUID],
    concept_ids: list[uuid.UUID],
    course_quiz_ids: list[uuid.UUID],
) -> dict[str, list[uuid.UUID]]:
    """The ids of this learner's questions (made from their segments or concepts), answers, disputes and course-quiz
    answers. Anything resting on their questions or course quizzes is included, whoever wrote it, so none is left
    pointing at a deleted row."""
    item = list(
        session.scalars(
            select(ItemRecord.id).where(ItemRecord.segment_id.in_(segment_ids) | ItemRecord.concept_id.in_(concept_ids))
        )
    )
    attempt = list(
        session.scalars(
            select(AttemptRecord.id).where((AttemptRecord.learner_id == learner_id) | AttemptRecord.item_id.in_(item))
        )
    )
    reports = select(ItemReportRecord.id).where(
        (ItemReportRecord.learner_id == learner_id) | ItemReportRecord.item_id.in_(item)
    )
    item_report = list(session.scalars(reports))
    exclusions = select(AttemptExclusionRecord.id).where(
        AttemptExclusionRecord.attempt_id.in_(attempt) | AttemptExclusionRecord.report_id.in_(item_report)
    )
    answers = select(CourseQuizAnswerRecord.id).where(
        (CourseQuizAnswerRecord.learner_id == learner_id) | CourseQuizAnswerRecord.course_quiz_id.in_(course_quiz_ids)
    )
    explanations = select(ExplanationRecord.id).where(ExplanationRecord.item_id.in_(item))
    return {
        "explanation": list(session.scalars(explanations)),
        "course_quiz_answer": list(session.scalars(answers)),
        "attempt_exclusion": list(session.scalars(exclusions)),
        "item_report": item_report,
        "attempt": attempt,
        "item": item,
    }


_ERASABLE: dict[str, Any] = {
    "explanation": ExplanationRecord,
    "course_quiz_answer": CourseQuizAnswerRecord,
    "attempt_exclusion": AttemptExclusionRecord,
    "item_report": ItemReportRecord,
    "attempt": AttemptRecord,
    "item": ItemRecord,
}


def erase(session: Session, table: str, ids: list[uuid.UUID]) -> int:
    """Only for deleting a learner's data (F16): answers are otherwise never deleted."""
    return delete_ids(session, _ERASABLE[table], ids)
