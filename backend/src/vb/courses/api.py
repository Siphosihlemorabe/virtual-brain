"""HTTP routes for courses, lectures and transcript import (F24, F18)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from vb.accounts.auth import current_learner
from vb.accounts.schemas import Learner
from vb.capture import repository as capture
from vb.core.config import get_settings
from vb.core.db import SessionDep
from vb.core.jobs import repository as jobs
from vb.courses import repository
from vb.courses.move import move_lecture
from vb.courses.schemas import (
    CaptureLectureIn,
    Course,
    CourseFitQuality,
    CourseIn,
    CourseRef,
    ExamSkeleton,
    FitAnswerIn,
    FitLabelIn,
    Goal,
    Lecture,
    LectureFitView,
    PastedLectureIn,
    Segment,
)
from vb.courses.transcripts import TranscriptError, detect_format, parse, split_into_segments

router = APIRouter(tags=["courses"])

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB: far more than any lecture transcript
PERMISSION_NEEDED = "Confirm you have permission to use this transcript. It may contain other people's words."

LearnerDep = Annotated[Learner, Depends(current_learner)]
MIN_FIT_LABELS = 20  # spec F28: the judge's false alarms are measured on at least 20 hand-labelled lectures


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
    if body.study_session_id is not None:  # F30: one lecture per tab, all in one study session
        found = capture.get_study_session(session, body.study_session_id)
        if found is None or found[1] != learner.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Study session not found.")
    return repository.create_lecture(session, course_id, body.title, "capture", [], body.study_session_id)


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


# ---------------------------------------------------------------- F28: does a lecture fit its course?


@router.get("/lectures/{lecture_id}/fit")
def lecture_fit(lecture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> LectureFitView:
    """The fit judge's view of a lecture, and whether to ask the learner where it belongs (F28)."""
    lecture, course = _own_lecture(session, lecture_id, learner)
    fit = lecture.fit
    status_ = fit.status if fit else None
    others = [CourseRef(id=c.id, name=c.name) for c in repository.courses_for(session, learner.id) if c.id != course.id]
    return LectureFitView(
        status=status_,
        score=fit.score if fit else None,
        reason=fit.reason if fit else None,
        ask_learner=get_settings().course_fit_questions and status_ == "asked",
        course_name=course.name,
        other_courses=others,
    )


@router.post("/lectures/{lecture_id}/fit-answer")
def answer_fit(lecture_id: uuid.UUID, body: FitAnswerIn, session: SessionDep, learner: LearnerDep) -> Lecture:
    """Where the lecture belongs, in the learner's words (F28). Nothing moves until they answer; asked once."""
    lecture, _ = _own_lecture(session, lecture_id, learner)
    if lecture.fit is None or lecture.fit.status != "asked":
        raise HTTPException(status.HTTP_409_CONFLICT, "This lecture isn't waiting for an answer.")
    if body.choice == "move":
        target = repository.get_course_for(session, body.course_id, learner.id) if body.course_id else None
        if target is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")
        target_id = target.id
    elif body.choice == "new_course":
        if not body.new_course_name:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Give the new course a name.")
        target_id = repository.create_course(session, learner.id, body.new_course_name, None, None).id
    if body.choice != "keep":
        move_lecture(session, lecture_id, target_id)
    status_ = "kept" if body.choice == "keep" else "moved"
    repository.set_lecture_fit(session, lecture_id, {**lecture.fit.model_dump(), "status": status_})
    moved = repository.get_lecture(session, lecture_id)
    assert moved is not None  # it was just found
    return moved


@router.put("/lectures/{lecture_id}/fit-label")
def label_fit(lecture_id: uuid.UUID, body: FitLabelIn, session: SessionDep, learner: LearnerDep) -> Lecture:
    """Say whether the lecture really fits its course, to measure the judge (F28)."""
    lecture, _ = _own_lecture(session, lecture_id, learner)
    fit = lecture.fit.model_dump() if lecture.fit else {}
    repository.set_lecture_fit(session, lecture_id, {**fit, "really": body.really})
    labelled = repository.get_lecture(session, lecture_id)
    assert labelled is not None
    return labelled


@router.get("/quality/course-fit")
def course_fit_quality(session: SessionDep, learner: LearnerDep) -> CourseFitQuality:
    """How the fit judge compares with your labels, over your own lectures (F28)."""
    lecture_ids = [
        lec.id for c in repository.courses_for(session, learner.id) for lec in repository.lectures_for(session, c.id)
    ]
    fits = [f for f in repository.fits_for_lectures(session, lecture_ids) if f.really is not None]
    compared = [f for f in fits if f.status is not None]
    said_different = [f for f in compared if f.status in ("asked", "kept", "moved")]  # the judge said "doesn't fit"
    return CourseFitQuality(
        labelled=len(fits),
        compared=len(compared),
        agreed=sum((f in said_different) == (f.really == "different") for f in compared),
        false_alarms=sum(f.really == "fits" for f in said_different),
        missed=sum(f.really == "different" for f in compared if f not in said_different),
        measured=len(compared) >= MIN_FIT_LABELS,
    )


def _own_lecture(session: Session, lecture_id: uuid.UUID, learner: Learner) -> tuple[Lecture, Course]:
    lecture = repository.get_lecture(session, lecture_id)
    course = repository.get_course_for(session, lecture.course_id, learner.id) if lecture else None
    if lecture is None or course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lecture not found.")
    return lecture, course
