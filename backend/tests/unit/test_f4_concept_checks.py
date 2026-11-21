"""F4: the plain-code checks on what the Planner proposes (concept names, cited lines, prerequisite cycles)."""

import pytest

from vb.agents.checks import check_cited_lines, normalize_name, would_create_cycle

# ---------------------------------------------------------------- the same concept, written differently


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("S3 Buckets", "s3 bucket"),
        ("IAM policies", "IAM Policy"),
        ("Storage classes", "storage class"),
        ("Elastic IP addresses", "elastic ip address"),
        ("VPCs", "VPC"),
        ("Edge caches", "edge cache"),
        ("Batches", "batch"),
        ("AWS's  shared-responsibility model", "AWS shared responsibility model"),
        ("  Availability   Zones ", "availability zone"),
    ],
)
def test_f4_names_that_mean_the_same_concept_match(first: str, second: str) -> None:
    assert normalize_name(first) == normalize_name(second)


@pytest.mark.parametrize(
    ("name", "normalized"),
    [
        ("AWS", "aws"),  # an acronym ending in S is not a plural
        ("EBS volumes", "ebs volume"),
        ("Access keys", "access key"),  # "access" ends in ss: not a plural
        ("Amazon Kinesis", "amazon kinesis"),  # ends in "is": not a plural
        ("Systems Manager", "system manager"),
    ],
)
def test_f4_normalizing_keeps_words_that_are_not_plurals(name: str, normalized: str) -> None:
    assert normalize_name(name) == normalized


def test_f4_different_concepts_stay_different() -> None:
    assert normalize_name("S3") != normalize_name("EBS")
    assert normalize_name("Security group") != normalize_name("Network ACL")


# ---------------------------------------------------------------- every concept cites a real transcript line


def test_f4_a_concept_citing_real_lines_passes() -> None:
    assert check_cited_lines([0, 2], line_count=3) == []


def test_f4_a_concept_citing_no_lines_is_rejected() -> None:
    assert check_cited_lines([], line_count=3) == ["cites no transcript lines"]


def test_f4_a_concept_citing_a_line_that_does_not_exist_is_rejected() -> None:
    assert check_cited_lines([1, 7], line_count=3) == ["cites line 7, but the segment has lines 0-2 only"]
    assert check_cited_lines([-1], line_count=3) == ["cites line -1, but the segment has lines 0-2 only"]


# ---------------------------------------------------------------- prerequisites: no cycles


def test_f4_a_link_between_unrelated_concepts_is_allowed() -> None:
    links = [("ec2", "vpc")]  # EC2 requires VPC
    assert not would_create_cycle(links, concept="s3", requires="iam")


def test_f4_a_link_that_extends_a_chain_is_allowed() -> None:
    links = [("ec2", "vpc"), ("vpc", "region")]
    assert not would_create_cycle(links, concept="region", requires="cloud")


def test_f4_a_concept_cannot_require_itself() -> None:
    assert would_create_cycle([], concept="s3", requires="s3")


def test_f4_a_link_that_reverses_an_existing_one_is_rejected() -> None:
    assert would_create_cycle([("ec2", "vpc")], concept="vpc", requires="ec2")


def test_f4_a_link_that_closes_a_longer_loop_is_rejected() -> None:
    links = [("ec2", "vpc"), ("vpc", "region"), ("region", "cloud")]
    assert would_create_cycle(links, concept="cloud", requires="ec2")
