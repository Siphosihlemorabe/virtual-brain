"""How agents call the model: through llm.service, linked to the job, with failures logged before they propagate."""

from collections.abc import Sequence

from vb.core.jobs.runner import JobContext
from vb.llm.provider import Image, LLMError, LLMProvider, T
from vb.llm.service import Completion, complete

# (prompt version, model) that made something, e.g. ("tutor.v1", "claude-haiku-4-5"): stored with what it made.
Maker = tuple[str, str]


def ask(
    ctx: JobContext,
    provider: LLMProvider,
    agent: str,
    prompt_id: str,
    inputs: dict[str, str],
    schema: type[T],
    images: Sequence[Image] = (),
) -> Completion[T]:
    """One model call for one agent. On failure the error is logged, then raised so the job is retried.

    Logging commits, which keeps the llm_call record of the failed call: the runner rolls back whatever is
    uncommitted when a job fails, and every call must be recorded, including failed ones (AI rule 6).
    """
    try:
        return complete(ctx.session, provider, prompt_id, inputs, schema, job_id=ctx.job_id, images=images)
    except LLMError as e:
        ctx.log(agent, "error", f"{prompt_id} failed: {e}")
        raise
