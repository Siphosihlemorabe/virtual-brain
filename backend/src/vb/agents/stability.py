"""How stable the Planner's concepts are (M2d). Pure functions: no database, no model.

Concepts are the Brain's units (mastery, memory and confusions are stored per concept), so the same idea should
become the same concept every time. We read one segment several times and compare the concept names found.
"""

from collections.abc import Sequence
from itertools import combinations

from vb.agents.checks import normalize_name
from vb.agents.tutor import MAX_QUESTIONS


def agreement(runs: Sequence[Sequence[str]]) -> float | None:
    """The average overlap between every pair of runs (Jaccard: shared names / all names), from 0 to 1.

    1.0 means every run found the same concepts (after normalising: "S3 buckets" = "s3 bucket"). None for fewer
    than two runs, which can't be compared. Two runs that both find nothing agree (an introduction, every time).
    """
    if len(runs) < 2:
        return None
    sets = [{normalize_name(name) for name in run} for run in runs]
    scores = [len(a & b) / len(a | b) if a | b else 1.0 for a, b in combinations(sets, 2)]
    return round(sum(scores) / len(scores), 3)


def uncoverable_share(concepts_per_segment: Sequence[int]) -> float:
    """The share of concepts that can't all get a question: the Tutor writes at most 3 per segment.

    A lower bound on concepts the quiz can never measure (some segments' questions may also double up).
    """
    total = sum(concepts_per_segment)
    if total == 0:
        return 0.0
    beyond = sum(max(0, n - MAX_QUESTIONS) for n in concepts_per_segment)
    return round(beyond / total, 3)
