"""How agents call the model: through llm.service, linked to the job, with failures logged before they propagate."""

from vb.core.config import get_settings
from vb.core.jobs.runner import JobContext
from vb.llm.prompts import load_prompt
from vb.llm.provider import LLMError, LLMProvider, T
from vb.llm.service import complete, model_for


def ask(
    ctx: JobContext, provider: LLMProvider, agent: str, prompt_id: str, inputs: dict[str, str], schema: type[T]
) -> T:
    """One model call for one agent. On failure the error is logged, then raised so the job is retried.

    Logging commits, which keeps the llm_call record of the failed call: the runner rolls back whatever is
    uncommitted when a job fails, and every call must be recorded, including failed ones (AI rule 6).
    """
    try:
        return complete(ctx.session, provider, prompt_id, inputs, schema, job_id=ctx.job_id)
    except LLMError as e:
        ctx.log(agent, "error", f"{prompt_id} failed: {e}")
        raise


def made_by(prompt_id: str) -> tuple[str, str]:
    """(prompt version, model) for a prompt, e.g. ("tutor.v1", "claude-haiku-4-5"): stored with what it made."""
    return f"{prompt_id}.v{load_prompt(prompt_id).version}", model_for(prompt_id, get_settings())
