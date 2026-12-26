"""The Tutor (F5): writes 2-3 questions per segment, and fixes a question once when the Reviewer flags it.

It is shown the segment's screenshots too (F21), and may rest a question on one when the answer is shown, not said.
"""

from collections.abc import Sequence

from vb.agents.calls import Maker, ask
from vb.agents.schemas import DraftQuestion, TutorFixReply, TutorReply
from vb.agents.screenshots import SegmentShot, describe
from vb.core.jobs.runner import JobContext
from vb.courses.schemas import Concept, Segment
from vb.llm.provider import LLMProvider

AGENT = "Tutor"
MAX_QUESTIONS = 3  # F5: 2-3 per segment


def write_questions(
    ctx: JobContext,
    provider: LLMProvider,
    segment: Segment,
    concepts: list[Concept],
    course_concepts: list[Concept],
    shots: Sequence[SegmentShot] = (),
    goal: str = "No goal given.",
) -> tuple[list[DraftQuestion], Maker]:
    """Questions about this segment's concepts, and who wrote them (prompt version and model, as really used).

    Other course concepts are offered for wrong options, which is how confusions are detected later.
    """
    taught = {c.id for c in concepts}
    inputs = {
        "concepts": _describe(concepts),
        "other_concepts": "\n".join(f"- {c.name}" for c in course_concepts if c.id not in taught) or "none yet",
        "screenshots": describe(list(shots)),
        "lines": plain_lines(segment),
        "goal": goal,  # F27: shapes the kind of question, never what counts as right
    }
    answer = ask(ctx, provider, AGENT, "tutor", inputs, TutorReply, images=[s.image for s in shots])
    questions = answer.parsed.questions
    if len(questions) > MAX_QUESTIONS:
        ctx.log(AGENT, "info", f"wrote {len(questions)} questions; keeping the first {MAX_QUESTIONS}")
        questions = questions[:MAX_QUESTIONS]
    elif len(questions) < 2:
        ctx.log(AGENT, "info", f"wrote only {len(questions)} question(s)")
    return questions, answer.maker


def fix_question(
    ctx: JobContext,
    provider: LLMProvider,
    segment: Segment,
    concepts: list[Concept],
    question: DraftQuestion,
    problems: list[str],
    shots: Sequence[SegmentShot] = (),
    goal: str = "No goal given.",
) -> tuple[TutorFixReply, Maker]:
    """One attempt to correct a flagged question, given the Reviewer's reasons; and who wrote the fix."""
    inputs = {
        "concepts": _describe(concepts),
        "lines": plain_lines(segment),
        "question": question.model_dump_json(),
        "screenshots": describe(list(shots)),
        "goal": goal,
        "problems": "\n".join(f"- {p}" for p in problems),
    }
    answer = ask(ctx, provider, AGENT, "tutor_fix", inputs, TutorFixReply, images=[s.image for s in shots])
    return answer.parsed, answer.maker


def plain_lines(segment: Segment) -> str:
    """Just the words, one line each: no numbers or times that could end up inside a quote."""
    return "\n".join(line.text for line in segment.lines)


def _describe(concepts: list[Concept]) -> str:
    return "\n".join(f"- {c.name}: {c.summary}" for c in concepts)
