"""Provider-neutral contract of one synchronous LLM generation call.

The contract is the boundary later Research services and provider adapters
build against: a typed request and result, plain Python values that neither
require a provider SDK to construct nor leak one into the callers. A provider
is anything that satisfies the :class:`LLMProvider` protocol below.

A request may declare tools and continue after an earlier assistant tool call
with the server's tool results. Tool calls are untrusted data: the contract
keeps each call's raw argument string without parsing, validating or executing
it, and the adapter neither runs a tool nor chooses one.

A field the provider does not report is represented as ``None`` — unknown —
and never as a zero or an invented value, so a caller can tell "one token"
from "not told".

A failing provider call raises :class:`LLMProviderError` with one of six
stable categories. The message of the exception is fixed text per category:
raw upstream bodies, provider details and credentials stay in the adapter
that maps them, never in the exception a caller sees or logs.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class LLMUsage:
    """Token counts of one generation, each unknown when the provider omits it."""

    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class LLMToolDefinition:
    """A tool the provider may ask the caller to run.

    ``parameters`` is a JSON-compatible object schema, copied to plain JSON
    values at construction so a later mutation of the caller's dictionary
    cannot change the declaration. The contract never executes the tool.
    """

    name: str
    description: str
    parameters: dict[str, object]

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("tool name must be a non-empty string")
        if not isinstance(self.description, str):
            raise ValueError("tool description must be a string")
        if not isinstance(self.parameters, dict):
            raise ValueError("tool parameters must be a JSON object schema")
        try:
            encoded = json.dumps(self.parameters, allow_nan=False)
        except (TypeError, ValueError):
            raise ValueError("tool parameters must be JSON-serializable") from None
        object.__setattr__(self, "parameters", json.loads(encoded))


@dataclass(frozen=True, slots=True)
class LLMToolCall:
    """One model-selected call: identifier, name and raw argument string.

    The arguments stay an opaque, untrusted string — possibly not valid JSON —
    and are never parsed or validated here. A caller validates them against
    its own allowlist and schema before doing anything with them.
    """

    call_id: str
    name: str
    arguments: str

    def __post_init__(self) -> None:
        if not isinstance(self.call_id, str) or not self.call_id.strip():
            raise ValueError("call_id must be a non-empty string")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("tool call name must be a non-empty string")
        if not isinstance(self.arguments, str):
            raise ValueError("tool call arguments must be a raw string")


@dataclass(frozen=True, slots=True)
class LLMAssistantToolCalls:
    """A prior assistant turn: optional text and the calls it selected."""

    tool_calls: tuple[LLMToolCall, ...]
    content: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.content, str):
            raise ValueError("content must be a string")
        if not isinstance(self.tool_calls, tuple) or not self.tool_calls:
            raise ValueError("tool_calls must be a non-empty tuple")
        if not all(isinstance(call, LLMToolCall) for call in self.tool_calls):
            raise ValueError("tool_calls must contain LLMToolCall values")


@dataclass(frozen=True, slots=True)
class LLMToolResult:
    """The server's result for one earlier assistant tool call."""

    call_id: str
    content: str

    def __post_init__(self) -> None:
        if not isinstance(self.call_id, str) or not self.call_id.strip():
            raise ValueError("call_id must be a non-empty string")
        if not isinstance(self.content, str):
            raise ValueError("tool result content must be a string")


LLMContinuationEntry = LLMAssistantToolCalls | LLMToolResult


@dataclass(frozen=True, slots=True)
class LLMRequest:
    """A provider-neutral generation request.

    The output limit is rejected at construction, so an invalid request can
    never reach a provider: the check happens before any call is attempted.
    Tools and a continuation are optional; leaving both out keeps the
    text-only call shape unchanged.
    """

    system_prompt: str
    user_prompt: str
    model: str
    max_output_tokens: int
    temperature: float | None = None
    tools: tuple[LLMToolDefinition, ...] = ()
    continuation: tuple[LLMContinuationEntry, ...] = ()
    response_format: str | None = None

    def __post_init__(self) -> None:
        """Reject a request that cannot be sent safely or consistently."""
        if self.max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be a positive integer")
        if self.response_format not in (None, "json_object"):
            raise ValueError("response_format must be json_object or None")
        _validate_tools(self.tools)
        _validate_continuation(self.continuation)


@dataclass(frozen=True, slots=True)
class LLMResult:
    """A provider-neutral generation result.

    ``duration_ms`` is always present because the adapter measures it even
    when the upstream response does not report a duration; the remaining
    metadata is unknown — ``None`` — whenever the provider omits it.

    A successful result carries usable text or at least one well-formed tool
    call, or both. A tool-only result uses the empty string for its text.
    """

    content: str
    provider: str
    duration_ms: int
    actual_model: str | None = None
    usage: LLMUsage | None = None
    finish_reason: str | None = None
    tool_calls: tuple[LLMToolCall, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.content, str):
            raise ValueError("content must be a string")
        if not isinstance(self.tool_calls, tuple) or not all(
            isinstance(call, LLMToolCall) for call in self.tool_calls
        ):
            raise ValueError("tool_calls must be a tuple of LLMToolCall")
        if not self.content.strip() and not self.tool_calls:
            raise ValueError("a result needs usable text or at least one tool call")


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

    Two configurations exist and are mutually exclusive: a single result or a
    single failure category that repeats on every call, and a scripted
    sequence of outcomes — each a typed result or a safe failure category —
    consumed one per call. Once a script is exhausted the fake fails with the
    fixed unavailable category instead of inventing a result. Every received
    request is recorded in order.

    The fake performs no network I/O and picks no provider or model on its
    own: it answers exactly what it was configured with.
    """

    def __init__(
        self,
        result: LLMResult | None = None,
        failure: LLMErrorCategory | None = None,
        outcomes: Sequence[LLMResult | LLMErrorCategory] | None = None,
    ) -> None:
        single = (result, failure)
        if sum(value is not None for value in single) > 1 or (
            outcomes is not None and any(value is not None for value in single)
        ):
            raise ValueError(
                "configure exactly one of result or failure, or a sequence of outcomes"
            )
        if outcomes is None and all(value is None for value in single):
            raise ValueError(
                "configure exactly one of result or failure, or a sequence of outcomes"
            )
        if outcomes is not None:
            if isinstance(outcomes, (str, bytes)) or not isinstance(outcomes, Sequence):
                raise ValueError("outcomes must be a sequence of results or failure categories")
            if len(outcomes) == 0:
                raise ValueError("outcomes must contain at least one outcome")
            if not all(
                isinstance(outcome, (LLMResult, LLMErrorCategory)) for outcome in outcomes
            ):
                raise ValueError("each outcome must be an LLMResult or a LLMErrorCategory")

        self._result = result
        self._failure = failure
        self._outcomes: list[LLMResult | LLMErrorCategory] | None = (
            list(outcomes) if outcomes is not None else None
        )
        self.requests: list[LLMRequest] = []

    def generate(self, request: LLMRequest) -> LLMResult:
        """Return the configured result, or raise the configured failure."""
        self.requests.append(request)
        if self._outcomes is not None:
            if not self._outcomes:
                raise LLMProviderError(LLMErrorCategory.UNAVAILABLE)
            outcome = self._outcomes.pop(0)
            if isinstance(outcome, LLMErrorCategory):
                raise LLMProviderError(outcome)
            return outcome
        if self._failure is not None:
            raise LLMProviderError(self._failure)
        return self._result


def _validate_tools(tools: object) -> None:
    if not isinstance(tools, tuple):
        raise ValueError("tools must be a tuple of LLMToolDefinition")
    names: set[str] = set()
    for tool in tools:
        if not isinstance(tool, LLMToolDefinition):
            raise ValueError("tools must contain LLMToolDefinition values")
        if tool.name in names:
            raise ValueError("tool names must be unique")
        names.add(tool.name)


def _validate_continuation(continuation: object) -> None:
    if not isinstance(continuation, tuple):
        raise ValueError("continuation must be a tuple of assistant and tool-result messages")

    seen_call_ids: set[str] = set()
    pending: list[str] = []
    for entry in continuation:
        if isinstance(entry, LLMAssistantToolCalls):
            if pending:
                raise ValueError("every assistant tool call needs a tool result")
            call_ids = [call.call_id for call in entry.tool_calls]
            if len(set(call_ids)) != len(call_ids):
                raise ValueError("call IDs inside an assistant message must be unique")
            if seen_call_ids.intersection(call_ids):
                raise ValueError("call IDs must be unique across the continuation")
            seen_call_ids.update(call_ids)
            pending = list(call_ids)
        elif isinstance(entry, LLMToolResult):
            if not pending:
                if entry.call_id in seen_call_ids:
                    raise ValueError("a tool call has more than one result")
                raise ValueError("a tool result has no preceding assistant call")
            if entry.call_id not in pending:
                if entry.call_id in seen_call_ids:
                    raise ValueError("a tool call has more than one result")
                raise ValueError("a tool result has no preceding assistant call")
            pending.remove(entry.call_id)
        else:
            raise ValueError(
                "continuation entries must be LLMAssistantToolCalls or LLMToolResult"
            )

    if pending:
        raise ValueError("every assistant tool call needs a tool result")
