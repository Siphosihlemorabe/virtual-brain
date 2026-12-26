"""HTTP routes for the study library (F29): the library, practice per section, and search."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.core.db import SessionDep
from vb.courses import repository as courses
from vb.courses.schemas import Course
from vb.learning.queue import interleave
from vb.library import service
from vb.library.schemas import Library, SearchResult
from vb.quiz import repository as quiz
from vb.quiz.questions import as_quiz_question
from vb.quiz.schemas import QuizQuestion

router = APIRouter(tags=["library"])

LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.get("/courses/{course_id}/library")
def library(course_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> Library:
    """The course's material by exam domain (or by concept without an outline), each section ready to practise."""
    return service.build_library(session, learner.id, _own_course(session, course_id, learner))


@router.get("/courses/{course_id}/practice")
def practice(
    course_id: uuid.UUID,
    session: SessionDep,
    learner: LearnerDep,
    domain: str | None = None,
    concept: uuid.UUID | None = None,
) -> list[QuizQuestion]:
    """'Test yourself' on one library section: its live questions, no two in a row on one concept, never with
    their answers."""
    course = _own_course(session, course_id, learner)
    concept_ids = service.section_concepts(session, course, domain, concept)
    live = quiz.live_items_for_concepts(session, concept_ids)
    sequence = [(c, item) for c in concept_ids for item in live.get(c, [])]
    return [as_quiz_question(item) for _, item in interleave(sequence)]


@router.get("/courses/{course_id}/search")
def search(
    course_id: uuid.UUID,
    session: SessionDep,
    learner: LearnerDep,
    q: Annotated[str, Query(min_length=2, max_length=200)],
) -> list[SearchResult]:
    """Plain-text search across the course's transcripts, notes and slide text."""
    return service.search(session, _own_course(session, course_id, learner), q)


def _own_course(session: SessionDep, course_id: uuid.UUID, learner: Learner) -> Course:
    course = courses.get_course_for(session, course_id, learner.id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")
    return course
