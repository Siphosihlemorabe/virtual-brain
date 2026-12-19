"""Building the Brain from the evidence (M4): replay a concept's answers through mastery, memory, calibration and
confusions. Plain code (AI rule: reliable decisions stay out of the model).

The attempts log is the source of truth. A concept's state is always rebuilt from all of its answers that still
count (excluded ones are skipped, F20), oldest first, so rebuilding twice gives the same result and a parameter
change only needs a rebuild.

Course-quiz answers (F25, "platform" answers: right or wrong on the first try, without a hint, in the learner's own
words) join the same replay in time order. They move mastery (weighted by VB_COURSE_QUIZ_WEIGHT) and memory, but
never calibration (the platform asked no confidence) or confusions (we don't know which wrong option was chosen).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from vb.core.config import get_settings
from vb.learning import repository as store
from vb.learning.bkt import P_L0, update
from vb.learning.calibration import WINDOW, Answer, is_overconfident, next_seen
from vb.learning.confusions import confused_with
from vb.learning.memory import card_to_dict, new_card, rating_for, review
from vb.quiz import repository as quiz
from vb.quiz.schemas import ConceptAttempt

NEUTRAL_CONFIDENCE = 0.6  # "Fairly sure": a right platform answer is graded Good for memory, since none was given


@dataclass(frozen=True)
class _Event:
    """One piece of evidence in the replay: our own answer, or a platform answer (then `ours` is None)."""

    at: datetime
    correct: bool
    ours: ConceptAttempt | None


def rebuild_concept(session: Session, learner_id: uuid.UUID, concept_id: uuid.UUID, now: datetime) -> None:
    """Recompute one learner's state for one concept, and its confusions. `now` only stamps updated_at."""
    excluded = quiz.excluded_attempt_ids(session, learner_id)
    answers = [a for a in quiz.attempts_for_concept(session, learner_id, concept_id) if a.attempt.id not in excluded]
    events = [_Event(a.attempt.answered_at, a.attempt.correct, a) for a in answers] + [
        _Event(at, correct, None) for correct, at in quiz.platform_answers_for_concept(session, learner_id, concept_id)
    ]
    events.sort(key=lambda e: (e.at, e.ours is None))  # oldest first; at the same moment, our own answer first
    if not events:
        store.delete_state(session, learner_id, concept_id)
        store.replace_confusions(session, learner_id, concept_id, {})
        return

    weight = get_settings().course_quiz_weight
    first_at = events[0].at
    p_known, card = P_L0, new_card(first_at)
    recent: list[Answer] = []
    seen = 0
    later_correct_at = None
    confusions: dict[uuid.UUID, list[uuid.UUID]] = {}
    for event in events:
        if event.correct and event.at.date() > first_at.date():
            later_correct_at = event.at
        if event.ours is None:  # a platform answer: mastery (weighted) and memory only
            p_known += weight * (update(p_known, event.correct) - p_known)
            card = review(card, rating_for(event.correct, NEUTRAL_CONFIDENCE), event.at)
            continue
        attempt = event.ours.attempt
        p_known = update(p_known, attempt.correct)
        card = review(card, rating_for(attempt.correct, attempt.confidence), attempt.answered_at)
        recent = [*recent, Answer(attempt.confidence, attempt.correct)][-WINDOW:]
        seen = next_seen(seen, is_overconfident(recent))
        other = confused_with(concept_id, event.ours.distractor_concepts, attempt.chosen_index, event.ours.key_index)
        if other is not None:
            confusions.setdefault(other, []).append(attempt.id)

    store.save_state(
        session,
        {
            "learner_id": learner_id,
            "concept_id": concept_id,
            "p_mastery": p_known,
            "fsrs_card": card_to_dict(card),
            "first_attempt_at": first_at,
            "last_correct_on_later_day_at": later_correct_at,
            "recent": [{"confidence": a.confidence, "correct": a.correct} for a in recent],
            "overconfident_seen": seen,
            "updated_at": now,
        },
    )
    store.replace_confusions(session, learner_id, concept_id, confusions)
