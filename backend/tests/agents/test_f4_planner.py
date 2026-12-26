"""F4 and F18: the Planner proposes concepts and links; code keeps only what checks out."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from vb.agents.planner import plan
from vb.agents.schemas import PlannerReply, ProposedConcept, ProposedLink
from vb.core.jobs.runner import JobContext
from vb.courses.repository import (
    concepts_for,
    find_or_create_concept,
    prerequisites_for,
    task_statements_for_course,
)
from vb.courses.schemas import Course, Segment
from vb.llm.fake import FakeProvider

NewSegment = Callable[..., tuple[Course, Segment]]  # the new_segment fixture (tests/agents/conftest.py)
ReadLog = Callable[[JobContext], list[tuple[str, str, str]]]

SHARED = ProposedConcept(
    name="Shared responsibility model",
    summary="AWS and the customer split security.",
    lines=[0, 1, 3],
    task_statement="2.1",
)
OF_THE_CLOUD = ProposedConcept(
    name="Security of the cloud", summary="What AWS secures.", lines=[1, 2], task_statement="2.1"
)


def planner(*concepts: ProposedConcept, links: list[ProposedLink] | None = None) -> FakeProvider:
    reply = PlannerReply(concepts=list(concepts), prerequisites=links or [])
    return FakeProvider({PlannerReply: reply.model_dump_json()})


def test_f4_concepts_are_stored_with_where_they_were_taught_and_their_task_statement(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    course, segment = new_segment()
    [concept] = plan(ctx, planner(SHARED), course, segment)

    task_statements = {t.code: t.id for t in task_statements_for_course(session, course.id)}
    assert (concept.name, concept.first_segment_id) == ("Shared responsibility model", segment.id)
    assert concept.task_statement_id == task_statements["2.1"]
    assert concepts_for(session, course.id) == [concept]


def test_f4_the_planner_sees_numbered_lines_the_outline_and_known_concepts(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    course, segment = new_segment()
    find_or_create_concept(session, course.id, "Amazon EC2", "Virtual servers.", segment.id)
    provider = planner(SHARED)
    plan(ctx, provider, course, segment)

    [(_, sent)] = provider.calls
    assert "[1] 00:05 AWS is responsible for security of the cloud:" in sent  # lines numbered from 0, with times
    assert "2.1: Understand the AWS shared responsibility model." in sent
    assert "- Amazon EC2" in sent  # so it can reuse the name instead of inventing a near-duplicate


def test_f4_a_concept_that_cites_no_real_line_is_rejected_and_logged(
    session: Session, ctx: JobContext, new_segment: NewSegment, read_log: ReadLog
) -> None:
    course, segment = new_segment()
    ghost = ProposedConcept(name="Edge locations", summary="?", lines=[12], task_statement=None)
    assert [c.name for c in plan(ctx, planner(SHARED, ghost), course, segment)] == ["Shared responsibility model"]
    assert (
        "Planner",
        "flag",
        "dropped concept 'Edge locations': cites line 12, but the segment has lines 0-4 only",
    ) in (read_log(ctx))


def test_f18_an_invented_task_statement_is_rejected(
    session: Session, ctx: JobContext, new_segment: NewSegment, read_log: ReadLog
) -> None:
    course, segment = new_segment()
    invented = SHARED.model_copy(update={"task_statement": "2.9"})
    assert plan(ctx, planner(invented), course, segment) == []
    assert concepts_for(session, course.id) == []
    assert (
        "Planner",
        "flag",
        "dropped concept 'Shared responsibility model': task statement 2.9 is not in the exam outline",
    ) in read_log(ctx)


def test_f18_a_course_without_an_outline_maps_nothing(
    session: Session, ctx: JobContext, new_segment: NewSegment
) -> None:
    course, segment = new_segment(exam_code=None)
    outside = SHARED.model_copy(update={"task_statement": None})
    provider = planner(outside)
    [concept] = plan(ctx, provider, course, segment)
    assert concept.task_statement_id is None
    assert "none: this course has no exam outline" in provider.calls[0][1]


def test_f4_a_concept_taught_earlier_is_reused_not_duplicated(
    session: Session, ctx: JobContext, new_segment: NewSegment, read_log: ReadLog
) -> None:
    course, segment = new_segment()
    earlier, _ = find_or_create_concept(session, course.id, "Shared responsibility model", "Earlier.", segment.id)
    plural = SHARED.model_copy(update={"name": "shared responsibility models"})
    assert plan(ctx, planner(plural), course, segment) == [earlier]
    assert len(concepts_for(session, course.id)) == 1
    assert ("Planner", "info", "concept 'shared responsibility models': reused 'Shared responsibility model'") in (
        read_log(ctx)
    )


def test_f4_links_start_as_proposed_and_a_loop_or_unknown_concept_is_refused(
    session: Session, ctx: JobContext, new_segment: NewSegment, read_log: ReadLog
) -> None:
    course, segment = new_segment()
    links = [
        ProposedLink(concept="Shared responsibility model", requires="Security of the cloud"),
        ProposedLink(concept="Security of the cloud", requires="Shared responsibility model"),  # the reverse: a loop
        ProposedLink(concept="Shared responsibility model", requires="Cloud computing"),  # never taught
    ]
    shared, of_the_cloud = plan(ctx, planner(SHARED, OF_THE_CLOUD, links=links), course, segment)

    [link] = prerequisites_for(session, course.id)
    assert (link.concept_id, link.requires_id, link.status) == (shared.id, of_the_cloud.id, "proposed")
    log = read_log(ctx)
    assert (
        "Planner",
        "flag",
        "refused link 'Security of the cloud' requires 'Shared responsibility model': it would create a loop",
    ) in log
    assert (
        "Planner",
        "info",
        "skipped link 'Shared responsibility model' requires 'Cloud computing': not a concept of this course",
    ) in log
