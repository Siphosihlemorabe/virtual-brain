"""Every LLMProvider must pass these. Real models run only when explicitly allowed:

VB_RUN_CLI_TESTS=1 uv run pytest tests/contract       # claude CLI: uses your Claude Code allowance
VB_RUN_PAID_TESTS=1 VB_ANTHROPIC_API_KEY=... uv run pytest tests/contract   # API: a fraction of a cent
"""

import os
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from vb.llm.anthropic_provider import AnthropicProvider
from vb.llm.claude_cli_provider import ClaudeCLIProvider
from vb.llm.fake import FakeProvider
from vb.llm.provider import Image, LLMProvider
from vb.llm.schemas import HealthCheckReply

PAID = os.environ.get("VB_RUN_PAID_TESTS") == "1"
KEY = os.environ.get("VB_ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
CLI = os.environ.get("VB_RUN_CLI_TESTS") == "1" and shutil.which("claude") is not None


def fake() -> LLMProvider:
    return FakeProvider({HealthCheckReply: '{"status": "ok", "echo": "IAM controls access"}'})


def claude_cli() -> LLMProvider:
    return ClaudeCLIProvider()


def anthropic_api() -> LLMProvider:
    return AnthropicProvider(api_key=KEY)


PROVIDERS = [
    pytest.param(fake, id="fake"),
    pytest.param(
        claude_cli,
        id="claude_cli",
        marks=pytest.mark.skipif(not CLI, reason="set VB_RUN_CLI_TESTS=1 (needs the claude CLI, logged in)"),
    ),
    pytest.param(
        anthropic_api,
        id="anthropic",
        marks=pytest.mark.skipif(not (PAID and KEY), reason="paid test: set VB_RUN_PAID_TESTS=1 and a key"),
    ),
]


@pytest.mark.parametrize("make_provider", PROVIDERS)
def test_provider_returns_schema_checked_output(make_provider: Callable[[], LLMProvider]) -> None:
    result = make_provider().complete(
        system="Reply only with the requested JSON.",
        user='Reply with status "ok", and copy this text exactly into the echo field: IAM controls access',
        schema=HealthCheckReply,
        model="claude-haiku-4-5",
        max_tokens=200,
    )
    assert result.parsed == HealthCheckReply(status="ok", echo="IAM controls access")
    assert result.input_tokens > 0 and result.output_tokens > 0


@pytest.mark.parametrize("make_provider", PROVIDERS)
def test_provider_keeps_structured_output_with_a_multi_line_system_prompt(
    make_provider: Callable[[], LLMProvider],
) -> None:
    # Real prompts have several lines. On Windows this once dropped --json-schema for the CLI (found in M2c).
    result = make_provider().complete(
        system="You are a test.\n\nRules:\n- Reply only with the requested JSON.",
        user='Reply with status "ok", and copy this text exactly into the echo field: IAM controls access',
        schema=HealthCheckReply,
        model="claude-haiku-4-5",
        max_tokens=200,
    )
    assert result.parsed == HealthCheckReply(status="ok", echo="IAM controls access")


SLIDE = Image(
    label="Screenshot S1 (at 1:05)",
    media_type="image/png",
    data=(Path(__file__).parents[1] / "fixtures" / "slide_glacier.png").read_bytes(),  # says "Glacier Deep Archive"
)


@pytest.mark.parametrize("make_provider", PROVIDERS)
def test_provider_reads_a_screenshot(make_provider: Callable[[], LLMProvider]) -> None:
    # F21: screenshots go to the model as images, each with its label. The fake echoes what a real model reads.
    provider = make_provider()
    if isinstance(provider, FakeProvider):
        provider.replies[HealthCheckReply] = '{"status": "ok", "echo": "Glacier Deep Archive: 12 hours"}'
    result = provider.complete(
        system="Reply only with the requested JSON.",
        user='Reply with status "ok", and copy the text you see in screenshot S1 exactly into the echo field.',
        schema=HealthCheckReply,
        model="claude-haiku-4-5",
        max_tokens=200,
        images=[SLIDE],
    )
    assert result.parsed.status == "ok" and "Glacier Deep Archive" in result.parsed.echo
    if isinstance(provider, FakeProvider):
        assert provider.images == [["Screenshot S1 (at 1:05)"]]  # what each call was shown, by label
