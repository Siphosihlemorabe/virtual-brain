"""F4 (M2d): a prompt's version can be pinned (VB_LLM_PROMPT_VERSIONS) to compare versions or roll one back.

A temporary prompt folder holds a v1 and a v2, so pinning really changes which one is used.
"""

from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from vb.core.config import Settings
from vb.llm import repository
from vb.llm.fake import FakeProvider
from vb.llm.schemas import HealthCheckReply
from vb.llm.service import check_prompt_pins, complete

REPLY = '{"status": "ok", "echo": "x"}'


@pytest.fixture
def prompts(tmp_path: Path) -> Path:
    (tmp_path / "demo.v1.md").write_text("You are version one.\n---\nSay $word.", encoding="utf-8")
    (tmp_path / "demo.v2.md").write_text("You are version two.\n---\nSay $word.", encoding="utf-8")
    return tmp_path


def use_settings(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> None:
    monkeypatch.setattr("vb.llm.service.get_settings", lambda: settings)


def test_f4_without_a_pin_the_newest_version_is_used_and_reported(
    session: Session, prompts: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_settings(monkeypatch, Settings())
    provider = FakeProvider({HealthCheckReply: REPLY})
    answer = complete(session, provider, "demo", {"word": "hi"}, HealthCheckReply, prompt_dir=prompts)
    assert provider.calls[0][0] == "You are version two."
    assert answer.prompt_version == 2 and answer.maker[0] == "demo.v2"


def test_f4_a_pin_picks_the_older_version_and_both_the_answer_and_the_record_say_so(
    session: Session, prompts: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_settings(monkeypatch, Settings(llm_prompt_versions={"demo": 1}))
    provider = FakeProvider({HealthCheckReply: REPLY})
    answer = complete(session, provider, "demo", {"word": "hi"}, HealthCheckReply, prompt_dir=prompts)
    assert provider.calls[0][0] == "You are version one."  # the pinned prompt was really sent
    assert answer.maker[0] == "demo.v1"
    [call] = repository.calls_for_prompt(session, "demo")
    assert call.prompt_version == 1  # the call log agrees with what the answer reports


def test_f4_a_pin_to_a_known_prompt_and_version_is_accepted(prompts: Path) -> None:
    check_prompt_pins(Settings(llm_prompt_versions={"demo": 1}), prompts)


def test_f4_a_typo_in_a_pin_fails_at_startup(prompts: Path) -> None:
    with pytest.raises(ValueError, match="'dmeo' is not a prompt"):
        check_prompt_pins(Settings(llm_prompt_versions={"dmeo": 1}), prompts)


def test_f4_a_pin_to_a_version_that_does_not_exist_fails_at_startup(prompts: Path) -> None:
    with pytest.raises(ValueError, match="'demo' has no version 3 \\(it has 1, 2\\)"):
        check_prompt_pins(Settings(llm_prompt_versions={"demo": 3}), prompts)


def test_f4_the_real_prompts_pass_with_no_pins() -> None:
    check_prompt_pins(Settings(llm_prompt_versions={}))
    check_prompt_pins(Settings(llm_prompt_versions={"planner": 1}))
