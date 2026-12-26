"""F4: concepts are reused rather than duplicated, and prerequisite links never form a cycle (against the database)."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.courses.models import ConceptRecord
from vb.courses.repository import (
    concepts_for,
    create_course,
    create_lecture,
    find_or_create_concept,
    prerequisites_for,
    propose_prerequisite,
    segments_for,
)
from vb.courses.transcripts import Cue


def new_segment(session: Session) -> tuple[uuid.UUID, uuid.UUID]:
    """A course with one lecture of one segment; returns (course_id, segment_id)."""
    learner = create_learner(session)
    course = create_course(session, learner.id, "AWS Cloud Practitioner", "DataCamp", skeleton_id=None)
    lecture = create_lecture(session, course.id, "Storage", "text", [[Cue(None, None, "S3 stores objects.")]])
    [segment] = segments_for(session, lecture.id)
    return course.id, segment.id


def concept(session: Session, course_id: uuid.UUID, segment_id: uuid.UUID, name: str) -> uuid.UUID:
    created, _ = find_or_create_concept(session, course_id, name, f"About {name}.", segment_id)
    return created.id


# ---------------------------------------------------------------- concepts


def test_f4_a_new_concept_is_stored_with_where_it_was_first_taught(session: Session) -> None:
    course_id, segment_id = new_segment(session)
    created, is_new = find_or_create_concept(session, course_id, "S3 Buckets", "Containers for objects.", segment_id)
    assert is_new
    assert (created.name, created.normalized_name, created.first_segment_id) == ("S3 Buckets", "s3 bucket", segment_id)
    assert created.task_statement_id is None  # outside the exam until mapped (F18)
    assert concepts_for(session, course_id) == [created]


def test_f4_a_concept_that_matches_an_existing_one_is_reused(session: Session) -> None:
    course_id, segment_id = new_segment(session)
    first, _ = find_or_create_concept(session, course_id, "S3 Buckets", "Containers for objects.", segment_id)
    again, is_new = find_or_create_concept(session, course_id, "s3 bucket", "Something else.", segment_id)
    assert not is_new
    assert again == first  # the first name and summary are kept
    assert len(concepts_for(session, course_id)) == 1


def test_f4_the_same_name_in_another_course_is_a_different_concept(session: Session) -> None:
    course_a, segment_a = new_segment(session)
    course_b, segment_b = new_segment(session)
    assert concept(session, course_a, segment_a, "S3") != concept(session, course_b, segment_b, "S3")


def test_f4_the_database_also_refuses_a_duplicate_concept(session: Session) -> None:
    course_id, segment_id = new_segment(session)
    concept(session, course_id, segment_id, "S3 bucket")
    session.add(  # bypassing the repository, as a bug might
        ConceptRecord(
            course_id=course_id, name="S3 buckets", normalized_name="s3 bucket", summary="", first_segment_id=segment_id
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


# ---------------------------------------------------------------- prerequisite links


def test_f4_a_new_link_starts_as_proposed(session: Session) -> None:
    course_id, segment_id = new_segment(session)
    ec2, vpc = concept(session, course_id, segment_id, "EC2"), concept(session, course_id, segment_id, "VPC")
    assert propose_prerequisite(session, concept_id=ec2, requires_id=vpc) == "added"
    [link] = prerequisites_for(session, course_id)
    assert (link.concept_id, link.requires_id, link.status) == (ec2, vpc, "proposed")


def test_f4_the_same_link_twice_is_stored_once(session: Session) -> None:
    course_id, segment_id = new_segment(session)
    ec2, vpc = concept(session, course_id, segment_id, "EC2"), concept(session, course_id, segment_id, "VPC")
    propose_prerequisite(session, ec2, vpc)
    assert propose_prerequisite(session, ec2, vpc) == "duplicate"
    assert len(prerequisites_for(session, course_id)) == 1


def test_f4_a_link_that_would_create_a_cycle_is_rejected(session: Session) -> None:
    course_id, segment_id = new_segment(session)
    ec2, vpc, region = (concept(session, course_id, segment_id, n) for n in ("EC2", "VPC", "Region"))
    propose_prerequisite(session, ec2, vpc)
    propose_prerequisite(session, vpc, region)
    assert propose_prerequisite(session, region, ec2) == "cycle"
    assert propose_prerequisite(session, ec2, ec2) == "cycle"
    assert len(prerequisites_for(session, course_id)) == 2


def test_f4_a_link_must_join_two_concepts_of_the_same_course(session: Session) -> None:
    course_a, segment_a = new_segment(session)
    course_b, segment_b = new_segment(session)
    ec2 = concept(session, course_a, segment_a, "EC2")
    other_vpc = concept(session, course_b, segment_b, "VPC")
    assert propose_prerequisite(session, ec2, other_vpc) == "unknown"
    assert propose_prerequisite(session, ec2, uuid.uuid4()) == "unknown"
    assert prerequisites_for(session, course_a) == []
