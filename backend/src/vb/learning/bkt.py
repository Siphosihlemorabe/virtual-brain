"""Mastery by Bayesian Knowledge Tracing (F8, slice-1-design §8.2, research §3.1). Pure functions.

P(L) is the chance the learner knows the concept. After each answer it is updated from the evidence, then the
learner may have learned from the attempt itself (T). The parameters are starting guesses inside Corbett and
Anderson's bounds (G < 0.3, S < 0.1), to be refitted once there is data.
"""

from collections.abc import Iterable
from datetime import datetime

P_L0 = 0.2  # before any answer: probably not known yet
T = 0.15  # chance of learning it from one attempt
G = 0.25  # guess: chance of a right answer without knowing it (4 options)
S = 0.08  # slip: chance of a wrong answer despite knowing it
MASTERED_AT = 0.95  # design choice (D4); revisit with data


def update(p_known: float, correct: bool) -> float:
    """P(L) after one answer: Bayes on the evidence, then the learning step."""
    if correct:
        evidence = p_known * (1 - S) / (p_known * (1 - S) + (1 - p_known) * G)
    else:
        evidence = p_known * S / (p_known * S + (1 - p_known) * (1 - G))
    return evidence + (1 - evidence) * T


def is_mastered(p_known: float, first_attempt_at: datetime | None, correct_at: Iterable[datetime]) -> bool:
    """D4: P(L) ≥ 0.95 and at least one right answer on a later calendar day than the first attempt.

    Three right answers in one sitting can reach 0.96, but recall on another day is what shows it was learned,
    not just held in mind for a few minutes. Days are UTC calendar days for now.
    """
    if first_attempt_at is None or p_known < MASTERED_AT:
        return False
    first_day = first_attempt_at.date()
    return any(at.date() > first_day for at in correct_at)
