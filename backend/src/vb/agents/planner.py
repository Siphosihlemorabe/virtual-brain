"""The Planner (F4, F18): which concepts a segment teaches, and which concepts need others first.

The model proposes; code keeps a concept only if it cites real lines and a real task statement, reuses a concept
the course already has, and refuses any link that would create a loop.
"""

from vb.agents.calls import ask
from vb.agents.checks import check_cited_lines, check_task_statement, normalize_name
from vb.agents.goals import goal_text
from vb.agents.schemas import PlannerReply, ProposedLink
from vb.core.jobs.runner import JobContext
from vb.courses.repository import (
    concepts_for,
    find_or_create_concept,
    propose_prerequisite,
    task_statements_for_course,
)
from vb.courses.schemas import Concept, Course, Segment
from vb.llm.provider import LLMProvider

AGENT = "Planner"
NO_OUTLINE = "none: this course has no exam outline, so use null for every concept"


def plan(ctx: JobContext, provider: LLMProvider, course: Course, segment: Segment) -> list[Concept]:
    """The concepts this segment teaches (new or reused), in the order proposed. Links are stored as proposed."""
    statements = task_statements_for_course(ctx.session, course.id)
    known = concepts_for(ctx.session, course.id)
    inputs = {
        "course": course.name,
        "goal": goal_text(course.goal, course.exam_code),  # F27
        "task_statements": "\n".join(f"{t.code}: {t.text}" for t in statements) or NO_OUTLINE,
        "known_concepts": "\n".join(f"- {c.name}" for c in known) or "none yet",
        "lines": numbered_lines(segment),
    }
    reply = ask(ctx, provider, AGENT, "planner", inputs, PlannerReply).parsed

    statement_ids = {t.code: t.id for t in statements}
    taught: list[Concept] = []
    for proposed in reply.concepts:
        problems = check_cited_lines(proposed.lines, len(segment.lines))
        problems += check_task_statement(proposed.task_statement, statement_ids.keys())
        if problems:
            ctx.log(AGENT, "flag", f"dropped concept {proposed.name!r}: {'; '.join(problems)}")
            continue
        statement_id = statement_ids[proposed.task_statement] if proposed.task_statement else None
        concept, created = find_or_create_concept(
            ctx.session, course.id, proposed.name, proposed.summary, segment.id, statement_id
        )
        ctx.log(AGENT, "info", f"concept {proposed.name!r}: " + ("new" if created else f"reused {concept.name!r}"))
        if concept not in taught:  # two proposals can be the same concept ("S3 bucket", "S3 buckets")
            taught.append(concept)

    _propose_links(ctx, course, reply.prerequisites)
    return taught


def _propose_links(ctx: JobContext, course: Course, links: list[ProposedLink]) -> None:
    by_name = {c.normalized_name: c for c in concepts_for(ctx.session, course.id)}
    for link in links:
        label = f"link {link.concept!r} requires {link.requires!r}"
        concept, requires = by_name.get(normalize_name(link.concept)), by_name.get(normalize_name(link.requires))
        if concept is None or requires is None:
            ctx.log(AGENT, "info", f"skipped {label}: not a concept of this course")
            continue
        result = propose_prerequisite(ctx.session, concept.id, requires.id)
        if result == "added":
            ctx.log(AGENT, "info", f"proposed {label}")
        elif result == "cycle":
            ctx.log(AGENT, "flag", f"refused {label}: it would create a loop")
        elif result == "duplicate":
            ctx.log(AGENT, "info", f"{label}: already proposed")


def numbered_lines(segment: Segment) -> str:
    """Transcript lines numbered from 0, with start times when there are any: "[1] 00:05 AWS is responsible…"."""
    return "\n".join(
        f"[{n}] {_clock(line.start)} {line.text}" if line.start is not None else f"[{n}] {line.text}"
        for n, line in enumerate(segment.lines)
    )


def _clock(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 60:02d}:{whole % 60:02d}"
