"""HTTP routes for the quiz (F7): questions without their answers, then answering with confidence first."""

import random
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.core.db import get_session
from vb.courses import repository as courses
from vb.quiz import repository
from vb.quiz.schemas import CONFIDENCE_VALUE, AnswerIn, AnswerResult, QuizOption, QuizQuestion

router = APIRouter(tags=["quiz"])

SessionDep = Annotated[Session, Depends(get_session)]
LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.get("/lectures/{lecture_id}/quiz")
def lecture_quiz(lecture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[QuizQuestion]:
    """The lecture's live questions, segment by segment, each with its options in a fresh random order.

    Shuffling every time stops the learner from learning a position ("it's usually B") instead of the idea, and
    hides any position habit of the Tutor. Each option keeps its own number, which is what an answer sends back.
    """
    course_id = courses.lecture_course_id(session, lecture_id)
    if course_id is None or courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lecture not found.")
    segment_ids = [s.id for s in courses.segments_for(session, lecture_id)]
    questions = []
    for item in repository.live_items_for_segments(session, segment_ids):
        options = [QuizOption(index=i, text=text) for i, text in enumerate(item.options)]
        random.shuffle(options)
        questions.append(QuizQuestion(item_id=item.id, question=item.question, options=options))
    return questions


@router.post("/items/{item_id}/attempts", status_code=status.HTTP_201_CREATED)
def answer(item_id: uuid.UUID, body: AnswerIn, session: SessionDep, learner: LearnerDep) -> AnswerResult:
    """Record an answer (append-only) and return the feedback: only now is the answer revealed."""
    item = repository.get_item(session, item_id)
    found = courses.get_segment(session, item.segment_id) if item else None
    if item is None or found is None or courses.get_course_for(session, found[0].id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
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
    return AnswerResult(
        correct=correct,
        confident_error=not correct and body.confidence == "sure",
        chosen_text=item.options[body.chosen_index],
        key_index=item.key_index,
        key_text=item.options[item.key_index],
        cited_quote=item.cited_quote,
        cited_start_s=item.cited_start_s,
        cited_end_s=item.cited_end_s,
    )
