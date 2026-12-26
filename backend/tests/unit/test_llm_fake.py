"""The fake provider can play a script: several replies for the same kind of question, in order."""

import pytest

from vb.llm.fake import FakeProvider
from vb.llm.provider import LLMError
from vb.llm.schemas import HealthCheckReply

FIRST = '{"status": "ok", "echo": "first"}'
SECOND = '{"status": "ok", "echo": "second"}'


def ask(provider: FakeProvider) -> str:
    return provider.complete("system", "user", HealthCheckReply, "model", 100).parsed.echo


def test_a_single_reply_is_given_every_time() -> None:
    provider = FakeProvider({HealthCheckReply: FIRST})
    assert [ask(provider), ask(provider)] == ["first", "first"]


def test_a_list_of_replies_is_played_in_order() -> None:
    provider = FakeProvider({HealthCheckReply: [FIRST, SECOND]})
    assert [ask(provider), ask(provider)] == ["first", "second"]


def test_running_out_of_scripted_replies_is_an_error() -> None:
    provider = FakeProvider({HealthCheckReply: [FIRST]})
    ask(provider)
    with pytest.raises(LLMError, match="no more recorded replies for HealthCheckReply"):
        ask(provider)
