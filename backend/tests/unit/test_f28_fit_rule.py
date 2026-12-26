"""F28: code, not the model, decides whether a lecture's fit is judged and whether it fits (the model only gives a
score). Research §12.3: concept names are only 51% stable, so fit is judged on meaning, and only once the course has
enough concepts to compare with."""

from vb.agents.course_fit import FIT_THRESHOLD, MIN_CONCEPTS, fits, worth_judging


def test_f28_a_score_below_the_threshold_doesnt_fit() -> None:
    assert FIT_THRESHOLD == 0.5
    assert fits(0.5) and fits(0.9)
    assert not fits(0.49) and not fits(0.0)


def test_f28_only_a_captured_lectures_first_segment_is_judged_once_the_course_has_10_concepts() -> None:
    assert MIN_CONCEPTS == 10
    assert worth_judging(source="capture", position=0, other_concepts=10, already_judged=False)
    assert not worth_judging(source="capture", position=0, other_concepts=9, already_judged=False)  # too few yet
    assert not worth_judging(source="capture", position=1, other_concepts=50, already_judged=False)  # first only
    assert not worth_judging(source="vtt", position=0, other_concepts=50, already_judged=False)  # imported
    assert not worth_judging(source="capture", position=0, other_concepts=50, already_judged=True)  # once
