"""F31: after a wrong answer, the Tutor explains why the choice is wrong and the answer right, from the question's
quote; a confirmed confusion is named; the Reviewer checks it agrees with the key and quotes only the quote. A failed
check leaves no explanation (the plain quote is shown instead)."""

import uuid
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy.orm import Session

from vb.agents.explain import explain_mistake_handler
from vb.agents.schemas import ExplainReply, ExplanationCheckReply
from vb.core.db import utcnow
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import run_job
from vb.courses.repository import course_owner, find_or_create_concept
from vb.courses.schemas import Course, Segment
from vb.learning.repository import replace_confusions
from vb.llm.fake import FakeProvider
from vb.quiz import repository as quiz
from vb.quiz.schemas import Explanation

NewSegment = Callable[..., tuple[Course, Segment]]
QUOTE = "AWS is responsible for security of the cloud"
GOOD = ExplainReply(
    explanation="You chose the customer, but the lecture says AWS is responsible for security of the cloud: the "
    "hardware and facilities are AWS's job.",
    quoted=["AWS is responsible for security of the cloud"],
)


class Wrong:
    """A question about the shared responsibility model, answered wrong ("The customer")."""

    def __init__(self, session: Session, new_segment: NewSegment) -> None:
        self.session = session
        course, segment = new_segment()
        owner = course_owner(session, course.id)
        assert owner is not None
        self.learner = owner
        self.concept = find_or_create_concept(session, course.id, "Shared responsibility model", "x", segment.id)[0]
        self.other = find_or_create_concept(session, course.id, "Customer responsibility", "y", segment.id)[0]
        self.item = quiz.create_item(
            session, concept_id=self.concept.id, segment_id=segment.id, question="Who secures the hardware?",
            options=["AWS", "The customer", "Both", "Neither"], key_index=0, cited_start_s=5.0, cited_end_s=10.0,
            cited_quote=QUOTE, distractor_concepts=[None, self.other.id, None, None], status="live", review_log=[],
            prompt_version="tutor.v3", model="fake",
        )  # fmt: skip
        quiz.record_attempt(
            session, learner_id=self.learner, item_id=self.item.id, chosen_index=1, correct=False, confidence=0.9,
            seconds_taken=4.0, answered_at=utcnow() - timedelta(minutes=1),
        )  # fmt: skip

    def run(self, provider: FakeProvider) -> Explanation:
        explanation = quiz.request_explanation(self.session, self.item.id, 1)
        job = jobs.enqueue(self.session, "explain_mistake", {"explanation_id": str(explanation.id)})
        run_job(self.session, job.id, {"explain_mistake": explain_mistake_handler(provider)})
        found = quiz.get_explanation(self.session, self.item.id, 1)
        assert found is not None
        return found


def replies(reply: ExplainReply = GOOD, agrees: bool = True, faithful: bool = True) -> FakeProvider:
    check = ExplanationCheckReply(agrees_with_key=agrees, faithful_to_quote=faithful, reason="Checked.")
    return FakeProvider({ExplainReply: reply.model_dump_json(), ExplanationCheckReply: check.model_dump_json()})


def test_f31_a_wrong_answer_gets_a_checked_explanation(session: Session, new_segment: NewSegment) -> None:
    provider = replies()
    explanation = Wrong(session, new_segment).run(provider)

    assert explanation.status == "ready"
    assert explanation.text == GOOD.explanation
    user = provider.calls[0][1]
    assert "The customer" in user and "AWS" in user and QUOTE in user  # the choice, the key and the quote
    assert explanation.prompt_version is not None and explanation.prompt_version.startswith("tutor_explain.v")


def test_f31_a_confirmed_confusion_is_named(session: Session, new_segment: NewSegment) -> None:
    wrong = Wrong(session, new_segment)
    replace_confusions(session, wrong.learner, wrong.concept.id, {wrong.other.id: [uuid.uuid4(), uuid.uuid4()]})
    provider = replies()
    wrong.run(provider)
    assert "Customer responsibility" in provider.calls[0][1]  # the Tutor is told what the learner mixes up


def test_f31_an_explanation_quoting_what_the_quote_doesnt_say_is_not_shown(
    session: Session, new_segment: NewSegment
) -> None:
    made_up = ExplainReply(explanation="AWS patches your OS.", quoted=["AWS patches your guest operating system"])
    provider = replies(made_up)
    explanation = Wrong(session, new_segment).run(provider)
    assert (explanation.status, explanation.text) == ("unavailable", None)
    assert len(provider.calls) == 1  # code turned it down: no Reviewer call


def test_f31_the_reviewer_must_find_it_agrees_with_the_key_and_the_quote(
    session: Session, new_segment: NewSegment
) -> None:
    assert Wrong(session, new_segment).run(replies(agrees=False)).status == "unavailable"


def test_f31_the_reviewer_must_find_it_faithful_to_the_quote(session: Session, new_segment: NewSegment) -> None:
    assert Wrong(session, new_segment).run(replies(faithful=False)).status == "unavailable"
