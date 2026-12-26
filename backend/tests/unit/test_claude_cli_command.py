"""The claude CLI provider builds a command that survives Windows: no line breaks in any argument.

On Windows `claude` is an npm .CMD shim, and cmd.exe cuts a command line at a line break, so every argument after a
multi-line system prompt (including --json-schema) was silently lost (found in M2c). The system prompt now goes
in a temporary file.
"""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from vb.llm.claude_cli_provider import ClaudeCLIProvider
from vb.llm.schemas import HealthCheckReply

SYSTEM = "You are the Reviewer.\n\nRules:\n- Use only the quote.\n- Reply only with JSON."


def test_no_argument_contains_a_line_break_and_the_prompt_file_is_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        seen["command"] = command
        prompt_file = Path(command[command.index("--system-prompt-file") + 1])
        seen["file"], seen["system"] = prompt_file, prompt_file.read_text(encoding="utf-8")
        reply = {"is_error": False, "structured_output": {"status": "ok", "echo": "x"}, "usage": {}}
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps(reply), stderr="")

    monkeypatch.setattr("vb.llm.claude_cli_provider.shutil.which", lambda name: "claude.CMD")
    monkeypatch.setattr("vb.llm.claude_cli_provider.subprocess.run", fake_run)

    ClaudeCLIProvider().complete(SYSTEM, "user\nmessage", HealthCheckReply, "claude-haiku-4-5", 100)

    assert not any("\n" in argument for argument in seen["command"])
    assert "--system-prompt" not in seen["command"]  # only the file form
    assert seen["system"] == SYSTEM  # the prompt arrives whole
    assert not seen["file"].exists()  # cleaned up after the call
