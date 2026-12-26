"""The one way the app talks to a language model: llm.service.complete(...).

Loads a versioned prompt, fills it, picks the model, asks the provider for schema-checked output (AI rule 6), and
records every call, successful or not, in llm_call.
"""

import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Generic

from sqlalchemy.orm import Session

from vb.core.config import Settings, get_settings
from vb.llm import repository
from vb.llm.anthropic_provider import AnthropicProvider
from vb.llm.claude_cli_provider import ClaudeCLIProvider
from vb.llm.fake import FakeProvider
from vb.llm.pricing import cost_usd
from vb.llm.prompts import PROMPT_DIR, load_prompt, prompt_versions, render
from vb.llm.provider import Image, LLMError, LLMProvider, T

DEFAULT_MAX_TOKENS = 4000


@dataclass(frozen=True)
class Completion(Generic[T]):
    """A model's answer, with the prompt version and model that really produced it (as recorded in llm_call)."""

    parsed: T
    prompt_id: str
    prompt_version: int
    model: str

    @property
    def maker(self) -> tuple[str, str]:
        """("tutor.v1", "claude-haiku-4-5"): stored with whatever this answer made."""
        return f"{self.prompt_id}.v{self.prompt_version}", self.model


def model_for(prompt_id: str, settings: Settings) -> str:
    return settings.llm_prompt_models.get(prompt_id, settings.llm_default_model)


def version_for(prompt_id: str, settings: Settings) -> int | None:
    """The pinned version of a prompt, or None for the newest file (to compare versions, or roll one back)."""
    return settings.llm_prompt_versions.get(prompt_id)


def check_prompt_pins(settings: Settings, directory: Path = PROMPT_DIR) -> None:
    """Fail at startup if a pin names an unknown prompt or a version that doesn't exist.

    Otherwise a typo ({"planer": 1}) would be silently ignored, and a comparison of versions would compare the
    newest version with itself without anyone noticing.
    """
    problems = []
    for prompt_id, version in settings.llm_prompt_versions.items():
        versions = prompt_versions(prompt_id, directory)
        if not versions:
            problems.append(f"{prompt_id!r} is not a prompt")
        elif version not in versions:
            problems.append(f"{prompt_id!r} has no version {version} (it has {', '.join(map(str, versions))})")
    if problems:
        raise ValueError("VB_LLM_PROMPT_VERSIONS: " + "; ".join(problems))


def provider_from_settings(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "anthropic":
        key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
        return AnthropicProvider(api_key=key)
    if settings.llm_provider == "claude_cli":
        return ClaudeCLIProvider()
    return FakeProvider(replies={})  # replies are registered by tests and by local seed data


def complete(
    session: Session,
    provider: LLMProvider,
    prompt_id: str,
    inputs: dict[str, str],
    schema: type[T],
    *,
    job_id: uuid.UUID | None = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    prompt_dir: Path = PROMPT_DIR,
    images: Sequence[Image] = (),
) -> Completion[T]:
    """Ask the model; return output matching `schema`, or raise LLMError. Every attempt is recorded.

    The answer comes with the prompt version and model it was made with, so callers store exactly what was used
    (never working it out again, which could disagree if a new prompt file appeared in between).
    """
    settings = get_settings()
    prompt = load_prompt(prompt_id, version_for(prompt_id, settings), prompt_dir)
    user = render(prompt, inputs)  # a missing input fails here, before any money is spent
    model = model_for(prompt_id, settings)

    started = time.monotonic()
    try:
        result = provider.complete(prompt.system, user, schema, model, max_tokens, images)
    except LLMError as e:
        _record(session, job_id, prompt_id, prompt.version, model, 0, 0, started, ok=False, error=str(e))
        raise
    _record(session, job_id, prompt_id, prompt.version, model, result.input_tokens, result.output_tokens, started)
    return Completion(parsed=result.parsed, prompt_id=prompt_id, prompt_version=prompt.version, model=model)


def _record(
    session: Session,
    job_id: uuid.UUID | None,
    prompt_id: str,
    prompt_version: int,
    model: str,
    input_tokens: int,
    output_tokens: int,
    started: float,
    ok: bool = True,
    error: str | None = None,
) -> None:
    repository.record_call(
        session,
        job_id=job_id,
        prompt_id=prompt_id,
        prompt_version=prompt_version,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=int((time.monotonic() - started) * 1000),
        cost_usd=cost_usd(model, input_tokens, output_tokens),
        ok=ok,
        error=error,
    )
