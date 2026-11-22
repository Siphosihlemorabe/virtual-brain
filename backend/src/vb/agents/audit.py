"""The hand audit (F6 quality bar, slice-1-design §12): a checklist of live questions for a person to mark.

A person, not the model, judges whether each question is correct and answerable from its quote; grading the AI
with the AI would hide exactly the mistakes we are looking for. Pure functions: write the checklist, score it.
"""

import re
from dataclasses import dataclass, field

BAR = 0.95  # F6: at least 95% of live questions are correct and answerable
LETTERS = "ABCD"
_HEADING = re.compile(r"^## \d+ · .* · `(?P<id>[^`]+)`$", re.MULTILINE)
_BOX = re.compile(r"^- \[(?P<mark>[ xX])\] (?P<label>correct and answerable|wrong or unanswerable)", re.MULTILINE)


@dataclass(frozen=True)
class AuditQuestion:
    source: str  # the lecture file
    segment: int  # from 0
    item_id: str
    question: str
    options: list[str]
    key_index: int
    quote: str
    start: float | None
    end: float | None


@dataclass(frozen=True)
class AuditScore:
    questions: int
    marked: int
    correct: int
    wrong_ids: list[str] = field(default_factory=list)

    @property
    def share(self) -> float | None:
        """Correct ÷ marked, or None before anything is marked."""
        return round(self.correct / self.marked, 3) if self.marked else None

    @property
    def passes(self) -> bool:
        """The bar is met only when every question is marked and at least 95% are correct."""
        return self.marked == self.questions > 0 and self.share is not None and self.share >= BAR


def checklist(questions: list[AuditQuestion]) -> str:
    lines = [
        "# Question audit",
        "",
        "For each question, read the quote and tick **one** box: is the marked answer correct, and can the question",
        "be answered from the quote alone? Then run `run_agents.py audit-score <this file>`.",
        "",
    ]
    for n, q in enumerate(questions, start=1):
        lines += [f"## {n} · {q.source} · segment {q.segment + 1} · `{q.item_id}`", "", q.question, ""]
        for i, option in enumerate(q.options):
            lines.append(
                f"- **{LETTERS[i]}. {option}** ← marked correct" if i == q.key_index else f"- {LETTERS[i]}. {option}"
            )
        times = f" ({_clock(q.start)}–{_clock(q.end)})" if q.start is not None and q.end is not None else ""
        lines += [
            "",
            f'> "{q.quote}"{times}',
            "",
            "- [ ] correct and answerable",
            "- [ ] wrong or unanswerable — why:",
            "",
        ]
    return "\n".join(lines)


def score(text: str) -> AuditScore:
    """Read a marked checklist. A question with both boxes ticked is an error, so a slip can't pass as correct."""
    headings = list(_HEADING.finditer(text))
    correct, marked, wrong = 0, 0, []
    for i, heading in enumerate(headings):
        block = text[heading.end() : headings[i + 1].start() if i + 1 < len(headings) else len(text)]
        ticked = {m["label"] for m in _BOX.finditer(block) if m["mark"] in "xX"}
        if len(ticked) == 2:
            raise ValueError(f"{heading['id']}: tick one box, not both")
        if ticked:
            marked += 1
            if "correct and answerable" in ticked:
                correct += 1
            else:
                wrong.append(heading["id"])
    return AuditScore(questions=len(headings), marked=marked, correct=correct, wrong_ids=wrong)


def _clock(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 60:02d}:{whole % 60:02d}"
