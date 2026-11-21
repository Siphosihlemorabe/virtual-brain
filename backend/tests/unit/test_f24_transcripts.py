"""F24: reading transcripts in every supported format, and splitting them into segments."""

import io
from pathlib import Path

import pytest
from docx import Document

from vb.courses.transcripts import (
    MAX_SECONDS,
    TARGET_SECONDS,
    Cue,
    TranscriptError,
    detect_format,
    parse,
    split_into_segments,
)

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "transcripts"


def sample(name: str) -> str:
    return (SAMPLES / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------- formats


def test_f24_vtt_is_read_with_times_and_without_markup() -> None:
    cues = parse(sample("shared_responsibility.vtt"), "vtt")
    assert cues == [
        Cue(0.0, 4.5, "Welcome back. Today we look at the shared responsibility model."),  # <v> tag removed
        Cue(4.5, 9.0, "AWS secures the cloud itself: the buildings, the hardware & the network."),  # &amp; decoded
        # the repeated (rolling) caption at 00:09.000 is skipped
        Cue(70.0, 75.25, "You secure what you put in the cloud, such as your data and IAM users."),  # mm:ss form
    ]


def test_f24_srt_is_read_and_multi_line_captions_are_joined() -> None:
    cues = parse(sample("s3_basics.srt"), "srt")
    assert cues == [
        Cue(0.0, 5.0, "Amazon S3 stores objects in buckets."),
        Cue(5.0, 11.5, "Each object can be up to five terabytes, and S3 is designed for high durability."),
        # cue 3 has no text and is skipped
    ]


def test_f24_windows_line_endings_and_a_byte_order_mark_are_handled() -> None:
    text = "﻿1\r\n00:00:01,000 --> 00:00:02,000\r\nHello IAM.\r\n"
    assert parse(text, "srt") == [Cue(1.0, 2.0, "Hello IAM.")]


def test_f24_plain_text_is_split_into_sentences_without_times() -> None:
    cues = parse(sample("ec2_notes.txt"), "text")
    assert [c.text for c in cues] == [
        "Amazon EC2 gives you virtual servers in the cloud.",
        "You choose an instance type.",
        "Compute optimised instances suit batch processing!",
        "Do you need lots of memory?",
        "Then pick a memory optimised type.",
    ]
    assert all(c.start is None and c.end is None for c in cues)


def test_f24_text_with_time_ranges_keeps_the_times_and_drops_the_titles() -> None:
    # The layout some course sites use when you copy a transcript: a numbered title, "mm:ss - mm:ss", a paragraph.
    cues = parse(sample("iam_timed_paragraphs.txt"), "text")
    assert cues[:2] == [
        Cue(0.0, 20.0, "IAM decides who can do what in your AWS account."),
        Cue(0.0, 20.0, "You create users, groups and roles."),
    ]
    assert Cue(20.0, 65.0, "Attach it to a group, and every user in that group gets it.") in cues  # lines joined
    assert cues[-1] == Cue(65.0, 3690.0, "Lock it away and use it only for the few tasks that need it.")  # h:mm:ss
    text = " ".join(c.text for c in cues)
    assert "Policies" not in text and "3. The root user" not in text  # titles removed
    assert "00:20" not in text and "Identity and Access Management" not in text  # and the time lines


def test_f24_text_with_time_ranges_is_split_by_time() -> None:
    cues = parse(sample("iam_timed_paragraphs.txt"), "text")
    assert all(c.start is not None for c in cues)  # so segments are ~5 minutes, not ~700 words


def test_f24_a_time_range_in_the_middle_of_a_sentence_is_not_mistaken_for_one() -> None:
    cues = parse("We met from 10:00 - 11:30 to plan the migration.", "text")
    assert cues == [Cue(None, None, "We met from 10:00 - 11:30 to plan the migration.")]


def test_f24_docx_paragraphs_are_read() -> None:
    document = Document()
    document.add_paragraph("Amazon RDS is a managed relational database.")
    document.add_paragraph("")
    document.add_paragraph("DynamoDB is a NoSQL database. It scales automatically.")
    buffer = io.BytesIO()
    document.save(buffer)

    assert [c.text for c in parse(buffer.getvalue(), "docx")] == [
        "Amazon RDS is a managed relational database.",
        "DynamoDB is a NoSQL database.",
        "It scales automatically.",
    ]


def test_f24_unreadable_input_gives_a_clear_error() -> None:
    with pytest.raises(TranscriptError, match="No transcript text"):
        parse("WEBVTT\n\nNOTE only a comment\n", "vtt")
    with pytest.raises(TranscriptError, match="No transcript text"):
        parse("   \n\n  ", "text")
    with pytest.raises(TranscriptError, match="Word document"):
        parse(b"this is not a docx file", "docx")


# ---------------------------------------------------------------- detecting the format


@pytest.mark.parametrize(
    ("filename", "expected"),
    [("lecture.vtt", "vtt"), ("LECTURE.SRT", "srt"), ("notes.txt", "text"), ("notes.docx", "docx")],
)
def test_f24_format_comes_from_the_file_name(filename: str, expected: str) -> None:
    assert detect_format(filename) == expected


def test_f24_other_file_types_are_refused() -> None:
    with pytest.raises(TranscriptError, match=r"\.vtt, \.srt, \.txt or \.docx"):
        detect_format("slides.pdf")


def test_f24_pasted_text_is_recognised_from_its_content() -> None:
    assert detect_format(None, sample("shared_responsibility.vtt")) == "vtt"
    assert detect_format(None, sample("s3_basics.srt")) == "srt"
    assert detect_format(None, sample("ec2_notes.txt")) == "text"


# ---------------------------------------------------------------- segments


def timed_cues(count: int, seconds_each: float = 30.0, sentence_end: bool = True) -> list[Cue]:
    ending = "." if sentence_end else ","
    return [Cue(i * seconds_each, (i + 1) * seconds_each, f"Point {i}{ending}") for i in range(count)]


def test_f24_timed_transcripts_split_into_about_five_minute_segments() -> None:
    segments = split_into_segments(timed_cues(25))  # 12.5 minutes, a sentence end every 30 s
    durations = [s[-1].end - s[0].start for s in segments]  # type: ignore[operator]
    assert durations == [300.0, 300.0, 150.0]
    assert sum(len(s) for s in segments) == 25  # nothing lost


def test_f24_a_segment_is_closed_at_the_maximum_even_without_a_sentence_end() -> None:
    segments = split_into_segments(timed_cues(20, sentence_end=False))  # never ends a sentence
    assert all(s[-1].end - s[0].start <= MAX_SECONDS for s in segments)  # type: ignore[operator]


def test_f24_a_very_short_leftover_joins_the_previous_segment() -> None:
    cues = timed_cues(11)  # 330 s: one full segment (300 s) plus a 30 s leftover
    segments = split_into_segments(cues)
    assert len(segments) == 1 and segments[0][-1].end == 330.0
    assert TARGET_SECONDS / 4 > 30.0  # the leftover was below a quarter of the target


def test_f24_untimed_text_splits_into_about_700_word_segments() -> None:
    sentence = "Word " * 19 + "end."  # 20 words
    segments = split_into_segments([Cue(None, None, sentence) for _ in range(100)])  # 2,000 words
    word_counts = [sum(len(c.text.split()) for c in s) for s in segments]
    assert word_counts == [700, 700, 600]
