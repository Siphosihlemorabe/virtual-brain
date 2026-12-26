"""Scoring the Reviewer against the evaluation set: the F6 quality bar (product spec, "Evaluation set").

Each question in the set is either good or has one planted fault. The Reviewer must catch every planted fault, and
should let good questions through: a good question flagged anyway is a false alarm (a wasted fix, maybe a lost
question). Code-caught faults need no model; the others test the blind solve.
"""

import uuid
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel

from vb.agents.checks import normalize_name
from vb.agents.reviewer import Shuffle, random_order, review
from vb.agents.schemas import DraftQuestion
from vb.core.jobs.runner import JobContext
from vb.courses.schemas import Concept, Segment, TranscriptLine
from vb.llm.provider import LLMProvider

DEFAULT_SET = Path(__file__).resolve().parents[3] / "tests" / "eval" / "reviewer_cases.json"

# Every planted fault, and which part of the Reviewer must catch it.
FAULTS = {
    "paraphrased_quote": "code",  # the quote was never said like that
    "duplicate_options": "code",  # two options are the same, written differently
    "off_concept": "code",  # the question tests a concept this segment doesn't teach
    "wrong_key": "blind",  # the key marks a wrong option
    "two_correct": "blind",  # the quote makes two options correct
    "quote_does_not_support": "blind",  # a real quote, but it doesn't show the answer
}


class EvalConcept(BaseModel):
    name: str
    summary: str


class EvalQuestion(BaseModel):
    id: str
    fault: str | None  # None = a good question
    question: DraftQuestion


class EvalTranscript(BaseModel):
    id: str
    domain: str  # CLF-C02 domain it belongs to
    concepts: list[EvalConcept]
    lines: list[TranscriptLine]
    questions: list[EvalQuestion]


class EvalSet(BaseModel):
    about: str
    transcripts: list[EvalTranscript]


def load_set(path: Path = DEFAULT_SET) -> EvalSet:
    return EvalSet.model_validate_json(path.read_bytes())


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    fault: str | None
    problems: list[str]
    solved_blind: bool

    @property
    def flagged(self) -> bool:
        return bool(self.problems)


@dataclass
class Report:
    results: list[CaseResult] = field(default_factory=list)

    @property
    def planted(self) -> list[CaseResult]:
        return [r for r in self.results if r.fault]

    @property
    def missed(self) -> list[CaseResult]:
        """Planted faults that passed review: these would reach a learner."""
        return [r for r in self.planted if not r.flagged]

    @property
    def false_alarms(self) -> list[CaseResult]:
        """Good questions the Reviewer flagged anyway."""
        return [r for r in self.results if not r.fault and r.flagged]

    @property
    def live_correct_share(self) -> float:
        """Of the questions that passed review, the share that really are good (F6: at least 0.95)."""
        live = [r for r in self.results if not r.flagged]
        return sum(1 for r in live if not r.fault) / len(live) if live else 1.0

    def summary(self) -> str:
        good = [r for r in self.results if not r.fault]
        lines = [
            f"planted faults caught: {len(self.planted) - len(self.missed)}/{len(self.planted)}",
            f"good questions passed: {len(good) - len(self.false_alarms)}/{len(good)}",
            f"live questions that are good: {self.live_correct_share:.0%}",
        ]
        lines += [f"  MISSED {r.case_id} ({r.fault})" for r in self.missed]
        lines += [f"  FALSE ALARM {r.case_id}: {'; '.join(r.problems)}" for r in self.false_alarms]
        return "\n".join(lines)


def score(ctx: JobContext, provider: LLMProvider, eval_set: EvalSet, shuffle: Shuffle = random_order) -> Report:
    """Run every question through the Reviewer (no fix step: we measure the first verdict) and compare."""
    report = Report()
    course_id = uuid.uuid4()  # in memory only: the Reviewer reads segments and concepts, it doesn't store them
    for transcript in eval_set.transcripts:
        segment = Segment(
            id=uuid.uuid4(),
            lecture_id=uuid.uuid4(),
            position=0,
            start_s=transcript.lines[0].start,
            end_s=transcript.lines[-1].end,
            lines=transcript.lines,
        )
        concepts = [
            Concept(
                id=uuid.uuid4(),
                course_id=course_id,
                name=c.name,
                normalized_name=normalize_name(c.name),
                summary=c.summary,
                first_segment_id=segment.id,
                task_statement_id=None,
            )
            for c in transcript.concepts
        ]
        for case in transcript.questions:
            result = review(ctx, provider, case.question, segment, concepts, concepts, shuffle)
            report.results.append(CaseResult(case.id, case.fault, result.problems, result.solved_blind))
            verdict = f"flagged: {'; '.join(result.problems)}" if result.problems else "passed"
            ctx.log("Reviewer", "flag" if result.problems else "info", f"{case.id} ({case.fault or 'good'}): {verdict}")
    return report
