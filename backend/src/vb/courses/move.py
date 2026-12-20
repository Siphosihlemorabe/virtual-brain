"""Moving a lecture to another course (F28), once the learner has chosen to.

The lecture's segments, screenshots and course quizzes stay with it (they point at the lecture). Each concept it uses
goes to the target course in one of three ways:
- merged into the target's concept of the same name, if there is one;
- moved whole, if this lecture taught it first and nothing outside the lecture uses it;
- copied otherwise (the old course still uses it).
Questions, course quizzes and course-quiz answers are re-pointed; no answer is ever deleted; a concept left empty by a
merge is removed; and the learner's Brain is rebuilt for every concept touched.
"""

import uuid

from sqlalchemy.orm import Session

from vb.capture import repository as capture
from vb.core.db import utcnow
from vb.courses import repository as courses
from vb.learning import repository as learning
from vb.learning.brain import rebuild_concept
from vb.quiz import repository as quiz


def move_lecture(session: Session, lecture_id: uuid.UUID, target_course_id: uuid.UUID) -> None:
    source_course_id = courses.lecture_course_id(session, lecture_id)
    learner_id = courses.course_owner(session, target_course_id)
    if source_course_id is None or learner_id is None or source_course_id == target_course_id:
        return
    segment_ids = [s.id for s in courses.segments_for(session, lecture_id)]
    items = quiz.items_for_segments(session, segment_ids)
    course_quizzes = capture.course_quizzes_for_lectures(session, [lecture_id])
    other_lectures = [lec.id for lec in courses.lectures_for(session, source_course_id) if lec.id != lecture_id]
    used_elsewhere = {c for q in capture.course_quizzes_for_lectures(session, other_lectures) for c in q.concept_ids}
    target_tasks = {t.id for t in courses.task_statements_for_course(session, target_course_id)}

    used = {i.concept_id for i in items} | {c for q in course_quizzes for c in q.concept_ids}
    used |= {c.id for c in courses.concepts_first_taught_in(session, segment_ids)}
    mapping: dict[uuid.UUID, uuid.UUID | None] = {}
    moved, merged = [], []
    for concept_id in sorted(used):
        concept = courses.get_concept(session, concept_id)
        if concept is None:
            continue
        task = concept.task_statement_id if concept.task_statement_id in target_tasks else None
        same_name = courses.find_concept(session, target_course_id, concept.name)
        taught_here = concept.first_segment_id in segment_ids
        if same_name is not None:
            mapping[concept_id] = same_name.id
            merged.append(concept_id)
        elif (
            taught_here
            and concept_id not in used_elsewhere
            and not quiz.concept_has_items_outside(session, concept_id, segment_ids)
        ):
            courses.move_concept(session, concept_id, target_course_id, task)
            mapping[concept_id] = concept_id
            moved.append(concept_id)
        else:
            first_segment = concept.first_segment_id if taught_here else segment_ids[0]
            copy, _ = courses.find_or_create_concept(
                session, target_course_id, concept.name, concept.summary, first_segment, task
            )
            mapping[concept_id] = copy.id

    quiz.remap_items(session, [i.id for i in items], mapping)
    capture.remap_course_quizzes(session, lecture_id, mapping)
    quiz.remap_course_quiz_answers(session, [q.id for q in course_quizzes], mapping)
    courses.set_lecture_course(session, lecture_id, target_course_id)
    courses.drop_links_across_courses(session, moved)

    emptied = [
        c
        for c in merged
        if c not in used_elsewhere
        and not quiz.concept_has_items_outside(session, c, segment_ids)
        and (concept := courses.get_concept(session, c)) is not None
        and concept.first_segment_id in segment_ids
    ]
    for concept_id in emptied:
        learning.delete_concept_data(session, concept_id)
        courses.delete_concept(session, concept_id)

    now = utcnow()
    touched = {c for c in mapping if c not in emptied} | {t for t in mapping.values() if t is not None}
    for concept_id in sorted(touched):
        rebuild_concept(session, learner_id, concept_id, now=now)
