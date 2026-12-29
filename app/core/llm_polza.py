"""The first real LLM provider: the polza.ai gateway through the OpenAI SDK.

This module is the only place the provider SDK is imported. It accepts the
provider-neutral :class:`LLMRequest` and returns the provider-neutral
:class:`LLMResult`; SDK exceptions, upstream bodies and the API key stay here and
are never attached to the failure a caller receives.

A request may declare tools and continue after an earlier assistant tool call
with the server's tool results; the adapter only transports them. It never runs
a tool, validates tool arguments or chooses a tool, and the raw argument string
of a selected call is preserved untouched.

A generation call is made exactly once: the SDK retries are disabled because an
interrupted request may already be billable, and the client carries the finite
deadline of the settings.
"""

from __future__ import annotations

import json
import time
from types import TracebackType
from typing import TYPE_CHECKING

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
    UnprocessableEntityError,
)

from app.core.config import Settings
from app.core.llm import (
    LLMAssistantToolCalls,
    LLMContinuationEntry,
    LLMErrorCategory,
    LLMProviderError,
    LLMRequest,
    LLMResult,
    LLMToolCall,
    LLMToolDefinition,
    LLMToolResult,
    LLMUsage,
)

if TYPE_CHECKING:
    import httpx2

PROVIDER_NAME = "polza"

# Exceptions the SDK raises while decoding a successful HTTP response that is not a usable
# completion. They are response failures, not transport failures, and map to the
# invalid-response category instead of the generic fallback.
_RESPONSE_DECODING_ERRORS = (
    json.JSONDecodeError,
    UnicodeDecodeError,
    AttributeError,
    TypeError,
    KeyError,
    IndexError,
)


class PolzaLLMProvider:
    """Synchronous generation through the polza.ai gateway."""

    def __init__(self, client: OpenAI, provider: str = PROVIDER_NAME) -> None:
        self._client = client
        self._provider = provider

    def generate(self, request: LLMRequest) -> LLMResult:
        """Generate one completion, mapping every provider failure to a safe category."""
        messages: list[dict[str, object]] = [
            {"role": "system", "content": request.system_prompt},
            {"role": "user", "content": request.user_prompt},
        ]
        messages.extend(_serialize_continuation(request.continuation))
        arguments: dict[str, object] = {
            "model": request.model,
            "messages": messages,
            "max_tokens": request.max_output_tokens,
        }
        if request.temperature is not None:
            arguments["temperature"] = request.temperature
        if request.tools:
            arguments["tools"] = _serialize_tools(request.tools)
        if request.response_format == "json_object":
            arguments["response_format"] = {"type": "json_object"}

        started = time.perf_counter()
        try:
            completion = self._client.chat.completions.create(**arguments)
        except (AuthenticationError, PermissionDeniedError):
            raise LLMProviderError(LLMErrorCategory.AUTHENTICATION) from None
        except RateLimitError:
            raise LLMProviderError(LLMErrorCategory.RATE_LIMITED) from None
        except (BadRequestError, UnprocessableEntityError):
            raise LLMProviderError(LLMErrorCategory.INVALID_REQUEST) from None
        except APITimeoutError:
            raise LLMProviderError(LLMErrorCategory.TIMEOUT) from None
        except APIConnectionError:
            raise LLMProviderError(LLMErrorCategory.UNAVAILABLE) from None
        except APIStatusError:
            raise LLMProviderError(LLMErrorCategory.UNAVAILABLE) from None
        except _RESPONSE_DECODING_ERRORS:
            raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE) from None
        except Exception:
            raise LLMProviderError(LLMErrorCategory.UNAVAILABLE) from None
        duration_ms = int(round((time.perf_counter() - started) * 1000))

        return _normalize_completion(completion, self._provider, duration_ms)

    def close(self) -> None:
        """Close the underlying network client without requiring a call."""
        self._client.close()

    def __enter__(self) -> PolzaLLMProvider:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


def create_llm_provider(
    settings: Settings,
    *,
    http_client: httpx2.Client | None = None,
) -> PolzaLLMProvider:
    """Build the configured provider, refusing before any client exists when disabled.

    ``http_client`` is the test seam: production lets the SDK create its own client,
    while tests pass one backed by a mocked transport.
    """
    if not settings.llm_enabled:
        raise LLMProviderError(LLMErrorCategory.UNAVAILABLE)
    client = OpenAI(
        api_key=settings.llm_api_key.get_secret_value(),
        base_url=settings.llm_base_url,
        timeout=settings.llm_timeout_seconds,
        max_retries=0,
        http_client=http_client,
    )
    return PolzaLLMProvider(client=client, provider=settings.llm_provider)


def _serialize_tools(
    tools: tuple[LLMToolDefinition, ...],
) -> list[dict[str, object]]:
    """Translate tool declarations to the wire shape without running anything."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }
        for tool in tools
    ]


def _serialize_continuation(
    continuation: tuple[LLMContinuationEntry, ...],
) -> list[dict[str, object]]:
    """Translate continuation entries in order: an assistant turn, then its results."""
    messages: list[dict[str, object]] = []
    for entry in continuation:
        if isinstance(entry, LLMAssistantToolCalls):
            messages.append(
                {
                    "role": "assistant",
                    "content": entry.content if entry.content else None,
                    "tool_calls": [
                        {
                            "id": call.call_id,
                            "type": "function",
                            "function": {
                                "name": call.name,
                                "arguments": call.arguments,
                            },
                        }
                        for call in entry.tool_calls
                    ],
                }
            )
        elif isinstance(entry, LLMToolResult):
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": entry.call_id,
                    "content": entry.content,
                }
            )
    return messages


def _normalize_completion(
    completion: object,
    provider: str,
    duration_ms: int,
) -> LLMResult:
    """Turn the SDK completion into the provider-neutral result.

    The first usable choice is taken: usable text, well-formed selected tool
    calls, or both. A choice carrying malformed tool-call fields is an invalid
    response rather than a choice to skip; a choice with neither text nor calls
    is skipped. Metadata the provider did not report stays unknown: ``None``,
    never a fabricated model name or a zero count.
    """
    choices = getattr(completion, "choices", None)
    if not isinstance(choices, (list, tuple)):
        raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)

    for choice in choices:
        message = getattr(choice, "message", None)
        content = _usable_content(message)
        tool_calls = _tool_calls(message)
        if content or tool_calls:
            return LLMResult(
                content=content,
                provider=provider,
                duration_ms=duration_ms,
                actual_model=_text_or_none(getattr(completion, "model", None)),
                usage=_usage_or_none(getattr(completion, "usage", None)),
                finish_reason=_text_or_none(getattr(choice, "finish_reason", None)),
                tool_calls=tool_calls,
            )

    raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)


def _usable_content(message: object) -> str:
    content = getattr(message, "content", None)
    if isinstance(content, str) and content.strip():
        return content
    return ""


def _tool_calls(message: object) -> tuple[LLMToolCall, ...]:
    """Normalize selected calls, rejecting a malformed call instead of skipping it."""
    raw_calls = getattr(message, "tool_calls", None)
    if raw_calls is None:
        return ()
    if not isinstance(raw_calls, (list, tuple)):
        raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)

    calls: list[LLMToolCall] = []
    for raw_call in raw_calls:
        call_id = getattr(raw_call, "id", None)
        function = getattr(raw_call, "function", None)
        name = getattr(function, "name", None)
        arguments = getattr(function, "arguments", None)
        if not isinstance(call_id, str) or not call_id.strip():
            raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)
        if not isinstance(name, str) or not name.strip():
            raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)
        if not isinstance(arguments, str):
            raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)
        calls.append(LLMToolCall(call_id=call_id, name=name, arguments=arguments))
    return tuple(calls)


def _text_or_none(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value
    return None


def _usage_or_none(usage: object) -> LLMUsage | None:
    if usage is None:
        return None
    return LLMUsage(
        input_tokens=_token_count(getattr(usage, "prompt_tokens", None)),
        output_tokens=_token_count(getattr(usage, "completion_tokens", None)),
    )


def _token_count(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value
