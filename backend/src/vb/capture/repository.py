"""The only code that reads or writes the capture tables (rule P2).

Functions take a Session from the caller and never commit: the caller decides when a transaction ends.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from vb.capture.models import ScreenshotRecord
from vb.capture.schemas import Screenshot


def add_screenshot(
    session: Session, lecture_id: uuid.UUID, at_s: float, trigger: str, content_type: str, image_key: str
) -> Screenshot:
    record = ScreenshotRecord(
        lecture_id=lecture_id, at_s=at_s, trigger=trigger, content_type=content_type, image_key=image_key
    )
    session.add(record)
    session.flush()
    return Screenshot.model_validate(record)


def screenshots_for(session: Session, lecture_id: uuid.UUID) -> list[Screenshot]:
    """A lecture's screenshots in time order."""
    query = select(ScreenshotRecord).where(ScreenshotRecord.lecture_id == lecture_id).order_by(ScreenshotRecord.at_s)
    return [Screenshot.model_validate(r) for r in session.scalars(query)]


def screenshots_between(
    session: Session, lecture_id: uuid.UUID, after_s: float | None, upto_s: float | None
) -> list[Screenshot]:
    """A lecture's screenshots taken after `after_s` (None: from the start) up to `upto_s` (None: to the end)."""
    query = select(ScreenshotRecord).where(ScreenshotRecord.lecture_id == lecture_id)
    if after_s is not None:
        query = query.where(ScreenshotRecord.at_s > after_s)
    if upto_s is not None:
        query = query.where(ScreenshotRecord.at_s <= upto_s)
    return [Screenshot.model_validate(r) for r in session.scalars(query.order_by(ScreenshotRecord.at_s))]


def get_screenshot(session: Session, screenshot_id: uuid.UUID) -> tuple[Screenshot, str] | None:
    """The screenshot and its image key (the key stays inside the backend: it is never handed out)."""
    record = session.get(ScreenshotRecord, screenshot_id)
    return (Screenshot.model_validate(record), record.image_key) if record else None


def delete_screenshot(session: Session, screenshot_id: uuid.UUID) -> None:
    record = session.get(ScreenshotRecord, screenshot_id)
    if record is not None:
        session.delete(record)
        session.flush()
