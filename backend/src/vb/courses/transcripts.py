"""Reading transcripts (F24) and splitting them into segments. Pure functions: no database, no network.

Formats: WebVTT (.vtt), SubRip (.srt), plain text (.txt or pasted) and Word (.docx).
Timed transcripts are split into ~5-minute segments at a sentence end; untimed ones into ~700-word segments
(slice 1 design, change of 21 November).
"""

import html
import io
import re
from dataclasses import dataclass

TARGET_SECONDS, MAX_SECONDS = 300.0, 360.0  # aim for 5 minutes; never let a segment pass 6
TARGET_WORDS, MAX_WORDS = 700, 900  # the same idea for text without timestamps
FORMATS = ("text", "vtt", "srt", "docx")

_TIME = r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})"  # [hh:]mm:ss.mmm (VTT) or hh:mm:ss,mmm (SRT)
_TIMING = re.compile(rf"^\s*{_TIME}\s*-->\s*{_TIME}")
_TAG = re.compile(r"<[^>]+>")  # VTT/SRT markup such as <v Speaker>, <i>, <c.colour>, <00:00:01.000>
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# A line that is only a time range, "00:14 - 00:39" or "1:01:05 - 1:01:30": how some course sites lay out a
# transcript when you copy it (a title line, the range, then a paragraph). Only whole lines count.
_RANGE_TIME = r"(?:(\d+):)?(\d{1,2}):(\d{2})"
_RANGE = re.compile(rf"^\s*{_RANGE_TIME}\s*[-–—]\s*{_RANGE_TIME}\s*$")


class TranscriptError(ValueError):
    """The input could not be read as a transcript; the message is safe to show the learner."""


@dataclass(frozen=True)
class Cue:
    """One piece of transcript: a caption line (with times) or a sentence (without)."""

    start: float | None
    end: float | None
    text: str


def detect_format(filename: str | None, text: str | None = None) -> str:
    """The format from the file name, or from the content when pasted."""
    if filename:
        extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if extension in ("vtt", "srt", "docx"):
            return extension
        if extension == "txt":
            return "text"
        raise TranscriptError("Use a .vtt, .srt, .txt or .docx file.")
    content = (text or "").lstrip("﻿").lstrip()
    if content.startswith("WEBVTT"):
        return "vtt"
    if any(_TIMING.match(line) for line in content.splitlines()[:5]):
        return "srt"
    return "text"


def parse(content: str | bytes, fmt: str) -> list[Cue]:
    """Read a transcript in the given format. Raises TranscriptError if nothing readable is found."""
    if fmt == "docx":
        if not isinstance(content, bytes):
            raise TranscriptError("A .docx file must be uploaded, not pasted.")
        cues = _parse_docx(content)
    else:
        text = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
        text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")  # byte-order mark, Windows lines
        cues = {"vtt": _parse_captions, "srt": _parse_captions, "text": _parse_text}[fmt](text)
    if not cues:
        raise TranscriptError("No transcript text was found.")
    return cues


def _seconds(match: tuple[str | None, ...]) -> float:
    hours, minutes, seconds, millis = (int(part) if part else 0 for part in match)
    return hours * 3600 + minutes * 60 + seconds + millis / 1000


def _clean(line: str) -> str:
    return " ".join(html.unescape(_TAG.sub("", line)).split())


def _parse_captions(text: str) -> list[Cue]:
    """VTT and SRT share a shape: blocks separated by blank lines, each with a 'start --> end' line then text."""
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", text):
        lines = block.strip().split("\n")
        timing_index = next((i for i, line in enumerate(lines) if _TIMING.match(line)), None)
        if timing_index is None:  # the WEBVTT header, NOTE/STYLE blocks, or noise
            continue
        match = _TIMING.match(lines[timing_index])
        assert match is not None
        groups = match.groups()
        words = _clean(" ".join(lines[timing_index + 1 :]))
        if not words or (cues and cues[-1].text == words):  # skip empty cues and repeated (rolling) captions
            continue
        cues.append(Cue(start=_seconds(groups[:4]), end=_seconds(groups[4:]), text=words))
    return cues


def _parse_text(text: str) -> list[Cue]:
    lines = text.split("\n")
    if any(_RANGE.match(line) for line in lines):
        return _parse_timed_paragraphs(lines)
    cues: list[Cue] = []
    for paragraph in re.split(r"\n\s*\n", text):
        flat = " ".join(paragraph.split())
        cues.extend(Cue(None, None, sentence) for sentence in _SENTENCE_END.split(flat) if sentence)
    return cues


def _parse_timed_paragraphs(lines: list[str]) -> list[Cue]:
    """Text laid out as title, time range, paragraph. Each sentence gets its paragraph's times (no finer times
    exist, and inventing them would point a question at the wrong moment). Titles are dropped: they weren't said.
    """
    ranges = {i for i, line in enumerate(lines) if _RANGE.match(line)}
    titles = set()
    for i in ranges:  # a part's title: the line just before its range, standing on its own
        j = i - 1
        while j >= 0 and not lines[j].strip():
            j -= 1
        if j >= 0 and j not in ranges and (j == 0 or not lines[j - 1].strip()):
            titles.add(j)

    cues: list[Cue] = []
    first = _RANGE.match(lines[min(ranges)])
    assert first is not None
    start, end = 0.0, _range_seconds(first.groups()[:3])  # any words before the first range
    words: list[str] = []

    def close_part() -> None:
        flat = _clean(" ".join(words))
        cues.extend(Cue(start, end, sentence) for sentence in _SENTENCE_END.split(flat) if sentence)

    for i, line in enumerate(lines):
        match = _RANGE.match(line)
        if match:
            close_part()
            words = []
            start, end = _range_seconds(match.groups()[:3]), _range_seconds(match.groups()[3:])
        elif i not in titles:
            words.append(line)
    close_part()
    return cues


def _range_seconds(match: tuple[str | None, ...]) -> float:
    hours, minutes, seconds = (int(part) if part else 0 for part in match)
    return float(hours * 3600 + minutes * 60 + seconds)


def _parse_docx(data: bytes) -> list[Cue]:
    from docx import Document  # imported here: only needed for .docx uploads

    try:
        document = Document(io.BytesIO(data))
    except Exception as e:  # a corrupt or non-Word file
        raise TranscriptError("That file could not be read as a Word document.") from e
    return _parse_text("\n\n".join(p.text for p in document.paragraphs))


def _ends_sentence(text: str) -> bool:
    return text.rstrip(" \"'”’)]").endswith((".", "!", "?"))


def split_into_segments(cues: list[Cue]) -> list[list[Cue]]:
    """Group cues into segments: close one at a sentence end once it reaches the target size, or at the maximum."""
    timed = all(c.start is not None and c.end is not None for c in cues)
    segments: list[list[Cue]] = []
    current: list[Cue] = []
    for cue in cues:
        current.append(cue)
        if timed:
            size = _duration(current)
            target, maximum = TARGET_SECONDS, MAX_SECONDS
        else:
            size = float(sum(len(c.text.split()) for c in current))
            target, maximum = float(TARGET_WORDS), float(MAX_WORDS)
        if (size >= target and _ends_sentence(cue.text)) or size >= maximum:
            segments.append(current)
            current = []
    if current:
        # A very short leftover (under a quarter of the target) joins the previous segment instead.
        too_short = (
            _duration(current) < TARGET_SECONDS / 4
            if timed
            else len(" ".join(c.text for c in current).split()) < TARGET_WORDS / 4
        )
        if segments and too_short:
            segments[-1].extend(current)
        else:
            segments.append(current)
    return segments


def _duration(cues: list[Cue]) -> float:
    start, end = cues[0].start, cues[-1].end
    return (end - start) if start is not None and end is not None else 0.0
