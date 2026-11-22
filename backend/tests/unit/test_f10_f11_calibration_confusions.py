"""F10 calibration (confidence vs accuracy) and F11 confusions (ideas mixed up). Both act only once seen twice."""

import uuid

import pytest

from vb.learning.calibration import Answer, gap, is_overconfident, next_seen
from vb.learning.confusions import CONFIRMED_AT, confused_with, is_confirmed

S3, EBS, EFS = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

# ---------------------------------------------------------------- F10


def test_f10_the_gap_is_mean_confidence_minus_accuracy() -> None:
    answers = [Answer(0.9, True), Answer(0.9, False), Answer(0.9, False), Answer(0.6, True)]
    assert gap(answers) == pytest.approx(0.325)  # the spec's example: 0.825 confidence, 0.5 accuracy


def test_f10_only_the_last_ten_answers_count() -> None:
    old_mistakes = [Answer(0.9, False)] * 5
    recent = [Answer(0.6, True)] * 10
    assert gap(old_mistakes + recent) == pytest.approx(0.6 - 1.0)  # underconfident lately: a negative gap


def test_f10_overconfident_needs_a_gap_of_0_2_and_at_least_four_answers() -> None:
    assert is_overconfident([Answer(0.9, False)] * 4)  # gap 0.9
    assert not is_overconfident([Answer(0.9, False)] * 3)  # too few answers to say
    assert not is_overconfident([Answer(0.6, True), Answer(0.6, False), Answer(0.6, True), Answer(0.6, True)])
    assert gap([Answer(0.9, True), Answer(0.9, True), Answer(0.9, False), Answer(0.6, True)]) == pytest.approx(0.075)


def test_f10_the_flag_acts_only_once_seen_twice_in_a_row() -> None:
    assert next_seen(0, flagged=True) == 1  # seen once: not acting yet
    assert next_seen(1, flagged=True) == 2  # seen twice: confirmed
    assert next_seen(2, flagged=False) == 0  # no longer overconfident: start again


def test_f10_no_answers_no_gap() -> None:
    assert gap([]) == 0.0 and not is_overconfident([])


# ---------------------------------------------------------------- F11

OPTIONS_CONCEPTS = [None, EBS, EFS, None]  # option 0 is the key (about S3); 1 describes EBS, 2 describes EFS


def test_f11_choosing_a_distractor_tagged_with_another_concept_is_a_confusion() -> None:
    assert confused_with(S3, OPTIONS_CONCEPTS, chosen_index=1, key_index=0) == EBS


def test_f11_a_right_answer_or_an_untagged_wrong_option_is_no_confusion() -> None:
    assert confused_with(S3, OPTIONS_CONCEPTS, chosen_index=0, key_index=0) is None
    assert confused_with(S3, OPTIONS_CONCEPTS, chosen_index=3, key_index=0) is None


def test_f11_a_distractor_tagged_with_the_same_concept_is_no_confusion() -> None:
    assert confused_with(S3, [None, S3, None, None], chosen_index=1, key_index=0) is None


def test_f11_a_confusion_acts_only_once_seen_twice() -> None:
    assert CONFIRMED_AT == 2
    assert not is_confirmed(1) and is_confirmed(2)
