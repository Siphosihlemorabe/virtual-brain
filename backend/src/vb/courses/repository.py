"""The only code that reads or writes the courses tables (rule P2). Functions never commit."""

import uuid
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from vb.agents.checks import normalize_name, would_create_cycle
from vb.core.db import delete_ids, utcnow
from vb.courses.models import (
    ConceptRecord,
    CourseRecord,
    ExamDomainRecord,
    ExamSkeletonRecord,
    LectureRecord,
    PrerequisiteRecord,
    SegmentRecord,
    TaskStatementRecord,
)
from vb.courses.schemas import (
    Concept,
    Course,
    CourseTaskStatement,
    ExamDomain,
    ExamSkeleton,
    Goal,
    Lecture,
    LectureFit,
    Prerequisite,
    Segment,
    TaskStatement,
    TranscriptLine,
)
from vb.courses.transcripts import Cue

# ---------------------------------------------------------------- exam skeletons (F18)


def ensure_exam_skeleton(session: Session, data: dict[str, Any]) -> bool:
    """Store an exam skeleton from its JSON data unless it is already there. Returns True if it was added."""
    if session.scalars(select(ExamSkeletonRecord).where(ExamSkeletonRecord.code == data["code"])).first():
        return False
    skeleton = ExamSkeletonRecord(code=data["code"], name=data["name"], guide_version=data["guide_version"])
    session.add(skeleton)
    session.flush()
    for d in data["domains"]:
        domain = ExamDomainRecord(skeleton_id=skeleton.id, code=d["code"], name=d["name"], weight=d["weight"])
        session.add(domain)
        session.flush()
        session.add_all(
            TaskStatementRecord(domain_id=domain.id, code=t["code"], text=t["text"]) for t in d["task_statements"]
        )
    session.flush()
    return True


def list_exam_skeletons(session: Session) -> list[ExamSkeleton]:
    skeletons = session.scalars(select(ExamSkeletonRecord).order_by(ExamSkeletonRecord.code)).all()
    return [_skeleton(session, s) for s in skeletons]


def _skeleton(session: Session, record: ExamSkeletonRecord) -> ExamSkeleton:
    domains = session.scalars(
        select(ExamDomainRecord).where(ExamDomainRecord.skeleton_id == record.id).order_by(ExamDomainRecord.code)
    ).all()
    return ExamSkeleton(
        code=record.code,
        name=record.name,
        guide_version=record.guide_version,
        domains=[
            ExamDomain(
                code=d.code,
                name=d.name,
                weight=d.weight,
                task_statements=[
                    TaskStatement(code=t.code, text=t.text)
                    for t in session.scalars(
                        select(TaskStatementRecord)
                        .where(TaskStatementRecord.domain_id == d.id)
                        .order_by(TaskStatementRecord.code)
                    )
                ],
            )
            for d in domains
        ],
    )


def skeleton_id_for(session: Session, exam_code: str) -> uuid.UUID | None:
    return session.scalars(select(ExamSkeletonRecord.id).where(ExamSkeletonRecord.code == exam_code)).first()


def task_statements_for_course(session: Session, course_id: uuid.UUID) -> list[CourseTaskStatement]:
    """The task statements of the course's exam outline, in order; empty for a course in dynamic mode."""
    stmt = (
        select(TaskStatementRecord)
        .join(ExamDomainRecord, TaskStatementRecord.domain_id == ExamDomainRecord.id)
        .join(CourseRecord, CourseRecord.skeleton_id == ExamDomainRecord.skeleton_id)
        .where(CourseRecord.id == course_id)
        .order_by(ExamDomainRecord.code, TaskStatementRecord.code)
    )
    return [CourseTaskStatement(id=t.id, code=t.code, text=t.text) for t in session.scalars(stmt)]


# ---------------------------------------------------------------- courses


def create_course(
    session: Session,
    learner_id: uuid.UUID,
    name: str,
    platform: str | None,
    skeleton_id: uuid.UUID | None,
    goal: dict[str, Any] | None = None,
) -> Course:
    record = CourseRecord(learner_id=learner_id, name=name, platform=platform, skeleton_id=skeleton_id, goal=goal)
    session.add(record)
    session.flush()
    return _course(session, record)


def set_goal(session: Session, course_id: uuid.UUID, goal: dict[str, Any] | None) -> Course | None:
    """Change the course's goal (F27). Questions already written stay as they are."""
    record = session.get(CourseRecord, course_id)
    if record is None:
        return None
    record.goal = goal
    session.flush()
    return _course(session, record)


def concept_exam_weights(session: Session, course_id: uuid.UUID) -> dict[uuid.UUID, float]:
    """Each concept's exam domain weight (its share of the exam, F18); concepts outside the outline are left out."""
    stmt = (
        select(ConceptRecord.id, ExamDomainRecord.weight)
        .join(TaskStatementRecord, TaskStatementRecord.id == ConceptRecord.task_statement_id)
        .join(ExamDomainRecord, ExamDomainRecord.id == TaskStatementRecord.domain_id)
        .where(ConceptRecord.course_id == course_id)
    )
    return {concept_id: weight for concept_id, weight in session.execute(stmt)}


def courses_for(session: Session, learner_id: uuid.UUID) -> list[Course]:
    stmt = select(CourseRecord).where(CourseRecord.learner_id == learner_id).order_by(CourseRecord.created_at)
    return [_course(session, r) for r in session.scalars(stmt)]


def get_course_for(session: Session, course_id: uuid.UUID, learner_id: uuid.UUID) -> Course | None:
    """The course, only if it belongs to this learner (one learner never sees another's courses)."""
    record = session.get(CourseRecord, course_id)
    return _course(session, record) if record and record.learner_id == learner_id else None


def _course(session: Session, record: CourseRecord) -> Course:
    exam_code = None
    if record.skeleton_id is not None:
        skeleton = session.get(ExamSkeletonRecord, record.skeleton_id)
        exam_code = skeleton.code if skeleton else None
    goal = Goal.model_validate(record.goal) if record.goal else None
    days_left = (goal.target_date - utcnow().date()).days if goal and goal.target_date else None
    return Course(
        id=record.id,
        created_at=record.created_at,
        name=record.name,
        platform=record.platform,
        exam_code=exam_code,
        goal=goal,
        days_left=days_left,
    )


# ---------------------------------------------------------------- lectures and segments (F24)


def create_lecture(
    session: Session,
    course_id: uuid.UUID,
    title: str,
    source: str,
    segments: list[list[Cue]],
    study_session_id: uuid.UUID | None = None,
) -> Lecture:
    """Store a lecture and its segments. The caller has already checked the learner confirmed permission."""
    lecture = LectureRecord(
        course_id=course_id,
        title=title,
        source=source,
        permission_confirmed_at=utcnow(),
        study_session_id=study_session_id,
    )
    session.add(lecture)
    session.flush()
    for position, cues in enumerate(segments):
        session.add(
            SegmentRecord(
                lecture_id=lecture.id,
                position=position,
                start_s=cues[0].start,
                end_s=cues[-1].end,
                transcript=[{"start": c.start, "end": c.end, "text": c.text} for c in cues],
                transcriber=f"import:{source}",
            )
        )
    session.flush()
    return _lecture(session, lecture)


def add_segment(session: Session, lecture_id: uuid.UUID, cues: list[Cue], transcriber: str) -> Segment:
    """Append one segment to a lecture (e.g. a capture just transcribed), numbered after the ones it has."""
    count = session.scalar(
        select(func.count()).select_from(SegmentRecord).where(SegmentRecord.lecture_id == lecture_id)
    )
    record = SegmentRecord(
        lecture_id=lecture_id,
        position=count or 0,
        start_s=cues[0].start,
        end_s=cues[-1].end,
        transcript=[{"start": c.start, "end": c.end, "text": c.text} for c in cues],
        transcriber=transcriber,
    )
    session.add(record)
    session.flush()
    return _segment(record)


def lectures_for(session: Session, course_id: uuid.UUID) -> list[Lecture]:
    stmt = select(LectureRecord).where(LectureRecord.course_id == course_id).order_by(LectureRecord.created_at)
    return [_lecture(session, r) for r in session.scalars(stmt)]


def lecture_course_id(session: Session, lecture_id: uuid.UUID) -> uuid.UUID | None:
    record = session.get(LectureRecord, lecture_id)
    return record.course_id if record else None


def get_segment(session: Session, segment_id: uuid.UUID) -> tuple[Course, Segment] | None:
    """A segment with the course it belongs to, or None if there is no such segment."""
    record = session.get(SegmentRecord, segment_id)
    if record is None:
        return None
    lecture = session.get(LectureRecord, record.lecture_id)
    course = session.get(CourseRecord, lecture.course_id) if lecture else None
    if course is None:
        return None
    return _course(session, course), _segment(record)


def segment_ids_for_learner(session: Session, learner_id: uuid.UUID) -> list[uuid.UUID]:
    """Every segment of every course this learner has."""
    stmt = (
        select(SegmentRecord.id)
        .join(LectureRecord, SegmentRecord.lecture_id == LectureRecord.id)
        .join(CourseRecord, LectureRecord.course_id == CourseRecord.id)
        .where(CourseRecord.learner_id == learner_id)
    )
    return list(session.scalars(stmt))


def segments_for(session: Session, lecture_id: uuid.UUID) -> list[Segment]:
    stmt = select(SegmentRecord).where(SegmentRecord.lecture_id == lecture_id).order_by(SegmentRecord.position)
    return [_segment(r) for r in session.scalars(stmt)]


def _segment(record: SegmentRecord) -> Segment:
    return Segment(
        id=record.id,
        lecture_id=record.lecture_id,
        position=record.position,
        start_s=record.start_s,
        end_s=record.end_s,
        lines=[TranscriptLine(**line) for line in record.transcript],
    )


def _lecture(session: Session, record: LectureRecord) -> Lecture:
    count = session.scalar(select(func.count()).select_from(SegmentRecord).where(SegmentRecord.lecture_id == record.id))
    return Lecture(
        id=record.id,
        created_at=record.created_at,
        course_id=record.course_id,
        title=record.title,
        source=record.source,
        segment_count=count or 0,
        fit=LectureFit.model_validate(record.fit) if record.fit else None,
        study_session_id=record.study_session_id,
    )


# ---------------------------------------------------------------- concepts and prerequisites (F4)


def find_or_create_concept(
    session: Session,
    course_id: uuid.UUID,
    name: str,
    summary: str,
    first_segment_id: uuid.UUID,
    task_statement_id: uuid.UUID | None = None,
) -> tuple[Concept, bool]:
    """The course's concept with this name, reusing an existing one ("S3 buckets" = "s3 bucket").

    Returns (concept, True) if it was created. A reused concept keeps its first name, summary and segment.
    """
    normalized = normalize_name(name)
    existing = session.scalars(
        select(ConceptRecord).where(ConceptRecord.course_id == course_id, ConceptRecord.normalized_name == normalized)
    ).first()
    if existing:
        return _concept(existing), False
    record = ConceptRecord(
        course_id=course_id,
        name=name,
        normalized_name=normalized,
        summary=summary,
        first_segment_id=first_segment_id,
        task_statement_id=task_statement_id,
    )
    session.add(record)
    session.flush()
    return _concept(record), True


def concepts_for(session: Session, course_id: uuid.UUID) -> list[Concept]:
    stmt = select(ConceptRecord).where(ConceptRecord.course_id == course_id).order_by(ConceptRecord.created_at)
    return [_concept(r) for r in session.scalars(stmt)]


def propose_prerequisite(
    session: Session, concept_id: uuid.UUID, requires_id: uuid.UUID
) -> Literal["added", "duplicate", "cycle", "unknown"]:
    """Add "concept requires `requires`" as a proposed link, unless it would break the course's prerequisite graph.

    "unknown": either concept doesn't exist, or they are in different courses. "cycle": the link would create a loop.
    """
    concept, requires = session.get(ConceptRecord, concept_id), session.get(ConceptRecord, requires_id)
    if concept is None or requires is None or concept.course_id != requires.course_id:
        return "unknown"
    links = [(link.concept_id, link.requires_id) for link in prerequisites_for(session, concept.course_id)]
    if (concept_id, requires_id) in links:
        return "duplicate"
    if would_create_cycle(links, concept=concept_id, requires=requires_id):
        return "cycle"
    session.add(PrerequisiteRecord(concept_id=concept_id, requires_id=requires_id, status="proposed"))
    session.flush()
    return "added"


def prerequisites_for(session: Session, course_id: uuid.UUID) -> list[Prerequisite]:
    stmt = (
        select(PrerequisiteRecord)
        .join(ConceptRecord, PrerequisiteRecord.concept_id == ConceptRecord.id)
        .where(ConceptRecord.course_id == course_id)
        .order_by(PrerequisiteRecord.created_at)
    )
    return [
        Prerequisite(concept_id=r.concept_id, requires_id=r.requires_id, status=r.status) for r in session.scalars(stmt)
    ]


def _concept(record: ConceptRecord) -> Concept:
    return Concept(
        id=record.id,
        course_id=record.course_id,
        name=record.name,
        normalized_name=record.normalized_name,
        summary=record.summary,
        first_segment_id=record.first_segment_id,
        task_statement_id=record.task_statement_id,
    )


# ---------------------------------------------------------------- F28: course fit and moving lectures


def course_owner(session: Session, course_id: uuid.UUID) -> uuid.UUID | None:
    record = session.get(CourseRecord, course_id)
    return record.learner_id if record else None


def get_lecture(session: Session, lecture_id: uuid.UUID) -> Lecture | None:
    record = session.get(LectureRecord, lecture_id)
    return _lecture(session, record) if record else None


def set_lecture_fit(session: Session, lecture_id: uuid.UUID, fit: dict[str, Any] | None) -> None:
    record = session.get(LectureRecord, lecture_id)
    if record is not None:
        record.fit = fit  # a new dict, so the change is saved (JSON columns don't track edits inside)
        session.flush()


def set_lecture_course(session: Session, lecture_id: uuid.UUID, course_id: uuid.UUID) -> None:
    record = session.get(LectureRecord, lecture_id)
    if record is not None:
        record.course_id = course_id
        session.flush()


def fits_for_lectures(session: Session, lecture_ids: list[uuid.UUID]) -> list[LectureFit]:
    if not lecture_ids:
        return []
    query = select(LectureRecord.fit).where(LectureRecord.id.in_(lecture_ids), LectureRecord.fit.is_not(None))
    return [LectureFit.model_validate(fit) for fit in session.scalars(query) if fit]


def get_concept(session: Session, concept_id: uuid.UUID) -> Concept | None:
    record = session.get(ConceptRecord, concept_id)
    return _concept(record) if record else None


def find_concept(session: Session, course_id: uuid.UUID, name: str) -> Concept | None:
    """The course's concept with this name (compared normalised, "S3 buckets" = "s3 bucket"), if any."""
    query = select(ConceptRecord).where(
        ConceptRecord.course_id == course_id, ConceptRecord.normalized_name == normalize_name(name)
    )
    record = session.scalars(query).first()
    return _concept(record) if record else None


def concepts_first_taught_in(session: Session, segment_ids: list[uuid.UUID]) -> list[Concept]:
    if not segment_ids:
        return []
    query = select(ConceptRecord).where(ConceptRecord.first_segment_id.in_(segment_ids))
    return [_concept(r) for r in session.scalars(query)]


def move_concept(
    session: Session, concept_id: uuid.UUID, course_id: uuid.UUID, task_statement_id: uuid.UUID | None
) -> None:
    record = session.get(ConceptRecord, concept_id)
    if record is not None:
        record.course_id, record.task_statement_id = course_id, task_statement_id
        session.flush()


def drop_links_across_courses(session: Session, concept_ids: list[uuid.UUID]) -> None:
    """Prerequisite links between these concepts and concepts now in another course: a link only means something
    within one course."""
    for link in session.scalars(
        select(PrerequisiteRecord).where(
            PrerequisiteRecord.concept_id.in_(concept_ids) | PrerequisiteRecord.requires_id.in_(concept_ids)
        )
    ):
        a, b = session.get(ConceptRecord, link.concept_id), session.get(ConceptRecord, link.requires_id)
        if a is None or b is None or a.course_id != b.course_id:
            session.delete(link)
    session.flush()


def delete_concept(session: Session, concept_id: uuid.UUID) -> None:
    """An emptied concept, after a merge (F28): its links first, then the concept (rule P10: children first)."""
    for link in session.scalars(
        select(PrerequisiteRecord).where(
            (PrerequisiteRecord.concept_id == concept_id) | (PrerequisiteRecord.requires_id == concept_id)
        )
    ):
        session.delete(link)
    session.flush()
    record = session.get(ConceptRecord, concept_id)
    if record is not None:
        session.delete(record)
        session.flush()


# ---------------------------------------------------------------- F29: the study library


def concept_domains(session: Session, course_id: uuid.UUID) -> dict[uuid.UUID, tuple[str, str, float]]:
    """Each concept's exam domain as (code, name, weight); concepts outside the outline are left out."""
    stmt = (
        select(ConceptRecord.id, ExamDomainRecord.code, ExamDomainRecord.name, ExamDomainRecord.weight)
        .join(TaskStatementRecord, TaskStatementRecord.id == ConceptRecord.task_statement_id)
        .join(ExamDomainRecord, ExamDomainRecord.id == TaskStatementRecord.domain_id)
        .where(ConceptRecord.course_id == course_id)
    )
    return {concept_id: (code, name, weight) for concept_id, code, name, weight in session.execute(stmt)}


def lectures_in_study_session(session: Session, study_session_id: uuid.UUID) -> list[Lecture]:
    """The lectures recorded in a study session (F30), in the order they were started."""
    query = (
        select(LectureRecord)
        .where(LectureRecord.study_session_id == study_session_id)
        .order_by(LectureRecord.created_at)
    )
    return [_lecture(session, r) for r in session.scalars(query)]


# ---------------------------------------------------------------- delete my data (F16)


def learner_material(session: Session, learner_id: uuid.UUID) -> dict[str, list[uuid.UUID]]:
    """The ids of everything in this learner's courses, by table."""
    course = list(session.scalars(select(CourseRecord.id).where(CourseRecord.learner_id == learner_id)))
    lecture = list(session.scalars(select(LectureRecord.id).where(LectureRecord.course_id.in_(course))))
    segment = list(session.scalars(select(SegmentRecord.id).where(SegmentRecord.lecture_id.in_(lecture))))
    concept = list(session.scalars(select(ConceptRecord.id).where(ConceptRecord.course_id.in_(course))))
    links = select(PrerequisiteRecord.id).where(
        PrerequisiteRecord.concept_id.in_(concept) | PrerequisiteRecord.requires_id.in_(concept)
    )
    prerequisite = list(session.scalars(links))
    return {"course": course, "lecture": lecture, "segment": segment, "concept": concept, "prerequisite": prerequisite}


_ERASABLE: dict[str, Any] = {
    "course": CourseRecord,
    "lecture": LectureRecord,
    "segment": SegmentRecord,
    "concept": ConceptRecord,
    "prerequisite": PrerequisiteRecord,
}


def erase(session: Session, table: str, ids: list[uuid.UUID]) -> int:
    return delete_ids(session, _ERASABLE[table], ids)
