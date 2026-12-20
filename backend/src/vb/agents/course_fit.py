"""Does a new lecture fit its course (F28)? The model gives a 0-1 score and a reason; code decides.

Research §12.3: no published method was found, and concept names are only 51% stable on a real lecture (M2d), so the
judge compares meaning, waits until the course has enough concepts, and its false alarms are measured on hand-labelled
lectures before the learner is ever asked (setting VB_COURSE_FIT_QUESTIONS). Nothing moves here.
"""

from vb.agents.calls import ask
from vb.agents.goals import goal_text
from vb.agents.schemas import CourseFitReply
from vb.core.jobs.runner import JobContext
from vb.courses import repository as courses
from vb.courses.schemas import Concept, Course, Lecture, Segment
from vb.llm.provider import LLMProvider

AGENT = "Planner"
FIT_THRESHOLD = 0.5  # below this, the lecture doesn't fit
MIN_CONCEPTS = 10  # a younger course has too little to compare with


def fits(score: float) -> bool:
    return score >= FIT_THRESHOLD


def worth_judging(source: str, position: int, other_concepts: int, already_judged: bool) -> bool:
    """Only a captured lecture's first segment, once, and only when the course already knows enough concepts."""
    return source == "capture" and position == 0 and other_concepts >= MIN_CONCEPTS and not already_judged


def judge_fit(
    ctx: JobContext, provider: LLMProvider, course: Course, lecture: Lecture, segment: Segment, taught: list[Concept]
) -> None:
    others = [c for c in courses.concepts_for(ctx.session, course.id) if c.id not in {t.id for t in taught}]
    inputs = {
        "course": course.name,
        "goal": goal_text(course.goal, course.exam_code),
        "course_concepts": "\n".join(f"- {c.name}" for c in others),
        "segment_concepts": "\n".join(f"- {c.name}: {c.summary}" for c in taught) or "none found",
        "lines": "\n".join(line.text for line in segment.lines[:40]),
    }
    reply = ask(ctx, provider, AGENT, "course_fit", inputs, CourseFitReply).parsed
    score = min(1.0, max(0.0, reply.fit))
    status = "fits" if fits(score) else "asked"
    fit = lecture.fit.model_dump() if lecture.fit else {}
    courses.set_lecture_fit(ctx.session, lecture.id, {**fit, "score": score, "reason": reply.reason, "status": status})
    ctx.log(AGENT, "info", f"course fit {score:.2f}: {'fits' if status == 'fits' else 'may not fit'} ({reply.reason})")
