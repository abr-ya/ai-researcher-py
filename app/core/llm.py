"""Provider-neutral contract of one synchronous LLM generation call.

The contract is the boundary later Research services and provider adapters
build against: a typed request and result, plain Python values that neither
require a provider SDK to construct nor leak one into the callers. A provider
is anything that satisfies the :class:`LLMProvider` protocol below.

A field the provider does not report is represented as ``None`` — unknown —
and never as a zero or an invented value, so a caller can tell "one token"
from "not told".
"""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class LLMUsage:
    """Token counts of one generation, each unknown when the provider omits it."""

    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class LLMRequest:
    """A provider-neutral generation request.

    The output limit is rejected at construction, so an invalid request can
    never reach a provider: the check happens before any call is attempted.
    """

    system_prompt: str
    user_prompt: str
    model: str
    max_output_tokens: int
    temperature: float | None = None

    def __post_init__(self) -> None:
        """Reject a request whose output limit cannot produce any token."""
        if self.max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be a positive integer")


@dataclass(frozen=True, slots=True)
class LLMResult:
    """A provider-neutral generation result.

    ``duration_ms`` is always present because the adapter measures it even
    when the upstream response does not report a duration; the remaining
    metadata is unknown — ``None`` — whenever the provider omits it.
    """

    content: str
    provider: str
    duration_ms: int
    actual_model: str | None = None
    usage: LLMUsage | None = None
    finish_reason: str | None = None


@runtime_checkable
class LLMProvider(Protocol):
    """A synchronous provider of single-shot generation calls."""

    def generate(self, request: LLMRequest) -> LLMResult:
        """Generate one completion for the request."""
        ...
