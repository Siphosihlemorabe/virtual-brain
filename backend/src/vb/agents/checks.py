"""The plain-code checks on what the agents propose (F4, F6, F18). Pure functions: no database, no network, no AI.

The model proposes; these functions decide. Each check returns a list of problems in plain words (empty = passed),
so the Reviewer can log the reason and send it back to the Tutor (slice 1 design §7.4).
"""

import re
from collections.abc import Collection, Hashable, Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeVar

_WORD = re.compile(r"[a-z0-9]+")  # used after casefold(), so letters are already lower case
_NAME_WORD = re.compile(r"[A-Za-z0-9]+")  # keeps the case, to tell acronyms (AWS) from plurals (buckets)
_POSSESSIVE = re.compile(r"['’]s\b")  # "AWS's" → "AWS"
_APOSTROPHE = re.compile(r"['’]")  # "you're" → "youre", the same in the quote and the transcript

# ---------------------------------------------------------------- F4: concept names


def normalize_name(name: str) -> str:
    """The form used to tell whether two concept names are the same: lower case, single spaces, plurals singular.

    "S3 Buckets", "s3  bucket" and "S3-bucket" all become "s3 bucket". Simple rules, not a dictionary: synonyms
    such as "EC2" and "Elastic Compute Cloud" stay different until real lectures show we need more (decision 5, M2).
    """
    words = _NAME_WORD.findall(_POSSESSIVE.sub("", name))
    return " ".join(_singular(word) for word in words)


def _singular(word: str) -> str:
    if word.isupper():  # an acronym: AWS, EBS, S3
        return word.lower()
    if len(word) > 1 and word.endswith("s") and word[:-1].isupper():  # VPCs, AMIs
        return word[:-1].lower()
    w = word.lower()
    if len(w) <= 3 or w.endswith(("ss", "us", "is")):  # gas, access, status, kinesis: not plurals
        return w
    if w.endswith("ies"):  # policies → policy
        return w[:-3] + "y"
    if w.endswith(("sses", "shes", "xes")):  # addresses → address, hashes → hash, boxes → box
        return w[:-2]
    if w.endswith("ches"):  # batches → batch, but caches → cache (a vowel before "ches")
        return w[:-1] if w[-5] in "aeiou" else w[:-2]
    if w.endswith("s"):  # buckets → bucket
        return w[:-1]
    return w


def check_cited_lines(line_numbers: Sequence[int], line_count: int) -> list[str]:
    """A concept must cite at least one transcript line, and only lines the segment really has (numbered from 0)."""
    if not line_numbers:
        return ["cites no transcript lines"]
    return [
        f"cites line {n}, but the segment has lines 0-{line_count - 1} only"
        for n in line_numbers
        if not 0 <= n < line_count
    ]


Node = TypeVar("Node", bound=Hashable)


def would_create_cycle(links: Iterable[tuple[Node, Node]], concept: Node, requires: Node) -> bool:
    """Would adding "concept requires `requires`" create a loop, so that neither could be learned first?

    `links` are the existing (concept, requires) pairs. A loop appears if `requires` already depends on `concept`,
    directly or through a chain. A depth-first search follows the chain from `requires`.
    """
    needs: dict[Node, list[Node]] = {}
    for a, b in links:
        needs.setdefault(a, []).append(b)
    to_visit, seen = [requires], set()
    while to_visit:
        current = to_visit.pop()
        if current == concept:
            return True
        if current not in seen:
            seen.add(current)
            to_visit.extend(needs.get(current, []))
    return False


# ---------------------------------------------------------------- F18: mapping to the exam outline


def check_task_statement(code: str | None, allowed: Collection[str]) -> list[str]:
    """A concept maps to one task statement from the course's outline, or to none (outside the exam)."""
    if code is None or code in allowed:
        return []
    return [f"task statement {code} is not in the exam outline"]


# ---------------------------------------------------------------- F6: the cited quote


class Line(Protocol):
    """One timestamped transcript line: a courses Cue or TranscriptLine both fit."""

    @property
    def start(self) -> float | None: ...
    @property
    def end(self) -> float | None: ...
    @property
    def text(self) -> str: ...


@dataclass(frozen=True)
class CitedSpan:
    """Where a quote was found: the lines (from 0) and their times (None for untimed transcripts)."""

    first_line: int
    last_line: int
    start: float | None
    end: float | None


def _words(text: str) -> list[str]:
    """Text reduced to its words: case, spacing and punctuation no longer matter."""
    return _WORD.findall(_APOSTROPHE.sub("", text.casefold()))


def find_quote(quote: str, lines: Sequence[Line]) -> CitedSpan | None:
    """Find the quote in the transcript, word for word, ignoring case, spacing and punctuation.

    Whole words only ("ware" is not found in "hardware"). The timestamps come from the transcript, not from the
    model, so a question can never point at the wrong moment of the lecture.
    """
    wanted = _words(quote)
    if not wanted:
        return None
    words: list[str] = []
    owner: list[int] = []  # owner[i] = the line that word i comes from
    for number, line in enumerate(lines):
        line_words = _words(line.text)
        words += line_words
        owner += [number] * len(line_words)
    size = len(wanted)
    for i in range(len(words) - size + 1):
        if words[i : i + size] == wanted:
            first, last = owner[i], owner[i + size - 1]
            return CitedSpan(first_line=first, last_line=last, start=lines[first].start, end=lines[last].end)
    return None


# ---------------------------------------------------------------- F6: options and key


def check_options(options: Sequence[str], key_index: int) -> list[str]:
    """Exactly four options, none empty, no two the same, and the key is one of them. Options are numbered from 0."""
    problems = []
    if len(options) != 4:
        problems.append(f"needs exactly 4 options, got {len(options)}")
    problems += [f"option {i} is empty" for i, option in enumerate(options) if not _words(option)]
    first_seen: dict[tuple[str, ...], int] = {}
    for i, option in enumerate(options):
        words = tuple(_words(option))
        if not words:
            continue
        if words in first_seen:
            problems.append(f"options {first_seen[words]} and {i} are the same")
        else:
            first_seen[words] = i
    if not 0 <= key_index < len(options):
        problems.append(f"the key ({key_index}) is not one of the options 0-{len(options) - 1}")
    return problems
