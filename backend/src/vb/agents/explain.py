"""Explain my mistake (F31): why a wrong answer is wrong and the answer right. Runs as the "explain_mistake" job.

Research §14: feedback that explains (0.49) beats showing the right answer (0.32). The Tutor writes the explanation
from the question's quote alone, naming a confirmed confusion (F11) if the wrong option belongs to one. Code checks
every phrase it copies is in the quote; the Reviewer checks it agrees with the key and claims nothing the quote
doesn't support. Anything that fails is not shown: the quiz shows the plain quote instead.
"""

import uuid
from typing import Any

from vb.agents.calls import ask
from vb.agents.goals import goal_text
from vb.agents.reviewer import AGENT as REVIEWER
from vb.agents.reviewer import LETTERS
from vb.agents.schemas import ExplainReply, ExplanationCheckReply
from vb.agents.tutor import AGENT as TUTOR
from vb.core.config import get_settings
from vb.core.jobs.runner import Handler, JobContext
from vb.courses import repository as courses
from vb.learning import repository as learning
from vb.learning.confusions import is_confirmed
from vb.llm.provider import LLMProvider
from vb.llm.service import provider_from_settings
from vb.quiz import repository as quiz
from vb.quiz.schemas import Item

MAX_LENGTH = 700  # a few sentences: feedback, not a lesson


def explain_mistake_handler(provider: LLMProvider | None = None) -> Handler:
    def handle(payload: dict[str, Any], ctx: JobContext) -> None:
        chosen = provider or provider_from_settings(get_settings())
        explain_mistake(ctx, chosen, uuid.UUID(payload["explanation_id"]))

    return handle


def _flat(text: str) -> str:
    return " ".join(text.lower().split())


def check_explanation(reply: ExplainReply, quote: str) -> list[str]:
    """What is wrong with an explanation, in code, before the Reviewer sees it."""
    problems = []
    if not reply.explanation.strip():
        problems.append("the explanation is empty")
    if len(reply.explanation) > MAX_LENGTH:
        problems.append(f"the explanation is longer than {MAX_LENGTH} characters")
    problems += [f"{phrase!r} is not in the quote" for phrase in reply.quoted if _flat(phrase) not in _flat(quote)]
    return problems


def explain_mistake(ctx: JobContext, provider: LLMProvider, explanation_id: uuid.UUID) -> None:
    explanation = quiz.get_explanation_by_id(ctx.session, explanation_id)
    if explanation is None or explanation.status != "pending":
        ctx.log(TUTOR, "info", "the explanation is already written, or was deleted")
        return
    item = quiz.get_item(ctx.session, explanation.item_id)
    found = courses.get_segment(ctx.session, item.segment_id) if item else None
    learner_id = courses.course_owner(ctx.session, found[0].id) if found else None
    if item is None or found is None or learner_id is None:
        ctx.log(TUTOR, "info", "the question is gone")
        return
    course = found[0]
    chosen = explanation.chosen_index
    inputs = {
        "goal": goal_text(course.goal, course.exam_code),
        "question": item.question,
        "options": "\n".join(f"{LETTERS[i]}. {option}" for i, option in enumerate(item.options)),
        "chosen": item.options[chosen],
        "key": item.options[item.key_index],
        "quote": item.cited_quote,
        "confusion": _confusion(ctx, item, chosen, learner_id),
    }
    answer = ask(ctx, provider, TUTOR, "tutor_explain", inputs, ExplainReply)
    prompt_version, model = answer.maker
    problems = check_explanation(answer.parsed, item.cited_quote)
    if not problems:
        check = ask(
            ctx,
            provider,
            REVIEWER,
            "reviewer_explain",
            {k: inputs[k] for k in ("question", "chosen", "key", "quote")} | {"explanation": answer.parsed.explanation},
            ExplanationCheckReply,
        ).parsed
        if not check.agrees_with_key:
            problems.append(f"it doesn't agree with the key: {check.reason}")
        if not check.faithful_to_quote:
            problems.append(f"it claims more than the quote says: {check.reason}")
    if problems:
        ctx.log(REVIEWER, "flag", f"explanation not shown: {'; '.join(problems)}")
        quiz.finish_explanation(ctx.session, explanation.id, "unavailable", None, prompt_version, model)
    else:
        ctx.log(REVIEWER, "info", "explanation checked")
        quiz.finish_explanation(ctx.session, explanation.id, "ready", answer.parsed.explanation, prompt_version, model)


def _confusion(ctx: JobContext, item: Item, chosen: int, learner_id: uuid.UUID) -> str:
    """The confirmed confusion (F11) behind this wrong option, in words, or a note that there is none."""
    other = item.distractor_concepts[chosen] if chosen < len(item.distractor_concepts) else None
    if other is not None:
        for confusion in learning.confusions_for(ctx.session, learner_id):
            confirmed = is_confirmed(confusion.count)
            if confirmed and confusion.concept_id == item.concept_id and confusion.confused_with_id == other:
                concept, mixed = (
                    courses.get_concept(ctx.session, item.concept_id),
                    courses.get_concept(ctx.session, other),
                )
                if concept and mixed:
                    return (
                        f"The learner has mixed up {concept.name} with {mixed.name} before ({confusion.count} times): "
                        "name this and say how to tell them apart, from the quote."
                    )
    return "No known confusion behind this choice."
