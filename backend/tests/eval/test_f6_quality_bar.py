"""F6 quality bar with the real model: every planted fault is caught. Opt-in, because it uses your Claude allowance:

VB_RUN_CLI_TESTS=1 uv run pytest tests/eval -s      # -s prints the report
"""

import os
import shutil

import pytest
from sqlalchemy.orm import Session

from vb.agents.evaluation import load_set, score
from vb.core.jobs.runner import JobContext
from vb.llm.claude_cli_provider import ClaudeCLIProvider

CLI = os.environ.get("VB_RUN_CLI_TESTS") == "1" and shutil.which("claude") is not None


@pytest.mark.skipif(not CLI, reason="set VB_RUN_CLI_TESTS=1 (needs the claude CLI, logged in)")
def test_f6_the_reviewer_catches_every_planted_fault(session: Session, ctx: JobContext) -> None:
    report = score(ctx, ClaudeCLIProvider(), load_set())
    print("\n" + report.summary())
    assert report.missed == [], f"planted faults that went live: {[r.case_id for r in report.missed]}"
    assert report.live_correct_share >= 0.95  # F6: at least 95% of live questions are correct and answerable
