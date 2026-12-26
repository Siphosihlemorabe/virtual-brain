"""F28: moving a lecture to another course. Its segments, screenshots and course quizzes go with it; its concepts
move, or merge into a same-named concept, or are copied; answers stay and the Brain is rebuilt; no answer is deleted."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.capture import repository as capture
from vb.core.db import utcnow
from vb.courses import repository as courses
from vb.courses.move import move_lecture
from vb.courses.transcripts import Cue
from vb.learning import repository as brain
from vb.learning.brain import rebuild_concept
from vb.quiz import repository as quiz


class World:
    """One learner; an AWS course with a Python lecture in it by mistake; a Python course to move it to."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.learner = create_learner(session).id
        self.aws = courses.create_course(session, self.learner, "AWS", None, None).id
        self.python = courses.create_course(session, self.learner, "Python", None, None).id
        aws_lecture = courses.create_lecture(session, self.aws, "EC2", "capture", [[Cue(0, 5, "EC2 runs servers.")]])
        [self.aws_segment] = courses.segments_for(session, aws_lecture.id)
        self.lecture = courses.create_lecture(
            session, self.aws, "Lists", "capture", [[Cue(0, 5, "A list holds items.")], [Cue(5, 9, "Use loops.")]]
        )
        self.segments = courses.segments_for(session, self.lecture.id)
        py_lecture = courses.create_lecture(session, self.python, "Basics", "text", [[Cue(None, None, "Variables.")]])
        [self.python_segment] = courses.segments_for(session, py_lecture.id)

    def concept(self, course_id: uuid.UUID, name: str, segment_id: uuid.UUID) -> uuid.UUID:
        return courses.find_or_create_concept(self.session, course_id, name, f"{name}.", segment_id)[0].id

    def item(self, concept_id: uuid.UUID, segment_id: uuid.UUID, answered: bool = True) -> uuid.UUID:
        item = quiz.create_item(
            self.session,
            concept_id=concept_id,
            segment_id=segment_id,
            question=f"Q about {concept_id}?",
            options=["right", "w1", "w2", "w3"],
            key_index=0,
            cited_start_s=None,
            cited_end_s=None,
            cited_quote="x",
            distractor_concepts=[None] * 4,
            status="live",
            review_log=[],
            prompt_version="tutor.v3",
            model="fake",
        )
        if answered:
            quiz.record_attempt(
                self.session, learner_id=self.learner, item_id=item.id, chosen_index=0, correct=True,
                confidence=0.6, seconds_taken=3.0, answered_at=utcnow() - timedelta(days=1),
            )  # fmt: skip
            rebuild_concept(self.session, self.learner, concept_id, now=utcnow())
        return item.id

    def concept_named(self, course_id: uuid.UUID, name: str) -> uuid.UUID | None:
        return next((c.id for c in courses.concepts_for(self.session, course_id) if c.name == name), None)


@pytest.fixture
def world(session: Session) -> World:
    return World(session)


def test_f28_the_lecture_and_its_material_move_to_the_other_course(world: World) -> None:
    shot = capture.add_screenshot(world.session, world.lecture.id, 3.0, "auto", "image/png", "a" * 32 + ".png")
    move_lecture(world.session, world.lecture.id, world.python)
    assert courses.lecture_course_id(world.session, world.lecture.id) == world.python
    assert [s.id for s in courses.segments_for(world.session, world.lecture.id)] == [s.id for s in world.segments]
    assert capture.get_screenshot(world.session, shot.id) is not None  # still the lecture's


def test_f28_a_concept_only_this_lecture_taught_moves_whole_with_its_answers(world: World) -> None:
    lists = world.concept(world.aws, "Python list", world.segments[0].id)
    item = world.item(lists, world.segments[0].id)
    before = brain.get_state(world.session, world.learner, lists)

    move_lecture(world.session, world.lecture.id, world.python)

    assert world.concept_named(world.python, "Python list") == lists  # the same concept, now in Python
    assert world.concept_named(world.aws, "Python list") is None
    assert quiz.get_item(world.session, item).concept_id == lists  # type: ignore[union-attr]
    after = brain.get_state(world.session, world.learner, lists)
    assert before is not None and after is not None and after.p_mastery == before.p_mastery
    assert len(quiz.attempts_for_item(world.session, item)) == 1  # no answer deleted


def test_f28_a_concept_the_target_already_has_is_merged_into_it(world: World) -> None:
    here = world.concept(world.aws, "Variables", world.segments[0].id)
    there = world.concept(world.python, "Variables", world.python_segment.id)
    item = world.item(here, world.segments[0].id)

    move_lecture(world.session, world.lecture.id, world.python)

    assert quiz.get_item(world.session, item).concept_id == there  # type: ignore[union-attr]
    assert world.concept_named(world.aws, "Variables") is None  # emptied by the merge, so gone
    assert brain.get_state(world.session, world.learner, here) is None
    state = brain.get_state(world.session, world.learner, there)
    assert state is not None and state.first_attempt_at is not None  # the answer now counts for the target concept


def test_f28_a_concept_the_old_course_still_uses_is_copied_not_taken(world: World) -> None:
    servers = world.concept(world.aws, "Servers", world.aws_segment.id)  # taught in the AWS lecture
    world.item(servers, world.aws_segment.id)
    in_lists = world.item(servers, world.segments[1].id)  # also tested in the lecture being moved

    move_lecture(world.session, world.lecture.id, world.python)

    copy = world.concept_named(world.python, "Servers")
    assert copy is not None and copy != servers
    assert world.concept_named(world.aws, "Servers") == servers  # the AWS course keeps its own
    assert quiz.get_item(world.session, in_lists).concept_id == copy  # type: ignore[union-attr]
    assert brain.get_state(world.session, world.learner, servers) is not None  # rebuilt from the AWS answer only
    assert brain.get_state(world.session, world.learner, copy) is not None


def test_f28_course_quizzes_and_their_answers_point_at_the_target_concepts(world: World) -> None:
    here = world.concept(world.aws, "Variables", world.segments[0].id)
    there = world.concept(world.python, "Variables", world.python_segment.id)
    course_quiz = capture.add_course_quiz(world.session, uuid.uuid4(), world.lecture.id, "Q?", ["a", "b"], [here])
    quiz.record_course_quiz_answer(world.session, world.learner, course_quiz.id, "right_first_try", [here])

    move_lecture(world.session, world.lecture.id, world.python)

    assert capture.get_course_quiz(world.session, course_quiz.id).concept_ids == [there]  # type: ignore[union-attr]
    assert quiz.platform_answers_for_concept(world.session, world.learner, there) != []
