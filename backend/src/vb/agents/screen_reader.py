"""The screen reader (F25): what each screenshot shows, and a course's own quiz questions.

Runs as the "read_screenshot" job, queued for every kept screenshot. Research §11.2-11.3: a vision model labels the
picture (video, quiz, coding exercise, other); for a quiz it writes out the question and options, the Reviewer checks
each part against the screenshot alone and anything it can't find is dropped, and the question is linked to concepts
the course already has (none: kept as course content only). Nothing here counts as evidence about the learner: that
needs their own word that it was a first try without a hint (M9c).
"""

import uuid
from typing import Any

from vb.agents.calls import ask
from vb.agents.checks import normalize_name
from vb.agents.schemas import QuizCheckReply, QuizConceptsReply, ScreenReading
from vb.agents.screenshots import clock
from vb.capture import repository as screenshots
from vb.capture.images import ImageNotFound, image_store
from vb.core.config import get_settings
from vb.core.jobs.runner import Handler, JobContext
from vb.courses.repository import concepts_for, lecture_course_id
from vb.llm.provider import Image, LLMProvider
from vb.llm.service import provider_from_settings

AGENT = "Screen reader"
REVIEWER = "Reviewer"


def read_screenshot_handler(provider: LLMProvider | None = None) -> Handler:
    def handle(payload: dict[str, Any], ctx: JobContext) -> None:
        chosen = provider or provider_from_settings(get_settings())
        read_screenshot(ctx, chosen, uuid.UUID(payload["screenshot_id"]))

    return handle


def read_screenshot(ctx: JobContext, provider: LLMProvider, screenshot_id: uuid.UUID) -> None:
    found = screenshots.get_screenshot(ctx.session, screenshot_id)
    if found is None:
        ctx.log(AGENT, "info", "the screenshot was deleted before it was read")
        return
    shot, key = found
    try:
        data = image_store().get(key)
    except ImageNotFound:
        ctx.log(AGENT, "info", "the screenshot's image is gone")
        return
    image = Image(label=f"Screenshot (at {clock(shot.at_s)})", media_type=shot.content_type, data=data)

    reading = ask(ctx, provider, AGENT, "screen_reader", {}, ScreenReading, images=[image]).parsed
    screenshots.set_reading(ctx.session, screenshot_id, reading.kind, reading.text)  # F25 kind, F29 text
    ctx.log(AGENT, "info", f"screenshot at {clock(shot.at_s)}: {reading.kind}")
    if reading.kind != "quiz" or not reading.question or len(reading.options) < 2:
        return

    options = _checked_options(ctx, provider, image, reading.question, reading.options)
    if options is None:
        return
    course_id = lecture_course_id(ctx.session, shot.lecture_id)
    concept_ids = _concepts(ctx, provider, course_id, reading.question, options) if course_id else []
    screenshots.add_course_quiz(ctx.session, screenshot_id, shot.lecture_id, reading.question, options, concept_ids)
    ctx.log(AGENT, "info", f"course quiz kept, testing {len(concept_ids)} concept(s)")


def _checked_options(
    ctx: JobContext, provider: LLMProvider, image: Image, question: str, options: list[str]
) -> list[str] | None:
    """The options the Reviewer found on the screenshot, or None if the question itself isn't there (or < 2 are)."""
    inputs = {"question": question, "options": "\n".join(f"{n}. {o}" for n, o in enumerate(options, start=1))}
    check = ask(ctx, provider, REVIEWER, "reviewer_quiz_check", inputs, QuizCheckReply, images=[image]).parsed
    if not check.question_visible:
        ctx.log(REVIEWER, "flag", "the written-out quiz question is not on the screenshot; dropped")
        return None
    if len(check.options_visible) != len(options):
        ctx.log(REVIEWER, "flag", "the check didn't answer once per option; dropped")
        return None
    kept = [option for option, visible in zip(options, check.options_visible, strict=True) if visible]
    if len(kept) < len(options):
        ctx.log(REVIEWER, "flag", f"{len(options) - len(kept)} option(s) not on the screenshot; dropped them")
    if len(kept) < 2:
        ctx.log(REVIEWER, "flag", "fewer than 2 options left; quiz dropped")
        return None
    return kept


def _concepts(
    ctx: JobContext, provider: LLMProvider, course_id: uuid.UUID, question: str, options: list[str]
) -> list[uuid.UUID]:
    """The course concepts the question tests. Names the course doesn't have are ignored (the model only proposes)."""
    known = {c.normalized_name: c.id for c in concepts_for(ctx.session, course_id)}
    if not known:
        return []
    inputs = {
        "question": question,
        "options": "\n".join(f"- {o}" for o in options),
        "concepts": "\n".join(f"- {c.name}" for c in concepts_for(ctx.session, course_id)),
    }
    reply = ask(ctx, provider, AGENT, "quiz_concepts", inputs, QuizConceptsReply).parsed
    found = [known[n] for n in (normalize_name(name) for name in reply.concepts) if n in known]
    return list(dict.fromkeys(found))  # each once, in order
