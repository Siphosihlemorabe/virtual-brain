"""F19 in plain code: a planted statement changes exactly one part of a checked quote; a proposed change is checked
before any model sees it; a confirmed confusion decides what is planted; and only concepts the learner has already
answered right are used (research §13: erroneous examples help once there is prior knowledge, not before)."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from vb.agents.spot_error import Candidate, check_plant, choose_concepts, plant

QUOTE = "AWS is responsible for security of the cloud"


def test_f19_the_statement_is_the_quote_with_one_part_swapped() -> None:
    assert plant(QUOTE, "AWS", "You") == "You is responsible for security of the cloud"


def test_f19_a_good_proposal_passes() -> None:
    assert check_plant(QUOTE, "of the cloud", "in the cloud", ["of the network", "of your data", "of the code"]) == []


def test_f19_the_right_part_must_be_in_the_quote_word_for_word() -> None:
    problems = check_plant(QUOTE, "of the clouds", "in the cloud", ["a", "b", "c"])
    assert any("not in the quote" in p for p in problems)


def test_f19_the_planted_statement_must_really_differ_from_the_quote() -> None:
    assert any("same" in p for p in check_plant(QUOTE, "AWS", "aws", ["Google", "Azure", "IBM"]))
    # A "wrong" part that the quote also says would make a statement that may still be true.
    assert any("also says" in p for p in check_plant(QUOTE, "AWS", "the cloud", ["Google", "Azure", "IBM"]))


def test_f19_needs_three_other_fixes_none_of_them_the_right_or_wrong_part() -> None:
    assert any("3 other fixes" in p for p in check_plant(QUOTE, "AWS", "You", ["Google", "Azure"]))
    assert any("same" in p for p in check_plant(QUOTE, "AWS", "You", ["Google", "aws", "IBM"]))
    assert any("same" in p for p in check_plant(QUOTE, "AWS", "You", ["Google", "you", "IBM"]))


def test_f19_a_confirmed_confusion_must_be_what_is_planted() -> None:
    quote = "S3 stores objects such as files and images"
    ok = check_plant(quote, "S3", "EBS", ["EC2", "RDS", "IAM"], must_use="EBS")
    assert ok == []
    problems = check_plant(quote, "S3", "Glacier", ["EC2", "RDS", "IAM"], must_use="EBS")
    assert any("EBS" in p for p in problems)


def candidate(name: str, right: bool, last: int, confused: str | None = None) -> Candidate:
    now = datetime(2026, 12, 26, tzinfo=UTC)
    return Candidate(
        concept_id=uuid.uuid5(uuid.NAMESPACE_DNS, name),
        name=name,
        answered_right=right,
        last_answered=now - timedelta(days=last),
        confused_with=confused,
        waiting=False,
    )


def test_f19_only_concepts_answered_right_are_used_confusions_first_then_the_longest_unseen() -> None:
    chosen = choose_concepts(
        [
            candidate("IAM", right=True, last=1),
            candidate("S3", right=True, last=2, confused="EBS"),
            candidate("VPC", right=False, last=9),  # never answered right: an error would only confuse
            candidate("EC2", right=True, last=5),
            candidate("RDS", right=True, last=3),
        ],
        limit=3,
    )
    assert [c.name for c in chosen] == ["S3", "EC2", "RDS"]


def test_f19_a_concept_with_a_round_still_waiting_is_not_planted_again() -> None:
    waiting = candidate("S3", right=True, last=2)
    chosen = choose_concepts([replace(waiting, waiting=True)], limit=3)
    assert chosen == []
