"""The "transcribe_capture" job (F3): audio → timestamped lines → a new segment → the agents (F4-F6).

The audio is deleted once it has been transcribed, and also after the last failed try (research §7: store
transcripts only, never audio). Between tries it stays, so a passing problem (a model that failed to load) can
still be retried; after the last one, privacy wins and the learner is asked to capture that part again.
"""

import uuid
from pathlib import Path
from typing import Any

from vb.capture.transcriber import Transcriber, transcriber_from_settings
from vb.core.config import get_settings
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import Handler, JobContext
from vb.courses import repository as courses
from vb.courses.transcripts import Cue

AGENT = "Transcriber"


def transcribe_capture_handler(transcriber: Transcriber | None = None) -> Handler:
    def handle(payload: dict[str, Any], ctx: JobContext) -> None:
        transcribe_capture(ctx, transcriber or transcriber_from_settings(get_settings()), payload)

    return handle


def transcribe_capture(ctx: JobContext, transcriber: Transcriber, payload: dict[str, Any]) -> None:
    audio = Path(payload["path"])
    job = jobs.get_job(ctx.session, ctx.job_id)
    last_try = job is not None and job.attempts >= jobs.MAX_ATTEMPTS
    done = False
    try:
        offset = float(payload["start_s"])  # where this stretch starts in the lecture
        lines = [Cue(c.start + offset, c.end + offset, c.text) for c in transcriber.transcribe(audio)]  # type: ignore[operator]
        if lines:
            segment = courses.add_segment(ctx.session, uuid.UUID(payload["lecture_id"]), lines, transcriber.name)
            jobs.enqueue(
                ctx.session, "process_segment", {"segment_id": str(segment.id)}, subject=f"segment:{segment.id}"
            )
            ctx.log(AGENT, "info", f"{len(lines)} lines transcribed into segment {segment.position + 1}")
            jobs.set_result(ctx.session, ctx.job_id, {"speech_found": True, "segment_id": str(segment.id)})
        else:
            ctx.log(AGENT, "info", "no speech found in this capture")
            jobs.set_result(ctx.session, ctx.job_id, {"speech_found": False})  # so the learner can be told
        done = True
    finally:
        if done or last_try:
            audio.unlink(missing_ok=True)
