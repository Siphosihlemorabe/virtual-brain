"""F6: the Reviewer's plain-code checks on a question (the cited quote, the options and the key)."""

from vb.agents.checks import CitedSpan, check_options, find_quote
from vb.courses.transcripts import Cue

LINES = [
    Cue(0.0, 4.5, "Welcome back. Today we look at the shared responsibility model."),
    Cue(4.5, 9.0, "AWS is responsible for security OF the cloud:"),
    Cue(9.0, 14.0, "the hardware, the network and the facilities that run it."),
    Cue(14.0, 18.0, "You're responsible for security IN the cloud, like your data."),
]

# ---------------------------------------------------------------- the cited quote must be in the transcript


def test_f6_an_exact_quote_is_found_with_its_timestamps() -> None:
    span = find_quote("AWS is responsible for security OF the cloud", LINES)
    assert span == CitedSpan(first_line=1, last_line=1, start=4.5, end=9.0)


def test_f6_a_quote_across_two_lines_spans_both() -> None:
    span = find_quote("security OF the cloud: the hardware, the network", LINES)
    assert span == CitedSpan(first_line=1, last_line=2, start=4.5, end=14.0)


def test_f6_case_spacing_and_punctuation_differences_still_match() -> None:
    assert find_quote("you’re  responsible for security in the cloud like your data", LINES) is not None


def test_f6_a_quote_that_is_not_in_the_transcript_is_not_found() -> None:
    assert find_quote("AWS is responsible for your data", LINES) is None  # plausible, but never said


def test_f6_a_quote_must_match_whole_words() -> None:
    assert find_quote("ware, the network", LINES) is None  # "ware" is only part of "hardware"


def test_f6_an_empty_quote_is_not_found() -> None:
    assert find_quote("  ...  ", LINES) is None


def test_f6_a_quote_from_an_untimed_transcript_has_no_timestamps() -> None:
    untimed = [Cue(None, None, "S3 stores objects in buckets."), Cue(None, None, "Each object has a key.")]
    assert find_quote("each object has a key", untimed) == CitedSpan(first_line=1, last_line=1, start=None, end=None)


# ---------------------------------------------------------------- four distinct options, and the key is one of them

GOOD = ["AWS", "The customer", "Both equally", "Neither"]


def test_f6_four_distinct_options_with_a_valid_key_pass() -> None:
    assert check_options(GOOD, key_index=0) == []


def test_f6_the_wrong_number_of_options_is_flagged() -> None:
    assert check_options(GOOD[:3], key_index=0) == ["needs exactly 4 options, got 3"]


def test_f6_an_empty_option_is_flagged() -> None:
    assert check_options(["AWS", "  ", "Both equally", "Neither"], key_index=0) == ["option 1 is empty"]


def test_f6_repeated_options_are_flagged_even_when_written_differently() -> None:
    options = ["AWS", "The customer", "the  customer.", "Neither"]
    assert check_options(options, key_index=0) == ["options 1 and 2 are the same"]


def test_f6_a_key_that_is_not_one_of_the_options_is_flagged() -> None:
    assert check_options(GOOD, key_index=4) == ["the key (4) is not one of the options 0-3"]
    assert check_options(GOOD, key_index=-1) == ["the key (-1) is not one of the options 0-3"]


def test_f6_every_problem_is_reported_at_once() -> None:
    assert check_options(["AWS", "aws", ""], key_index=5) == [
        "needs exactly 4 options, got 3",
        "option 2 is empty",
        "options 0 and 1 are the same",
        "the key (5) is not one of the options 0-2",
    ]
