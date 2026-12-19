"""A provider that returns recorded replies: no API key, no cost, same answer every time. The default."""

from collections.abc import Sequence

from pydantic import BaseModel, ValidationError

from vb.llm.provider import Image, LLMError, ProviderResult, T


class FakeProvider:
    def __init__(self, replies: dict[type[BaseModel], str | list[str]]) -> None:
        # Recorded replies, keyed by the output schema: "when asked for a HealthCheckReply, answer this JSON".
        # One string: the same reply every time. A list: a script, one reply per call, in order.
        self.replies = {schema: reply if isinstance(reply, str) else list(reply) for schema, reply in replies.items()}
        self.calls: list[tuple[str, str]] = []  # (system, user) of every call, so tests can check what was sent
        self.images: list[list[str]] = []  # the labels of the images each call was shown (F21)

    def complete(
        self, system: str, user: str, schema: type[T], model: str, max_tokens: int, images: Sequence[Image] = ()
    ) -> ProviderResult[T]:
        self.calls.append((system, user))
        self.images.append([image.label for image in images])
        recorded = self.replies.get(schema)
        if recorded is None:
            raise LLMError(f"no recorded reply for {schema.__name__}")
        if isinstance(recorded, list):
            if not recorded:
                raise LLMError(f"no more recorded replies for {schema.__name__}")
            reply = recorded.pop(0)
        else:
            reply = recorded
        try:
            parsed = schema.model_validate_json(reply)
        except ValidationError as e:
            raise LLMError(f"reply does not match {schema.__name__}: {e.error_count()} error(s)") from e
        return ProviderResult(parsed=parsed, input_tokens=_estimate(system + user), output_tokens=_estimate(reply))


def _estimate(text: str) -> int:
    return max(1, len(text) // 4)  # rough: about 4 characters per token
