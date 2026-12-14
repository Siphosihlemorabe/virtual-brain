"""HTTP routes for capture (F1-F3): upload a stretch of tab audio, then follow its transcription."""

import tempfile
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from vb.accounts.auth import current_learner
from vb.accounts.consent import has_accepted
from vb.accounts.schemas import Learner
from vb.capture.schemas import Capture
from vb.core.config import get_settings
from vb.core.db import SessionDep
from vb.core.jobs import repository as jobs
from vb.core.jobs.schemas import Job
from vb.courses import repository as courses

router = APIRouter(tags=["capture"])

MAX_CAPTURE_BYTES = 25 * 1024 * 1024  # 25 MB: about an hour of speech at the extension's bit rate
CHUNK = 1024 * 1024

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


@router.get("/captures/{capture_id}")
def get_capture(capture_id: uuid.UUID, session: SessionDep, learner: LearnerDep) -> Capture:
    job = jobs.get_job(session, capture_id)
    if job is None or job.kind != "transcribe_capture":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Capture not found.")
    _own_lecture(session, uuid.UUID(job.payload["lecture_id"]), learner, not_found="Capture not found.")
    return _capture(job)


def _capture(job: Job) -> Capture:
    return Capture(
        id=job.id,
        lecture_id=uuid.UUID(job.payload["lecture_id"]),
        start_s=float(job.payload["start_s"]),
        status=job.status,
        error=job.error if job.status == "failed" else None,
    )


def _own_lecture(
    session: Session, lecture_id: uuid.UUID, learner: Learner, not_found: str = "Lecture not found."
) -> None:
    course_id = courses.lecture_course_id(session, lecture_id)
    if course_id is None or courses.get_course_for(session, course_id, learner.id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, not_found)
