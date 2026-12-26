"""The language-model provider interface. Every provider (fake, Anthropic, any future one) must fit this."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Any failure to get a valid answer: network, refusal, cut-off reply, or output that doesn't match the schema."""


@dataclass(frozen=True)
class Image:
    """A picture for the model to look at (F21), shown right after its label so the prompt can refer to it."""

    label: str  # e.g. "Screenshot S1 (at 1:05)"
    media_type: str  # image/png | image/jpeg | image/webp
    data: bytes


@dataclass(frozen=True)
class ProviderResult(Generic[T]):
    parsed: T  # the answer, already validated against the schema
    input_tokens: int
    output_tokens: int


class LLMProvider(Protocol):
    def complete(
        self, system: str, user: str, schema: type[T], model: str, max_tokens: int, images: Sequence[Image] = ()
    ) -> ProviderResult[T]:
        """Ask the model and return an answer that matches `schema`, or raise LLMError. Images come before the
        user message, each after its label."""
        ...
