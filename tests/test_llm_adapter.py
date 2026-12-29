"""Tests of the real provider adapter through a mocked HTTP transport.

No test reaches the provider. The OpenAI SDK runs for real — it serializes the request and
parses the answer — while ``httpx2.MockTransport`` supplies the HTTP response, so the
request body, the error mapping and the single-attempt rule are verified against the SDK
that production uses.
"""

import json

import httpx2
import pytest

from app.core.config import Settings
from app.core.llm import (
    LLMAssistantToolCalls,
    LLMErrorCategory,
    LLMProvider,
    LLMProviderError,
    LLMRequest,
    LLMResult,
    LLMToolCall,
    LLMToolDefinition,
    LLMToolResult,
    LLMUsage,
)
from app.core.llm_polza import PolzaLLMProvider, create_llm_provider

GATEWAY = "https://gateway.test/v1"
SETTINGS_MODEL = "deepseek/settings-default"
PROVIDER_KEY = "test-key-not-a-secret"
UPSTREAM_SECRET = "upstream-body-secret-should-not-leak"
REQUEST = LLMRequest(
    system_prompt="You are precise.",
    user_prompt="What is the capital of France?",
    model="deepseek/deepseek-v4.1-flash-1214",
    max_output_tokens=64,
    temperature=0.2,
)
SAFE_MESSAGES = {
    LLMErrorCategory.AUTHENTICATION: "The LLM provider rejected the configured credentials",
    LLMErrorCategory.RATE_LIMITED: "The LLM provider refused the call because of rate limiting",
    LLMErrorCategory.TIMEOUT: "The LLM provider did not answer in time",
    LLMErrorCategory.INVALID_REQUEST: "The LLM provider rejected the request as invalid",
    LLMErrorCategory.INVALID_RESPONSE: (
        "The LLM provider returned a response that cannot be used"
    ),
    LLMErrorCategory.UNAVAILABLE: "The LLM provider is unavailable",
}


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "llm_enabled": True,
        "llm_provider": "polza",
        "llm_base_url": GATEWAY,
        "llm_api_key": PROVIDER_KEY,
        "llm_model": SETTINGS_MODEL,
        "llm_timeout_seconds": 12.5,
        "llm_max_output_tokens": 2000,
        "llm_temperature": 0.5,
    }
    values.update(overrides)
    return Settings(**values)


def _success_body() -> dict:
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1,
        "model": "deepseek/deepseek-v4.1-flash-1214-2026-12-14",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Paris"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }


def _provider(handler, settings: Settings | None = None):
    calls: list[httpx2.Request] = []

    def respond(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return handler(request)

    http_client = httpx2.Client(transport=httpx2.MockTransport(respond))
    provider = create_llm_provider(settings or _settings(), http_client=http_client)
    return provider, calls, http_client


def _json_response(body: dict, status: int = 200) -> httpx2.Response:
    return httpx2.Response(status, json=body)


def _error_body() -> dict:
    return {"error": {"message": UPSTREAM_SECRET, "code": "UPSTREAM_CODE"}}


def test_a_text_completion_is_returned_with_its_reported_metadata():
    provider, calls, http_client = _provider(lambda request: _json_response(_success_body()))

    result = provider.generate(REQUEST)
    provider.close()

    assert isinstance(result, LLMResult)
    assert result.content == "Paris"
    assert result.provider == "polza"
    assert result.actual_model == "deepseek/deepseek-v4.1-flash-1214-2026-12-14"
    assert result.usage == LLMUsage(input_tokens=12, output_tokens=3)
    assert result.finish_reason == "stop"
    assert result.duration_ms >= 0
    assert len(calls) == 1
    assert http_client.is_closed


def test_the_request_keeps_the_callers_model_and_messages():
    provider, calls, _ = _provider(lambda request: _json_response(_success_body()))

    provider.generate(REQUEST)
    provider.close()

    request = calls[0]
    assert request.method == "POST"
    assert str(request.url) == f"{GATEWAY}/chat/completions"
    assert request.headers["authorization"] == f"Bearer {PROVIDER_KEY}"
    body = json.loads(request.content)
    assert body["model"] == REQUEST.model
    assert body["model"] != SETTINGS_MODEL
    assert body["messages"] == [
        {"role": "system", "content": "You are precise."},
        {"role": "user", "content": "What is the capital of France?"},
    ]
    assert body["max_tokens"] == 64
    assert body["temperature"] == 0.2
    assert "response_format" not in body


def test_temperature_is_omitted_when_the_request_does_not_set_it():
    request = LLMRequest(
        system_prompt="s", user_prompt="u", model="m", max_output_tokens=10
    )
    provider, calls, _ = _provider(lambda request: _json_response(_success_body()))

    provider.generate(request)
    provider.close()

    body = json.loads(calls[0].content)
    assert "temperature" not in body


def test_json_object_format_is_sent_only_when_requested_on_a_continuation():
    provider, calls, _ = _provider(lambda request: _json_response(_success_body()))

    provider.generate(_tool_request(response_format="json_object"))
    provider.close()

    body = json.loads(calls[0].content)
    assert body["response_format"] == {"type": "json_object"}
    assert body["messages"][2]["role"] == "assistant"
    assert body["messages"][3]["role"] == "tool"


def test_missing_metadata_stays_unknown():
    body = {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "Paris"}}],
    }
    provider, _, _ = _provider(lambda request: _json_response(body))

    result = provider.generate(REQUEST)
    provider.close()

    assert result.content == "Paris"
    assert result.actual_model is None
    assert result.finish_reason is None
    assert result.usage is None


def test_a_partially_reported_usage_keeps_the_missing_count_unknown():
    body = _success_body()
    body["usage"] = {"prompt_tokens": 12, "completion_tokens": None, "total_tokens": 12}
    provider, _, _ = _provider(lambda request: _json_response(body))

    result = provider.generate(REQUEST)
    provider.close()

    assert result.usage == LLMUsage(input_tokens=12, output_tokens=None)


def test_the_first_usable_choice_is_taken():
    body = _success_body()
    body["choices"] = [
        {"index": 0, "message": {"role": "assistant", "content": None}, "finish_reason": "x"},
        {"index": 1, "message": {"role": "assistant", "content": "Lyon"}, "finish_reason": "stop"},
    ]
    provider, _, _ = _provider(lambda request: _json_response(body))

    result = provider.generate(REQUEST)
    provider.close()

    assert result.content == "Lyon"
    assert result.finish_reason == "stop"


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="no-choices"),
        pytest.param({"choices": []}, id="empty-choices"),
        pytest.param({"choices": "nope"}, id="choices-not-a-list"),
        pytest.param(
            {"choices": [{"message": {"role": "assistant", "content": None}}]},
            id="content-null",
        ),
        pytest.param(
            {"choices": [{"message": {"role": "assistant"}}]}, id="content-missing"
        ),
        pytest.param(
            {"choices": [{"message": {"role": "assistant", "content": "   "}}]},
            id="content-blank",
        ),
        pytest.param(
            {"choices": [{"message": {"role": "assistant", "content": 42}}]},
            id="content-not-a-string",
        ),
        pytest.param([], id="response-not-an-object"),
    ],
)
def test_an_unusable_successful_response_is_an_invalid_response(body):
    provider, calls, _ = _provider(lambda request: _json_response(body))

    with pytest.raises(LLMProviderError) as error:
        provider.generate(REQUEST)
    provider.close()

    assert error.value.category is LLMErrorCategory.INVALID_RESPONSE
    assert str(error.value) == SAFE_MESSAGES[LLMErrorCategory.INVALID_RESPONSE]
    assert len(calls) == 1


def test_a_malformed_json_body_is_an_invalid_response():
    provider, calls, _ = _provider(
        lambda request: httpx2.Response(
            200,
            content=b"{not json",
            headers={"content-type": "application/json"},
        )
    )

    with pytest.raises(LLMProviderError) as error:
        provider.generate(REQUEST)
    provider.close()

    assert error.value.category is LLMErrorCategory.INVALID_RESPONSE
    assert str(error.value) == SAFE_MESSAGES[LLMErrorCategory.INVALID_RESPONSE]
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("status", "category"),
    [
        pytest.param(401, LLMErrorCategory.AUTHENTICATION, id="unauthorized"),
        pytest.param(403, LLMErrorCategory.AUTHENTICATION, id="forbidden"),
        pytest.param(400, LLMErrorCategory.INVALID_REQUEST, id="bad-request"),
        pytest.param(422, LLMErrorCategory.INVALID_REQUEST, id="unprocessable"),
        pytest.param(429, LLMErrorCategory.RATE_LIMITED, id="rate-limited"),
        pytest.param(500, LLMErrorCategory.UNAVAILABLE, id="server-error"),
        pytest.param(503, LLMErrorCategory.UNAVAILABLE, id="unavailable"),
    ],
)
def test_upstream_status_errors_map_to_safe_categories(status, category):
    provider, calls, _ = _provider(
        lambda request: _json_response(_error_body(), status=status)
    )

    with pytest.raises(LLMProviderError) as error:
        provider.generate(REQUEST)
    provider.close()

    assert error.value.category is category
    assert str(error.value) == SAFE_MESSAGES[category]
    assert UPSTREAM_SECRET not in str(error.value)
    assert PROVIDER_KEY not in str(error.value)
    assert error.value.__cause__ is None
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("raised", "category"),
    [
        pytest.param(
            httpx2.ReadTimeout("upstream took too long"), LLMErrorCategory.TIMEOUT, id="timeout"
        ),
        pytest.param(
            httpx2.ConnectError("connection refused"), LLMErrorCategory.UNAVAILABLE, id="connect"
        ),
        pytest.param(
            RuntimeError(UPSTREAM_SECRET), LLMErrorCategory.UNAVAILABLE, id="unexpected"
        ),
    ],
)
def test_transport_failures_map_to_safe_categories(raised, category):
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise raised

    provider, calls, _ = _provider(handler)

    with pytest.raises(LLMProviderError) as error:
        provider.generate(REQUEST)
    provider.close()

    assert error.value.category is category
    assert str(error.value) == SAFE_MESSAGES[category]
    assert UPSTREAM_SECRET not in str(error.value)
    assert error.value.__cause__ is None
    assert len(calls) == 1


def test_a_retryable_failure_is_attempted_only_once():
    provider, calls, _ = _provider(
        lambda request: _json_response(_error_body(), status=503)
    )

    with pytest.raises(LLMProviderError):
        provider.generate(REQUEST)
    provider.close()

    assert len(calls) == 1


def test_a_disabled_provider_is_refused_before_a_client_is_built(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("the client must not be constructed while LLM is disabled")

    monkeypatch.setattr("app.core.llm_polza.OpenAI", boom)

    with pytest.raises(LLMProviderError) as error:
        create_llm_provider(Settings())

    assert error.value.category is LLMErrorCategory.UNAVAILABLE
    assert str(error.value) == SAFE_MESSAGES[LLMErrorCategory.UNAVAILABLE]


def test_a_disabled_provider_is_refused_even_with_a_configured_key(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("the client must not be constructed while LLM is disabled")

    monkeypatch.setattr("app.core.llm_polza.OpenAI", boom)
    settings = _settings(llm_enabled=False)

    with pytest.raises(LLMProviderError) as error:
        create_llm_provider(settings)

    assert error.value.category is LLMErrorCategory.UNAVAILABLE


def test_the_factory_uses_the_configured_client_options(monkeypatch):
    captured: dict[str, object] = {}

    class RecordingOpenAI:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr("app.core.llm_polza.OpenAI", RecordingOpenAI)
    settings = _settings(llm_timeout_seconds=12.5)

    provider = create_llm_provider(settings)

    assert isinstance(provider, PolzaLLMProvider)
    assert captured["api_key"] == PROVIDER_KEY
    assert captured["base_url"] == GATEWAY
    assert captured["timeout"] == 12.5
    assert captured["max_retries"] == 0


def test_closing_the_provider_closes_the_client_without_a_call():
    provider, calls, http_client = _provider(
        lambda request: _json_response(_success_body())
    )

    assert not http_client.is_closed
    provider.close()

    assert http_client.is_closed
    assert calls == []


def test_the_provider_is_a_context_manager_and_satisfies_the_contract():
    transport = httpx2.MockTransport(lambda request: _json_response(_success_body()))
    http_client = httpx2.Client(transport=transport)
    provider = create_llm_provider(_settings(), http_client=http_client)

    assert isinstance(provider, LLMProvider)
    with provider as entered:
        assert entered is provider
    assert http_client.is_closed


TOOL = LLMToolDefinition(
    name="search_movie",
    description="Find movies by title.",
    parameters={
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
)
OTHER_TOOL = LLMToolDefinition(
    name="movie_details",
    description="Read the details of one movie.",
    parameters={
        "type": "object",
        "properties": {"movie_id": {"type": "integer"}},
        "required": ["movie_id"],
    },
)
CALL_ONE = LLMToolCall(call_id="call_1", name="search_movie", arguments='{"query":"Alien"}')
CALL_TWO = LLMToolCall(
    call_id="call_2",
    name="search_movie",
    arguments='{"query":"Prometheus"',
)


def _tool_call_body(*tool_calls: LLMToolCall, content: str = "") -> dict:
    return {
        "id": "chatcmpl-tool",
        "object": "chat.completion",
        "created": 1,
        "model": "deepseek/deepseek-v4.1-flash-1214",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": content or None,
                    "tool_calls": [
                        {
                            "id": call.call_id,
                            "type": "function",
                            "function": {"name": call.name, "arguments": call.arguments},
                        }
                        for call in tool_calls
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ],
        "usage": {"prompt_tokens": 30, "completion_tokens": 8, "total_tokens": 38},
    }


def _tool_request(**overrides: object) -> LLMRequest:
    values: dict[str, object] = {
        "system_prompt": REQUEST.system_prompt,
        "user_prompt": REQUEST.user_prompt,
        "model": REQUEST.model,
        "max_output_tokens": REQUEST.max_output_tokens,
        "temperature": REQUEST.temperature,
        "tools": (TOOL, OTHER_TOOL),
        "continuation": (
            LLMAssistantToolCalls(tool_calls=(CALL_ONE,), content="Let me look it up."),
            LLMToolResult(call_id="call_1", content='{"results": []}'),
        ),
    }
    values.update(overrides)
    return LLMRequest(**values)


def test_a_text_only_request_still_carries_no_tools_or_continuation():
    provider, calls, _ = _provider(lambda request: _json_response(_success_body()))

    provider.generate(REQUEST)
    provider.close()

    body = json.loads(calls[0].content)
    assert "tools" not in body
    assert body["messages"] == [
        {"role": "system", "content": "You are precise."},
        {"role": "user", "content": "What is the capital of France?"},
    ]


def test_tool_declarations_are_serialized_in_order():
    request = LLMRequest(
        system_prompt="You are precise.",
        user_prompt="Find Alien.",
        model=REQUEST.model,
        max_output_tokens=64,
        tools=(TOOL, OTHER_TOOL),
    )
    provider, calls, _ = _provider(lambda request: _json_response(_success_body()))

    provider.generate(request)
    provider.close()

    body = json.loads(calls[0].content)
    assert body["model"] == REQUEST.model
    assert body["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "search_movie",
                "description": "Find movies by title.",
                "parameters": TOOL.parameters,
            },
        },
        {
            "type": "function",
            "function": {
                "name": "movie_details",
                "description": "Read the details of one movie.",
                "parameters": OTHER_TOOL.parameters,
            },
        },
    ]


def test_a_continuation_is_serialized_in_order_with_its_call_ids():
    continuation = (
        LLMAssistantToolCalls(
            tool_calls=(CALL_ONE, CALL_TWO), content="Let me look those up."
        ),
        LLMToolResult(call_id="call_1", content='{"results": []}'),
        LLMToolResult(call_id="call_2", content='{"error": "not found"}'),
    )
    request = _tool_request(continuation=continuation)
    provider, calls, _ = _provider(lambda request: _json_response(_success_body()))

    provider.generate(request)
    provider.close()

    body = json.loads(calls[0].content)
    assert body["messages"][2:] == [
        {
            "role": "assistant",
            "content": "Let me look those up.",
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "search_movie",
                        "arguments": '{"query":"Alien"}',
                    },
                },
                {
                    "id": "call_2",
                    "type": "function",
                    "function": {
                        "name": "search_movie",
                        "arguments": '{"query":"Prometheus"',
                    },
                },
            ],
        },
        {"role": "tool", "tool_call_id": "call_1", "content": '{"results": []}'},
        {"role": "tool", "tool_call_id": "call_2", "content": '{"error": "not found"}'},
    ]


def test_a_tool_round_trip_correlates_the_call_id_and_sends_the_result():
    final_body = _success_body()
    final_body["choices"] = [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "Alien (1979)."},
            "finish_reason": "stop",
        }
    ]
    responses = [_tool_call_body(CALL_ONE), final_body]
    provider, calls, _ = _provider(lambda request: _json_response(responses.pop(0)))

    first = provider.generate(_tool_request(continuation=()))
    continuation = (
        LLMAssistantToolCalls(tool_calls=first.tool_calls),
        LLMToolResult(call_id=first.tool_calls[0].call_id, content='{"results":[...]}'),
    )
    second = provider.generate(_tool_request(continuation=continuation))
    provider.close()

    assert first.content == ""
    assert first.tool_calls == (CALL_ONE,)
    assert second.content == "Alien (1979)."
    assert second.tool_calls == ()
    first_body = json.loads(calls[0].content)
    assert "tools" in first_body
    assert len(first_body["messages"]) == 2
    second_body = json.loads(calls[1].content)
    assert second_body["messages"][2]["content"] is None
    assert second_body["messages"][2]["tool_calls"][0]["id"] == "call_1"
    assert second_body["messages"][3] == {
        "role": "tool",
        "tool_call_id": "call_1",
        "content": '{"results":[...]}',
    }


def test_a_tool_only_response_is_normalized_into_the_result():
    body = _tool_call_body(CALL_ONE, CALL_TWO)
    provider, calls, _ = _provider(lambda request: _json_response(body))

    result = provider.generate(REQUEST)
    provider.close()

    assert result.content == ""
    assert result.tool_calls == (CALL_ONE, CALL_TWO)
    assert result.finish_reason == "tool_calls"
    assert result.actual_model == "deepseek/deepseek-v4.1-flash-1214"
    assert result.usage == LLMUsage(input_tokens=30, output_tokens=8)
    assert result.duration_ms >= 0
    assert len(calls) == 1


def test_a_mixed_response_keeps_the_text_and_the_tool_calls():
    body = _tool_call_body(CALL_ONE, content="Let me check that.")
    provider, _, _ = _provider(lambda request: _json_response(body))

    result = provider.generate(REQUEST)
    provider.close()

    assert result.content == "Let me check that."
    assert result.tool_calls == (CALL_ONE,)


def _body_with_raw_tool_calls(raw_tool_calls: object) -> dict:
    body = _tool_call_body(CALL_ONE)
    body["choices"][0]["message"]["tool_calls"] = raw_tool_calls
    return body


@pytest.mark.parametrize(
    "raw_tool_calls",
    [
        pytest.param(
            [{"type": "function", "function": {"name": "f", "arguments": "{}"}}],
            id="missing-id",
        ),
        pytest.param(
            [{"id": "  ", "type": "function", "function": {"name": "f", "arguments": "{}"}}],
            id="blank-id",
        ),
        pytest.param(
            [{"id": "call_1", "type": "function", "function": {"arguments": "{}"}}],
            id="missing-name",
        ),
        pytest.param(
            [{"id": "call_1", "type": "function", "function": {"name": "  ", "arguments": "{}"}}],
            id="blank-name",
        ),
        pytest.param(
            [{"id": "call_1", "type": "function", "function": {"name": "f"}}],
            id="missing-arguments",
        ),
        pytest.param(
            [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "f", "arguments": {"query": "Alien"}},
                }
            ],
            id="arguments-not-a-string",
        ),
        pytest.param("nope", id="tool-calls-not-a-list"),
        pytest.param({"id": "call_1"}, id="tool-calls-object"),
        pytest.param(["not-an-object"], id="call-not-an-object"),
    ],
)
def test_a_malformed_tool_call_is_an_invalid_response(raw_tool_calls):
    body = _body_with_raw_tool_calls(raw_tool_calls)
    provider, calls, _ = _provider(lambda request: _json_response(body))

    with pytest.raises(LLMProviderError) as error:
        provider.generate(REQUEST)
    provider.close()

    assert error.value.category is LLMErrorCategory.INVALID_RESPONSE
    assert str(error.value) == SAFE_MESSAGES[LLMErrorCategory.INVALID_RESPONSE]
    assert "Alien" not in str(error.value)
    assert len(calls) == 1


def test_a_malformed_tool_call_choice_is_rejected_rather_than_skipped():
    body = _tool_call_body(CALL_ONE)
    body["choices"].append(
        {
            "index": 1,
            "message": {"role": "assistant", "content": "A usable second choice"},
            "finish_reason": "stop",
        }
    )
    del body["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]
    provider, calls, _ = _provider(lambda request: _json_response(body))

    with pytest.raises(LLMProviderError) as error:
        provider.generate(REQUEST)
    provider.close()

    assert error.value.category is LLMErrorCategory.INVALID_RESPONSE
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("status", "category"),
    [
        pytest.param(429, LLMErrorCategory.RATE_LIMITED, id="rate-limited"),
        pytest.param(503, LLMErrorCategory.UNAVAILABLE, id="unavailable"),
    ],
)
def test_an_upstream_failure_on_a_tool_capable_call_is_safe_and_tried_once(
    status, category
):
    provider, calls, _ = _provider(
        lambda request: _json_response(_error_body(), status=status)
    )

    with pytest.raises(LLMProviderError) as error:
        provider.generate(_tool_request())
    provider.close()

    assert error.value.category is category
    assert str(error.value) == SAFE_MESSAGES[category]
    assert UPSTREAM_SECRET not in str(error.value)
    assert PROVIDER_KEY not in str(error.value)
    assert error.value.__cause__ is None
    assert len(calls) == 1
    body = json.loads(calls[0].content)
    assert "tools" in body
    assert len(body["messages"]) == 4


def test_a_timeout_on_a_tool_capable_call_is_mapped_and_tried_once():
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("slow upstream")

    provider, calls, _ = _provider(handler)

    with pytest.raises(LLMProviderError) as error:
        provider.generate(_tool_request())
    provider.close()

    assert error.value.category is LLMErrorCategory.TIMEOUT
    assert str(error.value) == SAFE_MESSAGES[LLMErrorCategory.TIMEOUT]
    assert error.value.__cause__ is None
    assert len(calls) == 1


def test_an_invalid_continuation_never_reaches_the_transport():
    provider, calls, _ = _provider(lambda request: _json_response(_success_body()))

    with pytest.raises(ValueError):
        LLMRequest(
            system_prompt="s",
            user_prompt="u",
            model="m",
            max_output_tokens=10,
            continuation=(LLMToolResult(call_id="call_1", content="{}"),),
        )

    assert calls == []
    provider.close()
