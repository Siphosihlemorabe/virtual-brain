"""Building a review session (F12) from the Brain's state: which concepts are due, and one question for each."""

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from vb.courses import repository as courses
from vb.learning import repository as store
from vb.learning.memory import retrievability
from vb.learning.queue import DueConcept, interleave, order, pick_item, with_confused_partners
from vb.learning.schemas import ConceptState
from vb.quiz import repository as quiz
from vb.quiz.schemas import Item

SURE = 0.9


def due_now(state: ConceptState, now: datetime) -> bool:
    """FSRS says when the next review is due; a concept is due once that moment has passed."""
    return state.card.due <= now


def confident_error_last(state: ConceptState) -> bool:
    """The last answer was wrong while Sure: hypercorrection says review it first (research §2)."""
    last = state.recent[-1] if state.recent else None
    return last is not None and not last["correct"] and last["confidence"] >= SURE


def review_items(session: Session, learner_id: uuid.UUID, course_id: uuid.UUID, now: datetime) -> list[Item]:
    """The questions to review now, in order: most urgent first, confused pairs together, no two in a row on one
    concept, and a different question from last time where one exists."""
    concept_ids = {c.id for c in courses.concepts_for(session, course_id)}
    course = courses.get_course_for(session, course_id, learner_id)
    exam_ahead = course is not None and course.days_left is not None and course.days_left >= 0  # F27
    weights = courses.concept_exam_weights(session, course_id) if exam_ahead else {}
    states = {s.concept_id: s for s in store.states_for(session, learner_id) if s.concept_id in concept_ids}
    due = [
        DueConcept(
            concept_id=s.concept_id,
            retrievability=retrievability(s.card, now),
            confident_error=confident_error_last(s),
            overconfident=s.overconfident,
            exam_weight=weights.get(s.concept_id, 0.0),
        )
        for s in states.values()
        if due_now(s, now)
    ]
    partners: dict[uuid.UUID, list[uuid.UUID]] = {}
    for confusion in store.confusions_for(session, learner_id):
        if confusion.confirmed and {confusion.concept_id, confusion.confused_with_id} <= concept_ids:
            partners.setdefault(confusion.concept_id, []).append(confusion.confused_with_id)
            partners.setdefault(confusion.confused_with_id, []).append(confusion.concept_id)

    sequence = with_confused_partners(order(due, by_exam_weight=exam_ahead), partners)
    hidden = quiz.reported_item_ids(session, learner_id, ("pending", "unclear"))
    live = quiz.live_items_for_concepts(session, sequence)
    chosen: list[tuple[uuid.UUID, Item]] = []
    for concept_id in sequence:
        items = [i for i in live.get(concept_id, []) if i.id not in hidden]
        answered = quiz.attempts_for_concept(session, learner_id, concept_id)
        last_item = answered[-1].attempt.item_id if answered else None
        item = pick_item(items, next((i for i in items if i.id == last_item), None))
        if item is not None:
            chosen.append((concept_id, item))
    return [item for _, item in interleave(chosen)]
