"""Development-only provider: Claude through the local `claude` CLI (Claude Code), using your Claude Code login.

No API key and no API bill, but it only works on a machine where you are logged in to Claude Code, so it can
never be deployed. Production uses AnthropicProvider. Structured output comes from the CLI's --json-schema option.
Images (F21) go in as one stream-json message; the CLI then answers in stream-json, ending with a "result" event
(checked by hand on 19 Dec: it read the text of a test slide exactly).
"""

import json
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from vb.llm.anthropic_provider import content_blocks
from vb.llm.provider import Image, LLMError, ProviderResult, T


class ClaudeCLIProvider:
    def __init__(self, executable: str = "claude", timeout_seconds: float = 180.0) -> None:
        self.executable = executable
        self.timeout_seconds = timeout_seconds

    def complete(
        self, system: str, user: str, schema: type[T], model: str, max_tokens: int, images: Sequence[Image] = ()
    ) -> ProviderResult[T]:
        # max_tokens has no CLI option; the CLI manages output length itself.
        path = shutil.which(self.executable)
        if path is None:
            raise LLMError(f"{self.executable!r} CLI not found on PATH")
        # The system prompt goes in a file, not on the command line: on Windows `claude` is an npm .CMD shim, and
        # cmd.exe cuts the command line at a line break, silently dropping every later argument (--json-schema
        # included). Found in M2c, when prompts first had several lines.
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as prompt_file:
            prompt_file.write(system)
        command = [
            path,
            "-p",  # print the answer and exit (non-interactive)
            "--safe-mode",  # ignore local customisations, so answers don't depend on this machine's setup
            "--no-session-persistence",  # don't save a chat session for every call
            "--tools",
            "",  # no tools: the model only answers, it can't read files or run commands
            *_formats(bool(images)),
            "--model",
            model,
            "--system-prompt-file",
            prompt_file.name,
            "--json-schema",
            json.dumps(schema.model_json_schema()),  # the reply must match the Pydantic schema (one line)
        ]
        if any("\n" in argument for argument in command):
            raise LLMError("a claude CLI argument contains a line break, which Windows would cut short")
        try:
            completed = subprocess.run(
                command,
                input=_stdin(user, images),  # the message goes in on stdin, not on the command line
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=self.timeout_seconds,
                cwd=tempfile.gettempdir(),  # run outside the repo so no project files are picked up
            )
        except subprocess.TimeoutExpired as e:
            raise LLMError(f"claude CLI timed out after {self.timeout_seconds:.0f}s") from e
        finally:
            Path(prompt_file.name).unlink(missing_ok=True)

        try:
            data = _result(completed.stdout, streamed=bool(images))
        except (json.JSONDecodeError, LookupError) as e:
            raise LLMError(f"claude CLI gave no JSON: {(completed.stderr or completed.stdout)[:200]}") from e
        if data.get("is_error"):
            raise LLMError(f"claude CLI error: {str(data.get('result'))[:200]}")
        structured = data.get("structured_output")
        if structured is None:
            raise LLMError("claude CLI returned no structured output")
        try:
            parsed = schema.model_validate(structured)
        except ValidationError as e:
            raise LLMError(f"reply does not match {schema.__name__}: {e.error_count()} error(s)") from e

        usage = data.get("usage") or {}
        return ProviderResult(
            parsed=parsed,
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
        )


def _formats(with_images: bool) -> list[str]:
    """Text in and one JSON answer out; or, with images, stream-json both ways (the CLI requires the pair)."""
    if with_images:
        return ["--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]
    return ["--output-format", "json"]


def _stdin(user: str, images: Sequence[Image]) -> str:
    if not images:
        return user
    message = {"type": "user", "message": {"role": "user", "content": content_blocks(user, images)}}
    return json.dumps(message) + "\n"


def _result(stdout: str, streamed: bool) -> dict[str, Any]:
    """The answer: the whole output, or in stream-json the last "result" event (LookupError if there is none)."""
    if not streamed:
        data: dict[str, Any] = json.loads(stdout)
        return data
    events = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    results = [event for event in events if event.get("type") == "result"]
    if not results:
        raise LookupError("no result event")
    last: dict[str, Any] = results[-1]
    return last
