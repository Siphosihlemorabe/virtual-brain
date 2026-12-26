"""F4: scoring how stable the Planner's concepts are when it reads the same segment several times (M2d)."""

from vb.agents.stability import agreement, uncoverable_share


def test_f4_identical_runs_agree_fully_even_when_written_differently() -> None:
    assert agreement([["S3 buckets", "IAM roles"], ["s3 bucket", "IAM role"], ["IAM Roles", "S3 Bucket"]]) == 1.0


def test_f4_agreement_is_the_average_overlap_of_every_pair_of_runs() -> None:
    # Pairs: {a,b} vs {a,c} share 1 of 3 names; {a,b} vs {a,b} share 2 of 2; {a,c} vs {a,b} share 1 of 3.
    assert agreement([["a", "b"], ["a", "c"], ["a", "b"]]) == round((1 / 3 + 1 + 1 / 3) / 3, 3)


def test_f4_runs_with_nothing_in_common_agree_not_at_all() -> None:
    assert agreement([["EC2"], ["Amazon S3"]]) == 0.0


def test_f4_runs_that_all_find_no_concepts_agree() -> None:
    assert agreement([[], []]) == 1.0  # e.g. a course introduction, every time


def test_f4_a_single_run_cannot_be_compared() -> None:
    assert agreement([["EC2"]]) is None


def test_f4_concepts_beyond_what_the_tutor_can_cover_are_counted() -> None:
    # The Tutor writes at most 3 questions per segment, so at most 3 concepts can get one.
    assert uncoverable_share([2, 3]) == 0.0
    assert uncoverable_share([6]) == 0.5  # 3 of 6 can't get a question
    assert uncoverable_share([6, 2]) == 0.375  # 3 of 8
    assert uncoverable_share([0, 0]) == 0.0
