"""F6 quality bar, by hand (slice-1-design §12): a checklist of live questions that a person marks, then scored."""

import pytest

from vb.agents.audit import AuditQuestion, checklist, score

Q1 = AuditQuestion(
    source="vpc-basics.txt",
    segment=0,
    item_id="item-1",
    question="Where does each subnet live?",
    options=["In exactly one Availability Zone", "In every Region", "In an edge location", "In a NAT gateway"],
    key_index=0,
    quote="Each subnet lives in exactly one Availability Zone.",
    start=75.0,
    end=160.0,
)
Q2 = AuditQuestion(
    source="vpc-basics.txt",
    segment=1,
    item_id="item-2",
    question="Which firewall is stateless?",
    options=["A security group", "A network ACL", "An internet gateway", "A NAT gateway"],
    key_index=1,
    quote="it is stateless, so you must allow both the request and the reply",
    start=None,
    end=None,
)


def mark(text: str, item_id: str, box: str) -> str:
    """Tick one box ('correct' or 'wrong') in the block of one question."""
    head, _, rest = text.partition(f"`{item_id}`")
    label = "correct and answerable" if box == "correct" else "wrong or unanswerable"
    return head + f"`{item_id}`" + rest.replace(f"- [ ] {label}", f"- [x] {label}", 1)


def test_f6_the_checklist_shows_everything_needed_to_judge_each_question() -> None:
    text = checklist([Q1, Q2])
    assert "## 1 · vpc-basics.txt · segment 1 · `item-1`" in text
    assert "**B. A network ACL** ← marked correct" in text
    assert '> "Each subnet lives in exactly one Availability Zone." (01:15–02:40)' in text
    assert '> "it is stateless, so you must allow both the request and the reply"' in text  # untimed: no times
    assert text.count("- [ ] correct and answerable") == 2
    assert text.count("- [ ] wrong or unanswerable") == 2


def test_f6_an_unmarked_checklist_scores_nothing_yet() -> None:
    result = score(checklist([Q1, Q2]))
    assert (result.questions, result.marked, result.correct, result.share, result.passes) == (2, 0, 0, None, False)


def test_f6_all_correct_passes_the_bar() -> None:
    text = mark(mark(checklist([Q1, Q2]), "item-1", "correct"), "item-2", "correct")
    result = score(text)
    assert (result.marked, result.correct, result.share, result.passes) == (2, 2, 1.0, True)


def test_f6_one_wrong_in_two_fails_the_bar_and_is_named() -> None:
    text = mark(mark(checklist([Q1, Q2]), "item-1", "correct"), "item-2", "wrong")
    result = score(text)
    assert (result.correct, result.share, result.passes, result.wrong_ids) == (1, 0.5, False, ["item-2"])


def test_f6_the_bar_is_not_met_until_every_question_is_marked() -> None:
    result = score(mark(checklist([Q1, Q2]), "item-1", "correct"))
    assert (result.marked, result.share, result.passes) == (1, 1.0, False)  # 100% of what's marked, but not done


def test_f6_ticking_both_boxes_is_an_error() -> None:
    text = mark(mark(checklist([Q1]), "item-1", "correct"), "item-1", "wrong")
    with pytest.raises(ValueError, match="item-1: tick one box, not both"):
        score(text)
