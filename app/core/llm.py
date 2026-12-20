"""Provider-neutral contract of one synchronous LLM generation call.

The contract is the boundary later Research services and provider adapters
build against: a typed request and result, plain Python values that neither
require a provider SDK to construct nor leak one into the callers. A provider
is anything that satisfies the :class:`LLMProvider` protocol below.

A field the provider does not report is represented as ``None`` — unknown —
and never as a zero or an invented value, so a caller can tell "one token"
from "not told".

A failing provider call raises :class:`LLMProviderError` with one of six
stable categories. The message of the exception is fixed text per category:
raw upstream bodies, provider details and credentials stay in the adapter
that maps them, never in the exception a caller sees or logs.
"""

from dataclasses import dataclass
from enum import Enum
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


class LLMErrorCategory(Enum):
    """The stable categories a provider failure is normalized into."""

    AUTHENTICATION = "authentication"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"
    INVALID_REQUEST = "invalid_request"
    INVALID_RESPONSE = "invalid_response"
    UNAVAILABLE = "unavailable"


_ERROR_MESSAGES: dict[LLMErrorCategory, str] = {
    LLMErrorCategory.AUTHENTICATION: "The LLM provider rejected the configured credentials",
    LLMErrorCategory.RATE_LIMITED: "The LLM provider refused the call because of rate limiting",
    LLMErrorCategory.TIMEOUT: "The LLM provider did not answer in time",
    LLMErrorCategory.INVALID_REQUEST: "The LLM provider rejected the request as invalid",
    LLMErrorCategory.INVALID_RESPONSE: "The LLM provider returned a response that cannot be used",
    LLMErrorCategory.UNAVAILABLE: "The LLM provider is unavailable",
}


class LLMProviderError(Exception):
    """The safe, categorized failure of one provider call.

    The exception carries the category and its fixed message only. An adapter
    that maps a provider-specific failure constructs it with a category and
    never passes a raw body, a header or a credential into it, so the text a
    caller logs is safe by construction.
    """

    category: LLMErrorCategory

    def __init__(self, category: LLMErrorCategory) -> None:
        self.category = category
        super().__init__(_ERROR_MESSAGES[category])


class FakeLLMProvider:
    """A deterministic offline provider for tests and local composition.

    Exactly one outcome is configured — a result to return or a failure
    category to raise — and every received request is recorded in order, so
    a test can assert what a service sent. The fake performs no network I/O
    and picks no provider or model on its own: it answers exactly what it
    was configured with, every call.
    """

    def __init__(
        self,
        result: LLMResult | None = None,
        failure: LLMErrorCategory | None = None,
    ) -> None:
        if (result is None) == (failure is None):
            raise ValueError("configure exactly one of result or failure")
        self._result = result
        self._failure = failure
        self.requests: list[LLMRequest] = []

    def generate(self, request: LLMRequest) -> LLMResult:
        """Return the configured result, or raise the configured failure."""
        self.requests.append(request)
        if self._failure is not None:
            raise LLMProviderError(self._failure)
        return self._result
