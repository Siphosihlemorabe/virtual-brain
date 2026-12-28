"""HTTP routes for the quiz (F7: questions without their answers, then answering with confidence first), for
reporting a wrong question (F20), and for "Spot the error" rounds (F19)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.capture import repository as capture
from vb.core.config import get_settings
from vb.core.db import SessionDep, utcnow
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses
from vb.learning.brain import rebuild_concept
from vb.quiz import repository
from vb.quiz.questions import as_quiz_question
from vb.quiz.schemas import (
    CONFIDENCE_VALUE,
    AnswerIn,
    AnswerResult,
    CourseQuizAnswerIn,
    CourseQuizAnswerResult,
    DisputeRate,
    Explanation,
    ExplanationIn,
    ExplanationView,
    Item,
    ItemReport,
    PlantedChange,
    QuizQuestion,
    ReportIn,
    SpotRound,
)

router = APIRouter(tags=["quiz"])

LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.get("/lectures/{lecture_id}/quiz")
def lecture_quiz(lecture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[QuizQuestion]:
    """The lecture's live questions, segment by segment, each with its options in a fresh random order."""
    course_id = courses.lecture_course_id(session, lecture_id)
    if course_id is None or courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lecture not found.")
    segment_ids = [s.id for s in courses.segments_for(session, lecture_id)]
    # A question you reported stays out of your quiz while it is checked, and for good if the verdict was unclear.
    hidden = repository.reported_item_ids(session, learner.id, ("pending", "unclear"))
    items = repository.live_items_for_segments(session, segment_ids)
    return [as_quiz_question(item) for item in items if item.id not in hidden]


@router.post("/items/{item_id}/attempts", status_code=status.HTTP_201_CREATED)
def answer(item_id: uuid.UUID, body: AnswerIn, session: SessionDep, learner: LearnerDep) -> AnswerResult:
    """Record an answer (append-only) and return the feedback: only now is the answer revealed."""
    item = _own_item(session, item_id, learner)
    if item.status != "live":
        raise HTTPException(status.HTTP_409_CONFLICT, "This question is not in use.")

    correct = body.chosen_index == item.key_index
    repository.record_attempt(
        session,
        learner_id=learner.id,
        item_id=item.id,
        chosen_index=body.chosen_index,
        correct=correct,
        confidence=CONFIDENCE_VALUE[body.confidence],
        seconds_taken=body.seconds_taken,
    )
    rebuild_concept(session, learner.id, item.concept_id, now=utcnow())  # the Brain learns from it (F8-F11)
    return AnswerResult(
        correct=correct,
        confident_error=not correct and body.confidence == "sure",
        chosen_text=item.options[body.chosen_index],
        key_index=item.key_index,
        key_text=item.options[item.key_index],
        cited_quote=item.cited_quote,
        cited_start_s=item.cited_start_s,
        cited_end_s=item.cited_end_s,
        screenshot_id=item.screenshot_id,
        note_id=item.note_id,
        planted=PlantedChange(wrong=item.planted["wrong"], right=item.planted["right"]) if item.planted else None,
    )


@router.post("/items/{item_id}/reports", status_code=status.HTTP_202_ACCEPTED)
def report_item(item_id: uuid.UUID, body: ReportIn, session: SessionDep, learner: LearnerDep) -> ItemReport:
    """Report a wrong question (F20). 202: recorded; the Reviewer checks it in the background (read it later)."""
    item = _own_item(session, item_id, learner)
    report = repository.create_report(session, item.id, learner.id, body.reason)
    jobs.enqueue(session, "review_report", {"report_id": str(report.id)}, subject=f"report:{report.id}")
    return report


@router.get("/reports/{report_id}")
def get_report(report_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> ItemReport:
    report = repository.get_report(session, report_id)
    if report is None or report.learner_id != learner.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found.")
    return report


@router.get("/quality/disputes")
def dispute_rates(session: SessionDep, learner: LearnerDep) -> list[DisputeRate]:
    """How often your questions were reported, per prompt version (F20 quality tracking)."""
    item_ids = repository.item_ids_for_segments(session, courses.segment_ids_for_learner(session, learner.id))
    return repository.dispute_rates(session, item_ids)


def _own_item(session: Session, item_id: uuid.UUID, learner: Learner) -> Item:
    """The question, if it belongs to this learner's course. 404 otherwise, so its existence isn't revealed."""
    item = repository.get_item(session, item_id)
    found = courses.get_segment(session, item.segment_id) if item else None
    if item is None or found is None or courses.get_course_for(session, found[0].id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    return item


@router.post("/course-quizzes/{course_quiz_id}/answers", status_code=status.HTTP_201_CREATED)
def answer_course_quiz(
    course_quiz_id: uuid.UUID, body: CourseQuizAnswerIn, session: SessionDep, learner: LearnerDep
) -> CourseQuizAnswerResult:
    """How a course quiz went (F25). Only a first try without a hint counts, and only once this is switched on."""
    found = capture.get_course_quiz(session, course_quiz_id)
    course_id = courses.lecture_course_id(session, found.lecture_id) if found else None
    if found is None or course_id is None or courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course quiz not found.")
    if not get_settings().course_quiz_attempts:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Course-quiz answers are switched off until quiz detection is measured."
        )
    if repository.has_answered_course_quiz(session, learner.id, course_quiz_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already said how this quiz went.")
    repository.record_course_quiz_answer(session, learner.id, course_quiz_id, body.outcome, found.concept_ids)
    counted = body.outcome in repository.COUNTED_OUTCOMES and bool(found.concept_ids)
    if counted:
        for concept_id in found.concept_ids:
            rebuild_concept(session, learner.id, concept_id, now=utcnow())  # the Brain learns from it (F8, F9)
    return CourseQuizAnswerResult(counted=counted, concepts=len(found.concept_ids) if counted else 0)


@router.post("/courses/{course_id}/spot-the-error", status_code=status.HTTP_202_ACCEPTED)
def make_spot_round(course_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> SpotRound:
    """Start preparing a "Spot the error" round (F19), unless one is already being prepared. Read it with GET."""
    _own_course(session, course_id, learner)
    if not _preparing(session, course_id):
        payload = {"course_id": str(course_id), "learner_id": str(learner.id)}
        jobs.enqueue(session, "spot_the_error", payload, subject=f"spot:{course_id}")
    return SpotRound(preparing=True, questions=_spot_questions(session, course_id, learner))


@router.get("/courses/{course_id}/spot-the-error")
def spot_round(course_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> SpotRound:
    """The round's statements you haven't answered yet, and whether more are coming. Answer like the quiz."""
    _own_course(session, course_id, learner)
    return SpotRound(preparing=_preparing(session, course_id), questions=_spot_questions(session, course_id, learner))


def _own_course(session: Session, course_id: uuid.UUID, learner: Learner) -> None:
    if courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")


def _preparing(session: Session, course_id: uuid.UUID) -> bool:
    return any(job.status in ("queued", "running") for job in jobs.jobs_for_subject(session, f"spot:{course_id}"))


def _spot_questions(session: Session, course_id: uuid.UUID, learner: Learner) -> list[QuizQuestion]:
    concept_ids = [c.id for c in courses.concepts_for(session, course_id)]
    hidden = repository.reported_item_ids(session, learner.id, ("pending", "unclear"))
    items = repository.spot_items_for_concepts(session, concept_ids, learner.id)
    return [as_quiz_question(item) for item in items if item.id not in hidden]


@router.post("/items/{item_id}/explanations", status_code=status.HTTP_202_ACCEPTED)
def explain_answer(
    item_id: uuid.UUID, body: ExplanationIn, session: SessionDep, learner: LearnerDep
) -> ExplanationView:
    """Why this wrong option is wrong (F31). Written once in the background and reused; read it with GET."""
    item = _own_item(session, item_id, learner)
    if body.chosen_index == item.key_index or body.chosen_index >= len(item.options):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Only a wrong option has a mistake to explain.")
    explanation = repository.request_explanation(session, item.id, body.chosen_index)
    subject = f"explain:{explanation.id}"
    if explanation.status == "pending" and not jobs.jobs_for_subject(session, subject):
        jobs.enqueue(session, "explain_mistake", {"explanation_id": str(explanation.id)}, subject=subject)
    return _explanation_view(explanation)


@router.get("/items/{item_id}/explanations/{chosen_index}")
def get_explanation(item_id: uuid.UUID, chosen_index: int, session: SessionDep, learner: LearnerDep) -> ExplanationView:
    item = _own_item(session, item_id, learner)
    explanation = repository.get_explanation(session, item.id, chosen_index)
    if explanation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No explanation was asked for.")
    return _explanation_view(explanation)


def _explanation_view(explanation: Explanation) -> ExplanationView:
    shown = {"pending": "preparing", "ready": "ready"}.get(explanation.status, "unavailable")
    return ExplanationView(status=shown, text=explanation.text if shown == "ready" else None)
