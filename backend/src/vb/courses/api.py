"""HTTP routes for courses, lectures and transcript import (F24, F18)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.core.db import SessionDep
from vb.core.jobs import repository as jobs
from vb.courses import repository
from vb.courses.schemas import (
    CaptureLectureIn,
    Course,
    CourseIn,
    ExamSkeleton,
    Goal,
    Lecture,
    PastedLectureIn,
    Segment,
)
from vb.courses.transcripts import TranscriptError, detect_format, parse, split_into_segments

router = APIRouter(tags=["courses"])

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB: far more than any lecture transcript
PERMISSION_NEEDED = "Confirm you have permission to use this transcript. It may contain other people's words."

LearnerDep = Annotated[Learner, Depends(current_learner)]


@router.get("/exams")
def list_exams(session: SessionDep) -> list[ExamSkeleton]:
    """The official exam outlines a course can follow (F18)."""
    return repository.list_exam_skeletons(session)


@router.post("/courses", status_code=status.HTTP_201_CREATED)
def create_course(body: CourseIn, session: SessionDep, learner: LearnerDep) -> Course:
    skeleton_id = None
    if body.exam_code:
        skeleton_id = repository.skeleton_id_for(session, body.exam_code)
        if skeleton_id is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown exam {body.exam_code!r}.")
    goal = body.goal.model_dump(mode="json") if body.goal else None
    return repository.create_course(session, learner.id, body.name, body.platform, skeleton_id, goal)


@router.put("/courses/{course_id}/goal")
def change_goal(course_id: uuid.UUID, body: Goal, session: SessionDep, learner: LearnerDep) -> Course:
    """Change what you're studying and why (F27). Questions already written stay as they are."""
    if repository.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")
    course = repository.set_goal(session, course_id, body.model_dump(mode="json"))
    assert course is not None  # it was just found
    return course


@router.get("/courses")
def list_courses(session: SessionDep, learner: LearnerDep) -> list[Course]:
    return repository.courses_for(session, learner.id)


@router.get("/courses/{course_id}/lectures")
def list_lectures(course_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[Lecture]:
    _own_course(session, course_id, learner)
    return repository.lectures_for(session, course_id)


@router.post("/courses/{course_id}/lectures", status_code=status.HTTP_201_CREATED)
def create_capture_lecture(
    course_id: uuid.UUID, body: CaptureLectureIn, session: SessionDep, learner: LearnerDep
) -> Lecture:
    """An empty lecture to capture into from the extension. Capturing needs the notice accepted (F1)."""
    _own_course(session, course_id, learner)
    return repository.create_lecture(session, course_id, body.title, "capture", [])


@router.post("/courses/{course_id}/lectures/paste", status_code=status.HTTP_201_CREATED)
def import_pasted(course_id: uuid.UUID, body: PastedLectureIn, session: SessionDep, learner: LearnerDep) -> Lecture:
    """Import a transcript pasted as text. VTT or SRT text is recognised from its content."""
    _own_course(session, course_id, learner)
    if not body.permission_confirmed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, PERMISSION_NEEDED)
    fmt = detect_format(None, body.text)
    return _store(session, course_id, body.title, fmt, body.text)


@router.post("/courses/{course_id}/lectures/upload", status_code=status.HTTP_201_CREATED)
def import_uploaded(
    course_id: uuid.UUID,
    title: Annotated[str, Form(min_length=1, max_length=300)],
    permission_confirmed: Annotated[bool, Form()],
    file: Annotated[UploadFile, File(description="A .vtt, .srt, .txt or .docx transcript")],
    session: SessionDep,
    learner: LearnerDep,
) -> Lecture:
    _own_course(session, course_id, learner)
    if not permission_confirmed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, PERMISSION_NEEDED)
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The file is larger than 2 MB.")
    try:
        fmt = detect_format(file.filename)
    except TranscriptError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
    return _store(session, course_id, title, fmt, data)


@router.get("/lectures/{lecture_id}/segments")
def list_segments(lecture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[Segment]:
    course_id = repository.lecture_course_id(session, lecture_id)
    if course_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lecture not found.")
    _own_course(session, course_id, learner)
    return repository.segments_for(session, lecture_id)


def _own_course(session: Session, course_id: uuid.UUID, learner: Learner) -> None:
    """404 (not 403) for someone else's course, so its existence isn't revealed."""
    if repository.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")


def _store(session: Session, course_id: uuid.UUID, title: str, fmt: str, content: str | bytes) -> Lecture:
    try:
        cues = parse(content, fmt)
    except TranscriptError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
    lecture = repository.create_lecture(session, course_id, title, fmt, split_into_segments(cues))
    # The agents prepare each segment's concepts and questions in the background (F4-F6). Queued in the same
    # transaction, so a lecture is never stored without its jobs, or the other way round.
    for segment in repository.segments_for(session, lecture.id):
        jobs.enqueue(session, "process_segment", {"segment_id": str(segment.id)}, subject=f"segment:{segment.id}")
    return lecture
