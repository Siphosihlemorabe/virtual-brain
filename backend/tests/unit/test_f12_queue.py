"""F12: the review queue's order, interleaving and choice of question. Pure functions."""

import uuid

from vb.learning.queue import DueConcept, interleave, order, pick_item, with_confused_partners

A, B, C, D = (uuid.uuid4() for _ in range(4))


def test_f12_confident_errors_first_then_overconfident_then_lowest_recall() -> None:
    due = [
        DueConcept(A, retrievability=0.40, confident_error=False, overconfident=False),
        DueConcept(B, retrievability=0.80, confident_error=False, overconfident=True),
        DueConcept(C, retrievability=0.90, confident_error=True, overconfident=False),
        DueConcept(D, retrievability=0.20, confident_error=False, overconfident=False),
    ]
    assert order(due) == [C, B, D, A]  # C: confident error; B: overconfident; then 0.20 before 0.40


def test_f12_a_confirmed_confused_partner_is_reviewed_right_after() -> None:
    # A and C are confused; C isn't due, but it's mixed in next to A (discrimination practice, research §2).
    assert with_confused_partners([A, B], {A: [C]}) == [A, C, B]


def test_f12_a_partner_that_is_already_due_is_not_asked_twice() -> None:
    assert with_confused_partners([A, B], {A: [B], B: [A]}) == [A, B]


def test_f12_no_two_questions_in_a_row_on_the_same_concept_when_there_is_an_alternative() -> None:
    sequence = [(A, "a1"), (A, "a2"), (B, "b1")]
    concepts = [concept for concept, _ in interleave(sequence)]
    assert concepts == [A, B, A]


def test_f12_when_there_is_no_alternative_repeats_are_allowed() -> None:
    assert interleave([(A, "a1"), (A, "a2")]) == [(A, "a1"), (A, "a2")]


def test_f12_a_review_uses_a_different_question_from_last_time() -> None:
    assert pick_item(["q1", "q2", "q3"], last="q1") == "q2"


def test_f12_the_same_question_again_when_it_is_the_only_one() -> None:
    assert pick_item(["q1"], last="q1") == "q1"
    assert pick_item(["q1", "q2"], last=None) == "q1"
    assert pick_item([], last=None) is None


def test_f27_with_an_exam_date_heavier_exam_domains_come_first_after_confident_errors() -> None:
    due = [
        DueConcept(A, retrievability=0.20, confident_error=False, overconfident=False, exam_weight=0.12),
        DueConcept(B, retrievability=0.90, confident_error=False, overconfident=False, exam_weight=0.34),
        DueConcept(C, retrievability=0.90, confident_error=True, overconfident=False, exam_weight=0.12),
        DueConcept(D, retrievability=0.50, confident_error=False, overconfident=False, exam_weight=0.34),
    ]
    assert order(due, by_exam_weight=True) == [C, D, B, A]  # C: confident error; then 34% before 12%
    assert order(due) == [C, A, D, B]  # without a date, as before: lowest recall first
