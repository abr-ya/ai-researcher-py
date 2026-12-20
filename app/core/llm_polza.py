"""The first real LLM provider: the polza.ai gateway through the OpenAI SDK.

This module is the only place the provider SDK is imported. It accepts the
provider-neutral :class:`LLMRequest` and returns the provider-neutral
:class:`LLMResult`; SDK exceptions, upstream bodies and the API key stay here and
are never attached to the failure a caller receives.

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
    LLMErrorCategory,
    LLMProviderError,
    LLMRequest,
    LLMResult,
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
    """Synchronous text generation through the polza.ai gateway."""

    def __init__(self, client: OpenAI, provider: str = PROVIDER_NAME) -> None:
        self._client = client
        self._provider = provider

    def generate(self, request: LLMRequest) -> LLMResult:
        """Generate one completion, mapping every provider failure to a safe category."""
        arguments: dict[str, object] = {
            "model": request.model,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
            "max_tokens": request.max_output_tokens,
        }
        if request.temperature is not None:
            arguments["temperature"] = request.temperature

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


def _normalize_completion(
    completion: object,
    provider: str,
    duration_ms: int,
) -> LLMResult:
    """Turn the SDK completion into the provider-neutral result.

    The first choice with usable text is taken; a response without one is an invalid
    response. Metadata the provider did not report stays unknown: ``None``, never a
    fabricated model name or a zero count.
    """
    choices = getattr(completion, "choices", None)
    if not isinstance(choices, (list, tuple)):
        raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)

    for choice in choices:
        content = _usable_content(choice)
        if content is None:
            continue
        return LLMResult(
            content=content,
            provider=provider,
            duration_ms=duration_ms,
            actual_model=_text_or_none(getattr(completion, "model", None)),
            usage=_usage_or_none(getattr(completion, "usage", None)),
            finish_reason=_text_or_none(getattr(choice, "finish_reason", None)),
        )

    raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)


def _usable_content(choice: object) -> str | None:
    message = getattr(choice, "message", None)
    content = getattr(message, "content", None)
    if isinstance(content, str) and content.strip():
        return content
    return None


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
