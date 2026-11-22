"""The Brain page (F13): the plain list of what to do next, and the data the 3D view draws (F14).

Every number here comes from the learning module's own state and functions, so the page can never disagree with
what the Brain uses to schedule reviews.
"""

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from vb.courses import repository as courses
from vb.courses.schemas import Course
from vb.learning import repository as store
from vb.learning.memory import retrievability
from vb.learning.reviews import due_now
from vb.learning.schemas import (
    BrainNode,
    BrainSummary,
    ConceptRef,
    ConfusedPair,
    ConfusionLink,
    PrerequisiteLink,
)


def brain_summary(session: Session, learner_id: uuid.UUID, course: Course, now: datetime) -> BrainSummary:
    concepts = courses.concepts_for(session, course.id)
    names = {c.id: c.name for c in concepts}
    states = {s.concept_id: s for s in store.states_for(session, learner_id) if s.concept_id in names}
    recall = {concept_id: retrievability(s.card, now) for concept_id, s in states.items()}
    links = courses.prerequisites_for(session, course.id)
    confusions = [
        c
        for c in store.confusions_for(session, learner_id)
        if c.confirmed and c.concept_id in names and c.confused_with_id in names
    ]
    lectures = courses.lectures_for(session, course.id)

    def ref(concept_id: uuid.UUID) -> ConceptRef:
        return ConceptRef(id=concept_id, name=names[concept_id])

    def mastered(concept_id: uuid.UUID) -> bool:
        state = states.get(concept_id)
        return state is not None and state.mastered

    requires: dict[uuid.UUID, list[uuid.UUID]] = {}
    for link in links:
        requires.setdefault(link.concept_id, []).append(link.requires_id)

    return BrainSummary(
        course=course.name,
        current_lecture=lectures[-1].title if lectures else None,
        learned=sum(s.p_mastery for s in states.values()) / len(states) if states else None,
        recall_today=sum(recall.values()) / len(recall) if recall else None,
        due_now=[ref(c.id) for c in concepts if c.id in states and due_now(states[c.id], now)],
        overconfident=[ref(c.id) for c in concepts if c.id in states and states[c.id].overconfident],
        often_confused=[
            ConfusedPair(concept=names[c.concept_id], confused_with=names[c.confused_with_id], count=c.count)
            for c in confusions
        ],
        ready_next=[
            ref(c.id)
            for c in concepts
            if not mastered(c.id) and c.id in requires and all(mastered(r) for r in requires[c.id])
        ],
        concepts=[
            BrainNode(
                id=c.id,
                name=c.name,
                met=c.id in states,
                p_mastery=states[c.id].p_mastery if c.id in states else None,
                retrievability=recall.get(c.id),
                due=c.id in states and due_now(states[c.id], now),
                overconfident=c.id in states and states[c.id].overconfident,
                mastered=mastered(c.id),
            )
            for c in concepts
        ],
        prerequisites=[PrerequisiteLink(concept_id=link.concept_id, requires_id=link.requires_id) for link in links],
        confusions=[
            ConfusionLink(concept_id=c.concept_id, confused_with_id=c.confused_with_id, count=c.count)
            for c in confusions
        ],
    )
