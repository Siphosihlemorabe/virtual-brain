"""HTTP routes for capture (F1-F3, F21): upload a stretch of tab audio, then follow its transcription; keep, list,
show and delete screenshots of the tab."""

import tempfile
import uuid
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from vb.accounts.auth import current_learner
from vb.accounts.consent import has_accepted
from vb.accounts.schemas import Learner
from vb.capture import repository as screenshots
from vb.capture.images import ImageNotFound, image_store
from vb.capture.schemas import (
    Capture,
    CourseQuizOut,
    HandLabelIn,
    ScreenLabelQuality,
    Screenshot,
    ScreenshotReading,
    SessionLecture,
    StudySession,
    StudySessionView,
)
from vb.core.config import get_settings
from vb.core.db import SessionDep
from vb.core.jobs import repository as jobs
from vb.core.jobs.schemas import Job
from vb.courses import repository as courses
from vb.quiz import repository as quiz_answers

router = APIRouter(tags=["capture"])

MAX_CAPTURE_BYTES = 25 * 1024 * 1024  # 25 MB: about an hour of speech at the extension's bit rate
MIN_HAND_LABELS = 50  # spec F25: quiz detection is measured on at least 50 hand-labelled screenshots
MAX_SCREENSHOT_BYTES = 2 * 1024 * 1024  # 2 MB: far more than one compressed picture of a tab needs
CHUNK = 1024 * 1024


def is_image(data: bytes, content_type: str) -> bool:
    """The bytes really are the declared kind of picture: the declared type alone could lie (F21: never video)."""
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


LearnerDep = Annotated[Learner, Depends(current_learner)]


def capture_dir() -> Path:
    """Where audio waits for the worker: a temporary folder, emptied as each capture is transcribed."""
    configured = get_settings().capture_dir
    folder = Path(configured) if configured else Path(tempfile.gettempdir()) / "vb-captures"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@router.post("/lectures/{lecture_id}/captures", status_code=status.HTTP_202_ACCEPTED)
def upload_capture(
    lecture_id: uuid.UUID,
    start_s: Annotated[float, Form(ge=0, description="Where this stretch starts in the lecture, in seconds")],
    audio: Annotated[UploadFile, File(description="Tab audio from the extension (audio/webm)")],
    session: SessionDep,
    learner: LearnerDep,
) -> Capture:
    """202: stored until transcribed, then deleted. Follow it with GET /v1/captures/{id}."""
    _own_lecture(session, lecture_id, learner)
    if not has_accepted(session, learner.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Accept the capture notice first (GET /v1/consent).")
    if not (audio.content_type or "").startswith("audio/"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Only audio can be captured.")

    path = capture_dir() / f"{uuid.uuid4()}.webm"
    size = 0
    with path.open("wb") as out:
        while chunk := audio.file.read(CHUNK):
            size += len(chunk)
            if size > MAX_CAPTURE_BYTES:
                out.close()
                path.unlink(missing_ok=True)
                raise HTTPException(
                    status.HTTP_413_CONTENT_TOO_LARGE, "This capture is too long; capture shorter parts."
                )
            out.write(chunk)

    try:
        job = jobs.enqueue(
            session,
            "transcribe_capture",
            {"lecture_id": str(lecture_id), "path": str(path), "start_s": start_s},
            subject=f"capture:{lecture_id}",
        )
        session.commit()  # saved here, not at the end of the request, so a failure can still delete the audio
    except Exception:
        path.unlink(missing_ok=True)  # no saved job means nothing would ever transcribe or delete this file
        raise
    return _capture(job)


@router.get("/lectures/{lecture_id}/captures")
def list_captures(lecture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[Capture]:
    """The lecture's captured parts in lecture order, and what became of each (F26): still transcribing, no speech, or
    a segment."""
    _own_lecture(session, lecture_id, learner)
    found = jobs.jobs_for_subject(session, f"capture:{lecture_id}")
    return sorted((_capture(job) for job in found if job.kind == "transcribe_capture"), key=lambda c: c.start_s)


@router.post("/study-sessions", status_code=status.HTTP_201_CREATED)
def start_study_session(session: SessionDep, learner: LearnerDep) -> StudySession:
    """A new sitting of study (F30): the lectures recorded in it, one per tab, point at it."""
    return screenshots.start_study_session(session, learner.id)


@router.get("/study-sessions/{study_session_id}")
def get_study_session(study_session_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> StudySessionView:
    found = screenshots.get_study_session(session, study_session_id)
    if found is None or found[1] != learner.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Study session not found.")
    names = {c.id: c.name for c in courses.courses_for(session, learner.id)}
    lectures = [
        SessionLecture(id=lec.id, title=lec.title, course_id=lec.course_id, course_name=names.get(lec.course_id, ""))
        for lec in courses.lectures_in_study_session(session, study_session_id)
    ]
    return StudySessionView(id=found[0].id, created_at=found[0].created_at, lectures=lectures)


@router.get("/captures/{capture_id}")
def get_capture(capture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> Capture:
    job = jobs.get_job(session, capture_id)
    if job is None or job.kind != "transcribe_capture":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Capture not found.")
    _own_lecture(session, uuid.UUID(job.payload["lecture_id"]), learner, not_found="Capture not found.")
    return _capture(job)


@router.post("/lectures/{lecture_id}/screenshots", status_code=status.HTTP_201_CREATED)
def upload_screenshot(
    lecture_id: uuid.UUID,
    at_s: Annotated[float, Form(ge=0, description="When it was taken, in seconds from the start of the capture")],
    image: Annotated[UploadFile, File(description="A picture of the tab: PNG, JPEG or WebP")],
    session: SessionDep,
    learner: LearnerDep,
    trigger: Annotated[Literal["auto", "manual"], Form()] = "auto",
) -> Screenshot:
    """201: kept until you delete it (F21). Only images: the video itself is never kept."""
    _own_lecture(session, lecture_id, learner)
    if not has_accepted(session, learner.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Accept the capture notice first (GET /v1/consent).")
    data = image.file.read(MAX_SCREENSHOT_BYTES + 1)
    if len(data) > MAX_SCREENSHOT_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "This screenshot is too large.")
    content_type = image.content_type or ""
    if not is_image(data, content_type):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Only PNG, JPEG or WebP pictures are kept.")

    store = image_store()
    key = store.put(data, content_type)
    try:
        shot = screenshots.add_screenshot(session, lecture_id, at_s, trigger, content_type, key)
        jobs.enqueue(session, "read_screenshot", {"screenshot_id": str(shot.id)}, subject=f"screenshot:{shot.id}")
        session.commit()  # saved here, so a failed save can still remove the image (same lesson as audio)
    except Exception:
        store.delete(key)  # no saved row means nothing would ever show or delete this image
        raise
    return shot


@router.get("/lectures/{lecture_id}/screenshots")
def list_screenshots(lecture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> list[Screenshot]:
    """The lecture's screenshots, in time order."""
    _own_lecture(session, lecture_id, learner)
    return screenshots.screenshots_for(session, lecture_id)


@router.get(
    "/screenshots/{screenshot_id}/image",
    response_class=Response,
    responses={200: {"content": {"image/png": {}, "image/jpeg": {}, "image/webp": {}}}},
)
def get_screenshot_image(screenshot_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> Response:
    shot, key = _own_screenshot(session, screenshot_id, learner)
    try:
        return Response(image_store().get(key), media_type=shot.content_type)
    except ImageNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Screenshot not found.") from None


@router.get("/screenshots/{screenshot_id}/reading")
def get_screenshot_reading(screenshot_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> ScreenshotReading:
    """What the screen reader saw (F25), and whether to ask the learner how they did on its course quiz."""
    _own_screenshot(session, screenshot_id, learner)
    kind, quiz = screenshots.reading_for(session, screenshot_id)
    ask = (
        get_settings().course_quiz_attempts
        and quiz is not None
        and bool(quiz.concept_ids)
        and not quiz_answers.has_answered_course_quiz(session, learner.id, quiz.id)  # asked once
    )
    return ScreenshotReading(
        kind=kind,
        course_quiz=CourseQuizOut(id=quiz.id, question=quiz.question, options=quiz.options) if quiz else None,
        ask_learner=ask,
    )


@router.put("/screenshots/{screenshot_id}/hand-label")
def label_screenshot(
    screenshot_id: uuid.UUID, body: HandLabelIn, session: SessionDep, learner: LearnerDep
) -> Screenshot:
    """Say what a screenshot really is, to measure the screen reader against (F25)."""
    _own_screenshot(session, screenshot_id, learner)
    shot = screenshots.set_hand_kind(session, screenshot_id, body.kind)
    assert shot is not None  # it was just found
    return shot


@router.get("/quality/screen-labels")
def screen_label_quality(session: SessionDep, learner: LearnerDep) -> ScreenLabelQuality:
    """How well the screen reader's labels match yours, over your own screenshots (F25)."""
    lecture_ids = [
        lec.id
        for course in courses.courses_for(session, learner.id)
        for lec in courses.lectures_for(session, course.id)
    ]
    labels = screenshots.labels_for_lectures(session, lecture_ids)
    compared = [(seen, really) for seen, really in labels if seen is not None]
    agreed = sum(seen == really for seen, really in compared)
    return ScreenLabelQuality(
        hand_labelled=len(labels),
        compared=len(compared),
        agreed=agreed,
        accuracy=round(agreed / len(compared), 3) if compared else None,
        quizzes_found=sum(seen == "quiz" and really == "quiz" for seen, really in compared),
        quizzes_missed=sum(seen != "quiz" and really == "quiz" for seen, really in compared),
        false_quizzes=sum(seen == "quiz" and really != "quiz" for seen, really in compared),
        measured=len(compared) >= MIN_HAND_LABELS,
    )


@router.delete("/screenshots/{screenshot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_screenshot(screenshot_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> None:
    """Deletes the screenshot and its image."""
    _, key = _own_screenshot(session, screenshot_id, learner)
    screenshots.delete_screenshot(session, screenshot_id)
    session.commit()  # the row goes first: a failed save leaves the image shown, never a row without its image
    image_store().delete(key)


def _own_screenshot(session: Session, screenshot_id: uuid.UUID, learner: Learner) -> tuple[Screenshot, str]:
    found = screenshots.get_screenshot(session, screenshot_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Screenshot not found.")
    _own_lecture(session, found[0].lecture_id, learner, not_found="Screenshot not found.")
    return found


def _capture(job: Job) -> Capture:
    return Capture(
        id=job.id,
        lecture_id=uuid.UUID(job.payload["lecture_id"]),
        start_s=float(job.payload["start_s"]),
        status=job.status,
        error=job.error if job.status == "failed" else None,
        speech_found=(job.result or {}).get("speech_found"),
        segment_id=(job.result or {}).get("segment_id"),
    )


def _own_lecture(
    session: Session, lecture_id: uuid.UUID, learner: Learner, not_found: str = "Lecture not found."
) -> None:
    course_id = courses.lecture_course_id(session, lecture_id)
    if course_id is None or courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, not_found)
