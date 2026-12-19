"""A segment's screenshots, ready for the agents (F21).

Research §11.1: questions are best from the transcript plus the frames near the moment, and worst when the model is
given every frame. So a segment gets only its own screenshots: those taken after the previous segment ended, up to
its own end (later ones wait for the next segment). At most MAX_SHOTS, spread evenly.
"""

import uuid
from dataclasses import dataclass
from typing import TypeVar

from sqlalchemy.orm import Session

from vb.capture import repository as screenshots
from vb.capture.images import ImageNotFound, image_store
from vb.courses.repository import segments_for
from vb.courses.schemas import Segment
from vb.llm.provider import Image

MAX_SHOTS = 8  # about 1,560 tokens each on the standard tier (research §11.5)

Item = TypeVar("Item")


@dataclass(frozen=True)
class SegmentShot:
    label: str  # S1, S2…: how the Tutor and Reviewer refer to it
    screenshot_id: uuid.UUID
    at_s: float
    image: Image  # labelled "Screenshot S1 (at 0:03)"


def segment_shots(session: Session, segment: Segment) -> list[SegmentShot]:
    """This segment's screenshots, oldest first, labelled S1, S2… A screenshot whose image is gone is skipped."""
    if segment.end_s is None:  # an untimed transcript: no screenshot can be placed in it
        return []
    earlier = [s for s in segments_for(session, segment.lecture_id) if s.position < segment.position and s.end_s]
    after = max((s.end_s for s in earlier if s.end_s is not None), default=None)
    found = _spread(screenshots.screenshots_between(session, segment.lecture_id, after, segment.end_s), MAX_SHOTS)
    store = image_store()
    shots: list[SegmentShot] = []
    for shot in found:
        stored = screenshots.get_screenshot(session, shot.id)
        try:
            data = store.get(stored[1]) if stored else None
        except ImageNotFound:
            data = None
        if data is None:
            continue
        label = f"S{len(shots) + 1}"
        image = Image(label=f"Screenshot {label} (at {clock(shot.at_s)})", media_type=shot.content_type, data=data)
        shots.append(SegmentShot(label=label, screenshot_id=shot.id, at_s=shot.at_s, image=image))
    return shots


def describe(shots: list[SegmentShot]) -> str:
    """The list the prompts show: "- S1 at 0:03", or "none"."""
    return "\n".join(f"- {s.label} at {clock(s.at_s)}" for s in shots) or "none"


def clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"


def _spread(items: list[Item], most: int) -> list[Item]:
    """At most `most` items, evenly spread over the list (keeping the first and last)."""
    if len(items) <= most:
        return items
    step = (len(items) - 1) / (most - 1)
    return [items[round(i * step)] for i in range(most)]
