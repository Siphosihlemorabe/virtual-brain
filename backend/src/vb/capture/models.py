"""Tables owned by the capture module (docs/design/database.md §3.6). Audio is never a table: it waits on disk only
until transcribed (F3)."""

import uuid

from sqlalchemy import Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from vb.core.db import Entity


class ScreenshotRecord(Entity):
    """One picture of the captured tab (F21). The image itself is in the ImageStore, under image_key."""

    __tablename__ = "screenshot"
    __table_args__ = (Index("ix_screenshot_lecture_id_at_s", "lecture_id", "at_s"),)

    lecture_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lecture.id"))
    at_s: Mapped[float] = mapped_column(Float)  # seconds from the start of the lecture's capture
    trigger: Mapped[str] = mapped_column(String(10))  # auto (the screen changed) | manual ("Add screenshot")
    content_type: Mapped[str] = mapped_column(String(50))  # image/png | image/jpeg | image/webp
    image_key: Mapped[str] = mapped_column(String(200))  # where the ImageStore keeps it
