"""Questions from the learner's own note (F29): "Quiz me on my notes". Runs as the "note_questions" job.

Research §12.4: notes help most when reviewed by self-testing, not rereading. The Tutor writes 2-3 questions from the
note, each about a concept the course already has; the Reviewer checks each quote is in the note, word for word, and
solves the question from the quote alone. A question that fails is dropped (there is no fix step for notes). Kept
questions cite the note and join the learner's reviews; they stay out of the lecture's own quiz.
"""

import uuid
from typing import Any

from vb.agents.calls import ask
from vb.agents.goals import goal_text
from vb.agents.reviewer import AGENT as REVIEWER
from vb.agents.reviewer import Shuffle, random_order, review
from vb.agents.schemas import TutorReply
from vb.agents.tutor import AGENT as TUTOR
from vb.agents.tutor import MAX_QUESTIONS
from vb.core.config import get_settings
from vb.core.jobs.runner import Handler, JobContext
from vb.courses import repository as courses
from vb.courses.schemas import Segment, TranscriptLine
from vb.llm.provider import LLMProvider
from vb.llm.service import provider_from_settings
from vb.notes import repository as notes
from vb.quiz.repository import create_item


def note_questions_handler(provider: LLMProvider | None = None, shuffle: Shuffle = random_order) -> Handler:
    def handle(payload: dict[str, Any], ctx: JobContext) -> None:
        chosen = provider or provider_from_settings(get_settings())
        note_questions(ctx, chosen, uuid.UUID(payload["note_id"]), shuffle)

    return handle


def note_questions(ctx: JobContext, provider: LLMProvider, note_id: uuid.UUID, shuffle: Shuffle = random_order) -> None:
    found = notes.get_note(ctx.session, note_id)
    if found is None:
        ctx.log(TUTOR, "info", "the note was deleted before questions were written")
        return
    note, learner_id = found
    course = courses.get_course_for(ctx.session, note.course_id, learner_id)
    concepts = courses.concepts_for(ctx.session, note.course_id)
    if course is None or not concepts:
        ctx.log(TUTOR, "info", "the course has no concepts yet, so there is nothing to ask about")
        return

    lines = [line.strip() for line in note.text.splitlines() if line.strip()]
    # The note as a "segment" of lines, so the Reviewer's quote check and blind solve work exactly as for lectures.
    as_segment = Segment(
        id=note.id,
        lecture_id=note.lecture_id or uuid.uuid4(),
        position=0,
        start_s=None,
        end_s=None,
        lines=[TranscriptLine(start=None, end=None, text=line) for line in lines],
    )
    inputs = {
        "goal": goal_text(course.goal, course.exam_code),
        "concepts": "\n".join(f"- {c.name}: {c.summary}" for c in concepts),
        "note": "\n".join(lines),
    }
    answer = ask(ctx, provider, TUTOR, "tutor_note", inputs, TutorReply)
    prompt_version, model = answer.maker
    by_name = {c.id: c for c in concepts}
    kept = 0
    for n, draft in enumerate(answer.parsed.questions[:MAX_QUESTIONS], start=1):
        verdict = review(ctx, provider, draft, as_segment, concepts, concepts, shuffle)
        if verdict.concept_id is None:
            ctx.log(REVIEWER, "info", f"q{n} not stored: it tests no concept of this course")
            continue
        status = "live" if verdict.passed else "dropped"
        ctx.log(REVIEWER, "info" if verdict.passed else "flag", f"q{n} {status}: {'; '.join(verdict.problems) or 'ok'}")
        create_item(
            ctx.session,
            concept_id=verdict.concept_id,
            segment_id=by_name[verdict.concept_id].first_segment_id,  # where the concept was first taught
            question=draft.question,
            options=draft.options,
            key_index=draft.key_index,
            cited_start_s=note.at_s,  # the note's moment, if it has one
            cited_end_s=note.at_s,
            cited_quote=draft.quote,
            distractor_concepts=verdict.option_concept_ids,
            status=status,
            review_log=[{"step": "check", "passed": verdict.passed, "problems": verdict.problems}],
            prompt_version=prompt_version,
            model=model,
            note_id=note.id,
        )
        kept += verdict.passed
    ctx.log(TUTOR, "info", f"{kept} question(s) from the note are ready")
