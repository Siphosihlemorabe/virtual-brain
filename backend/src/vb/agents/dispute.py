"""F20: the Reviewer re-checks a question a learner reported as wrong, then code applies the verdict.

Code first: if the quote isn't in the transcript or the options are broken, the question is wrong without asking
the model. Otherwise the model judges, from the transcript and quote, with the learner's objection as evidence.
An image-based question (F21) is judged from its screenshot instead (its quote is text on a slide, never in the
transcript), and a question from the learner's note (F29) against that note; if the screenshot or note has
been deleted, nothing can settle it, so it is unclear.
Runs as the "review_report" job. Safe to run twice: a report that is no longer pending is left alone.
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from vb.agents.calls import ask
from vb.agents.checks import check_options, find_quote
from vb.agents.reviewer import LETTERS
from vb.agents.schemas import DisputeReply
from vb.agents.screenshots import clock
from vb.agents.tutor import plain_lines
from vb.capture import repository as screenshots
from vb.capture.images import ImageNotFound, image_store
from vb.core.config import get_settings
from vb.core.db import utcnow
from vb.core.jobs.runner import Handler, JobContext
from vb.courses.repository import get_segment
from vb.courses.schemas import TranscriptLine
from vb.learning.brain import rebuild_concept
from vb.llm.provider import Image, LLMProvider
from vb.llm.service import provider_from_settings
from vb.notes import repository as notes
from vb.quiz import repository as quiz

AGENT = "Reviewer"
# What each verdict does to the learner's answers to that question (F20).
EXCLUDE = {"ai_wrong": "ai_wrong", "unclear": "disputed_unclear"}


def review_report_handler(provider: LLMProvider | None = None) -> Handler:
    def handle(payload: dict[str, Any], ctx: JobContext) -> None:
        review_report(ctx, provider or provider_from_settings(get_settings()), uuid.UUID(payload["report_id"]))

    return handle


def review_report(ctx: JobContext, provider: LLMProvider, report_id: uuid.UUID) -> None:
    report = quiz.get_report(ctx.session, report_id)
    if report is None:
        raise LookupError(f"report {report_id} not found")
    if report.outcome != "pending":
        ctx.log(AGENT, "info", "this report was already reviewed; nothing to do")
        return
    item = quiz.get_item(ctx.session, report.item_id)
    found = get_segment(ctx.session, item.segment_id) if item else None
    if item is None or found is None:
        raise LookupError(f"the question or segment of report {report_id} is gone")
    _, segment = found

    problems = check_options(item.options, item.key_index)
    shot = _screenshot(ctx.session, item.screenshot_id) if item.screenshot_id else None
    found_note = notes.get_note(ctx.session, item.note_id) if item.note_id else None
    if found_note is not None:  # F29: the evidence is the learner's note, not the transcript
        note_lines = [line for line in found_note[0].text.splitlines() if line.strip()]
        segment = segment.model_copy(
            update={"lines": [TranscriptLine(start=None, end=None, text=line) for line in note_lines]}
        )
    evidence_gone = (item.screenshot_id is not None and shot is None) or (item.note_id is not None and not found_note)
    if not evidence_gone and item.screenshot_id is None and find_quote(item.cited_quote, segment.lines) is None:
        problems.insert(0, "the quote was not found in this segment's transcript")
    if problems:
        verdict, note = "ai_wrong", "; ".join(problems)
        ctx.log(AGENT, "flag", f"report checked in code: {note}")
    elif evidence_gone:
        what = "screenshot" if item.screenshot_id is not None else "note"
        verdict, note = "unclear", f"The {what} this question rests on was deleted, so it can't be checked."
        ctx.log(AGENT, "info", f"report verdict: unclear: {note}")
    else:
        options = "\n".join(
            f"{LETTERS[i]}. {text}" + ("  (marked correct)" if i == item.key_index else "")
            for i, text in enumerate(item.options)
        )
        inputs = {
            "question": item.question,
            "options": options,
            "quote": item.cited_quote,
            "lines": plain_lines(segment),
            "objection": report.reason or "",
        }
        if shot is None:
            reply = ask(ctx, provider, AGENT, "reviewer_dispute", inputs, DisputeReply).parsed
        else:  # judged from the screenshot the question rests on
            reply = ask(ctx, provider, AGENT, "reviewer_dispute_image", inputs, DisputeReply, images=[shot]).parsed
        verdict, note = reply.verdict, reply.explanation
        ctx.log(AGENT, "flag" if verdict == "ai_wrong" else "info", f"report verdict: {verdict}: {note}")

    if verdict == "ai_wrong":
        quiz.retire_item(ctx.session, item.id)  # out of use for everyone
    if verdict in EXCLUDE:
        excluded = quiz.exclude_attempts(ctx.session, report.learner_id, item.id, EXCLUDE[verdict], report.id)
        ctx.log(AGENT, "info", f"{excluded} answer(s) no longer count for the Brain")
    quiz.resolve_report(ctx.session, report.id, verdict, note)
    if verdict in EXCLUDE:  # answers stopped counting: the Brain forgets what it learned from them
        rebuild_concept(ctx.session, report.learner_id, item.concept_id, now=utcnow())


def _screenshot(session: Session, screenshot_id: uuid.UUID) -> Image | None:
    """The screenshot an image-based question rests on, ready to show the model; None if it was deleted."""
    found = screenshots.get_screenshot(session, screenshot_id)
    if found is None:
        return None
    shot, key = found
    try:
        data = image_store().get(key)
    except ImageNotFound:
        return None
    return Image(label=f"Screenshot (at {clock(shot.at_s)})", media_type=shot.content_type, data=data)


def evaluation_cases(session: Session) -> list[dict[str, Any]]:
    """Every question a learner showed to be wrong, in the evaluation set's shape plus the objection (F20).

    Cases are exported for a person to review, not written into the set automatically: they come from course
    transcripts, so each one is rewritten in our own words before it joins backend/tests/eval/reviewer_cases.json.
    """
    cases = []
    for report in quiz.reports_with_outcome(session, "ai_wrong"):
        item = quiz.get_item(session, report.item_id)
        found = get_segment(session, item.segment_id) if item else None
        if item is None or found is None:
            continue
        cases.append(
            {
                "id": f"reported-{report.id}",
                "fault": "reported_by_learner",
                "question": {
                    "question": item.question,
                    "options": item.options,
                    "key_index": item.key_index,
                    "quote": item.cited_quote,
                    "prompt_version": item.prompt_version,
                },
                "objection": report.reason,
                "reviewer_note": report.reviewer_note,
                "transcript_lines": [line.model_dump() for line in found[1].lines],
            }
        )
    return cases


def main() -> None:
    """uv run python -m vb.agents.dispute   → data/validation/reported-cases.json (git-ignored: course content)."""
    import json
    from pathlib import Path

    from vb.core.db import session_maker

    out = Path(__file__).resolve().parents[4] / "data" / "validation" / "reported-cases.json"
    with session_maker()() as session:
        cases = evaluation_cases(session)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cases, indent=2, default=str), encoding="utf-8")
    print(f"{len(cases)} reported case(s) written to {out}")


if __name__ == "__main__":
    main()
