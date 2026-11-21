"""The only code that reads or writes the courses tables (rule P2). Functions never commit."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from vb.core.db import utcnow
from vb.courses.models import (
    CourseRecord,
    ExamDomainRecord,
    ExamSkeletonRecord,
    LectureRecord,
    SegmentRecord,
    TaskStatementRecord,
)
from vb.courses.schemas import Course, ExamDomain, ExamSkeleton, Lecture, Segment, TaskStatement, TranscriptLine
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


# ---------------------------------------------------------------- courses


def create_course(
    session: Session, learner_id: uuid.UUID, name: str, platform: str | None, skeleton_id: uuid.UUID | None
) -> Course:
    record = CourseRecord(learner_id=learner_id, name=name, platform=platform, skeleton_id=skeleton_id)
    session.add(record)
    session.flush()
    return _course(session, record)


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
    return Course(
        id=record.id, created_at=record.created_at, name=record.name, platform=record.platform, exam_code=exam_code
    )


# ---------------------------------------------------------------- lectures and segments (F24)


def create_lecture(
    session: Session, course_id: uuid.UUID, title: str, source: str, segments: list[list[Cue]]
) -> Lecture:
    """Store a lecture and its segments. The caller has already checked the learner confirmed permission."""
    lecture = LectureRecord(course_id=course_id, title=title, source=source, permission_confirmed_at=utcnow())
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


def lectures_for(session: Session, course_id: uuid.UUID) -> list[Lecture]:
    stmt = select(LectureRecord).where(LectureRecord.course_id == course_id).order_by(LectureRecord.created_at)
    return [_lecture(session, r) for r in session.scalars(stmt)]


def lecture_course_id(session: Session, lecture_id: uuid.UUID) -> uuid.UUID | None:
    record = session.get(LectureRecord, lecture_id)
    return record.course_id if record else None


def segments_for(session: Session, lecture_id: uuid.UUID) -> list[Segment]:
    stmt = select(SegmentRecord).where(SegmentRecord.lecture_id == lecture_id).order_by(SegmentRecord.position)
    return [
        Segment(
            id=r.id,
            position=r.position,
            start_s=r.start_s,
            end_s=r.end_s,
            lines=[TranscriptLine(**line) for line in r.transcript],
        )
        for r in session.scalars(stmt)
    ]


def _lecture(session: Session, record: LectureRecord) -> Lecture:
    count = session.scalar(select(func.count()).select_from(SegmentRecord).where(SegmentRecord.lecture_id == record.id))
    return Lecture(
        id=record.id,
        created_at=record.created_at,
        course_id=record.course_id,
        title=record.title,
        source=record.source,
        segment_count=count or 0,
    )
