"""Tests of the provider-neutral LLM generation contract.

Every case is offline: the contract is plain Python values and a protocol, so
no provider, SDK or network is involved, and the minimal provider of these
tests is the proof that a caller satisfies the boundary without provider
types.
"""

import socket
from dataclasses import FrozenInstanceError

import pytest

from app.core.llm import (
    FakeLLMProvider,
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

SAFE_MESSAGES = {
    LLMErrorCategory.AUTHENTICATION: (
        "The LLM provider rejected the configured credentials"
    ),
    LLMErrorCategory.RATE_LIMITED: (
        "The LLM provider refused the call because of rate limiting"
    ),
    LLMErrorCategory.TIMEOUT: "The LLM provider did not answer in time",
    LLMErrorCategory.INVALID_REQUEST: "The LLM provider rejected the request as invalid",
    LLMErrorCategory.INVALID_RESPONSE: (
        "The LLM provider returned a response that cannot be used"
    ),
    LLMErrorCategory.UNAVAILABLE: "The LLM provider is unavailable",
}

UPSTREAM_BODY = '{"error":{"message":"401 sk-live-secret-of-the-gateway"}}'
SECRET = "sk-live-secret-of-the-gateway"


def _request(**overrides) -> LLMRequest:
    """Build a valid request, with the given fields replaced."""
    values = {
        "system_prompt": "You research carefully.",
        "user_prompt": "Summarize the history of Prague.",
        "model": "deepseek/deepseek-v4.1-flash-1214",
        "max_output_tokens": 512,
        "temperature": 0.2,
    }
    values.update(overrides)
    return LLMRequest(**values)


def test_a_request_carries_its_typed_values():
    request = _request()

    assert request.system_prompt == "You research carefully."
    assert request.user_prompt == "Summarize the history of Prague."
    assert request.model == "deepseek/deepseek-v4.1-flash-1214"
    assert request.max_output_tokens == 512
    assert request.temperature == 0.2


def test_the_temperature_is_optional():
    request = _request(temperature=None)

    assert request.temperature is None


def test_json_object_response_format_is_optional_and_validated():
    assert _request().response_format is None
    assert _request(response_format="json_object").response_format == "json_object"
    with pytest.raises(ValueError, match="response_format"):
        _request(response_format="json_schema")


@pytest.mark.parametrize(
    "limit",
    [
        pytest.param(0, id="zero"),
        pytest.param(-1, id="negative"),
    ],
)
def test_a_non_positive_output_limit_is_rejected_at_construction(limit):
    with pytest.raises(ValueError, match="max_output_tokens"):
        _request(max_output_tokens=limit)


def test_a_result_carries_its_content_and_metadata():
    result = LLMResult(
        content="Prague grew from a settlement on the Vltava.",
        provider="fake",
        duration_ms=1200,
        actual_model="deepseek/deepseek-v4.1-flash-1214",
        usage=LLMUsage(input_tokens=210, output_tokens=64),
        finish_reason="stop",
    )

    assert result.content == "Prague grew from a settlement on the Vltava."
    assert result.provider == "fake"
    assert result.duration_ms == 1200
    assert result.actual_model == "deepseek/deepseek-v4.1-flash-1214"
    assert result.usage == LLMUsage(input_tokens=210, output_tokens=64)
    assert result.finish_reason == "stop"


def test_missing_result_metadata_is_unknown_not_invented():
    result = LLMResult(content="An answer.", provider="fake", duration_ms=5)

    assert result.actual_model is None
    assert result.usage is None
    assert result.finish_reason is None


def test_each_usage_count_can_be_unknown_on_its_own():
    assert LLMUsage().input_tokens is None
    assert LLMUsage().output_tokens is None

    with_both = LLMUsage(input_tokens=210, output_tokens=64)
    assert (with_both.input_tokens, with_both.output_tokens) == (210, 64)


def test_the_contract_values_are_immutable():
    request = _request()
    result = LLMResult(content="An answer.", provider="fake", duration_ms=5)

    with pytest.raises(FrozenInstanceError):
        request.max_output_tokens = 1
    with pytest.raises(FrozenInstanceError):
        result.content = "another answer"


class MinimalProvider:
    """A provider built from the contract types alone, without any SDK."""

    def generate(self, request: LLMRequest) -> LLMResult:
        return LLMResult(
            content=f"Echo of: {request.user_prompt}",
            provider="minimal",
            duration_ms=1,
        )


def test_a_minimal_provider_satisfies_the_protocol():
    assert isinstance(MinimalProvider(), LLMProvider)


def test_a_call_through_the_protocol_returns_the_typed_result():
    provider: LLMProvider = MinimalProvider()
    result = provider.generate(_request(max_output_tokens=64))

    assert result.content == "Echo of: Summarize the history of Prague."
    assert result.provider == "minimal"
    assert result.duration_ms == 1
    assert result.actual_model is None
    assert result.usage is None
    assert result.finish_reason is None


class FailingProvider:
    """A provider whose call fails with one normalized category."""

    def __init__(self, category: LLMErrorCategory) -> None:
        self.category = category

    def generate(self, request: LLMRequest) -> LLMResult:
        raise LLMProviderError(self.category)


@pytest.mark.parametrize("category", list(LLMErrorCategory))
def test_every_failure_category_is_distinct_and_safe(category):
    error = LLMProviderError(category)

    assert error.category is category
    assert str(error) == SAFE_MESSAGES[category]
    assert SECRET not in str(error)
    assert UPSTREAM_BODY not in str(error)


@pytest.mark.parametrize(
    "category",
    [
        pytest.param(LLMErrorCategory.AUTHENTICATION, id="authentication"),
        pytest.param(LLMErrorCategory.RATE_LIMITED, id="rate-limited"),
        pytest.param(LLMErrorCategory.TIMEOUT, id="timeout"),
        pytest.param(LLMErrorCategory.INVALID_REQUEST, id="invalid-request"),
        pytest.param(LLMErrorCategory.INVALID_RESPONSE, id="invalid-response"),
        pytest.param(LLMErrorCategory.UNAVAILABLE, id="unexpected-failure"),
    ],
)
def test_a_failing_call_raises_one_categorized_safe_failure(category):
    provider: LLMProvider = FailingProvider(category)

    with pytest.raises(LLMProviderError) as raised:
        provider.generate(_request())

    assert raised.value.category is category
    assert str(raised.value) == SAFE_MESSAGES[category]


def test_the_failure_message_is_stable_across_constructions():
    first = LLMProviderError(LLMErrorCategory.TIMEOUT)
    second = LLMProviderError(LLMErrorCategory.TIMEOUT)

    assert str(first) == str(second) == SAFE_MESSAGES[LLMErrorCategory.TIMEOUT]


def test_a_fake_configured_with_a_result_returns_it_and_records_the_request():
    configured = LLMResult(
        content="A deterministic answer.",
        provider="fake",
        duration_ms=7,
    )
    provider = FakeLLMProvider(result=configured)
    first_request = _request(max_output_tokens=64)
    second_request = _request(max_output_tokens=128, temperature=None)

    assert provider.generate(first_request) is configured
    assert provider.generate(second_request) is configured
    assert provider.requests == [first_request, second_request]


def test_a_fake_configured_with_a_failure_raises_it_and_records_the_request():
    provider = FakeLLMProvider(failure=LLMErrorCategory.RATE_LIMITED)
    request = _request()

    with pytest.raises(LLMProviderError) as raised:
        provider.generate(request)

    assert raised.value.category is LLMErrorCategory.RATE_LIMITED
    assert provider.requests == [request]


def test_the_fake_satisfies_the_provider_protocol():
    assert isinstance(FakeLLMProvider(result=LLMResult(
        content="An answer.", provider="fake", duration_ms=1
    )), LLMProvider)


def test_a_fake_without_exactly_one_outcome_is_rejected():
    with pytest.raises(ValueError, match="exactly one of result or failure"):
        FakeLLMProvider()
    with pytest.raises(ValueError, match="exactly one of result or failure"):
        FakeLLMProvider(
            result=LLMResult(content="An answer.", provider="fake", duration_ms=1),
            failure=LLMErrorCategory.TIMEOUT,
        )


def test_the_fake_works_even_when_the_network_is_unreachable(monkeypatch):
    def refuse_open_socket(*args, **kwargs):
        raise AssertionError("the fake must not open a socket")

    monkeypatch.setattr(socket, "socket", refuse_open_socket)
    provider = FakeLLMProvider(result=LLMResult(
        content="An offline answer.", provider="fake", duration_ms=1
    ))

    assert provider.generate(_request()).content == "An offline answer."


def _tool(**overrides) -> LLMToolDefinition:
    values = {
        "name": "search_movie",
        "description": "Find movies by title.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    }
    values.update(overrides)
    return LLMToolDefinition(**values)


def _call(
    call_id: str = "call_1",
    name: str = "search_movie",
    arguments: str = '{"query":"Alien"}',
) -> LLMToolCall:
    return LLMToolCall(call_id=call_id, name=name, arguments=arguments)


def test_a_tool_definition_carries_its_schema():
    tool = _tool()

    assert tool.name == "search_movie"
    assert tool.description == "Find movies by title."
    assert tool.parameters["required"] == ["query"]


def test_a_tool_definition_is_immutable_and_copies_its_schema():
    schema = {"type": "object", "properties": {"query": {"type": "string"}}}
    tool = LLMToolDefinition(name="search_movie", description="Find.", parameters=schema)

    schema["type"] = "changed"

    assert tool.parameters["type"] == "object"
    with pytest.raises(FrozenInstanceError):
        tool.name = "another_tool"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"name": ""}, "tool name"),
        ({"name": "   "}, "tool name"),
        ({"description": 42}, "description"),
        ({"parameters": ["not", "an", "object"]}, "parameters"),
        ({"parameters": {"value": float("nan")}}, "JSON-serializable"),
        ({"parameters": {"value": object()}}, "JSON-serializable"),
    ],
)
def test_an_invalid_tool_definition_is_rejected(overrides, message):
    with pytest.raises(ValueError, match=message):
        _tool(**overrides)


def test_a_selected_tool_call_keeps_its_raw_argument_string():
    call = _call(arguments='{"query": "Alien"')

    assert call.call_id == "call_1"
    assert call.name == "search_movie"
    assert call.arguments == '{"query": "Alien"'
    with pytest.raises(FrozenInstanceError):
        call.arguments = "{}"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"call_id": ""}, "call_id"),
        ({"call_id": "   "}, "call_id"),
        ({"name": ""}, "tool call name"),
        ({"name": "   "}, "tool call name"),
        ({"arguments": None}, "raw string"),
        ({"arguments": 42}, "raw string"),
        ({"arguments": {"query": "Alien"}}, "raw string"),
    ],
)
def test_a_malformed_selected_tool_call_is_rejected(overrides, message):
    with pytest.raises(ValueError, match=message):
        _call(**overrides)


def test_a_tool_result_carries_its_call_id_and_content():
    result = LLMToolResult(call_id="call_1", content='{"results": []}')

    assert result.call_id == "call_1"
    assert result.content == '{"results": []}'


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"call_id": ""}, "call_id"),
        ({"call_id": "   "}, "call_id"),
        ({"content": 42}, "content"),
    ],
)
def test_an_invalid_tool_result_is_rejected(overrides, message):
    values = {"call_id": "call_1", "content": "{}"}
    values.update(overrides)
    with pytest.raises(ValueError, match=message):
        LLMToolResult(**values)


def test_an_assistant_tool_call_message_keeps_the_calls_and_optional_text():
    calls = (_call("call_1"), _call("call_2", name="other_tool"))
    tool_only = LLMAssistantToolCalls(tool_calls=calls)
    with_text = LLMAssistantToolCalls(tool_calls=calls, content="Let me look it up.")

    assert tool_only.content == ""
    assert tool_only.tool_calls == calls
    assert with_text.content == "Let me look it up."


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"tool_calls": ()}, "non-empty tuple"),
        ({"tool_calls": [_call()]}, "non-empty tuple"),
        ({"tool_calls": ("call_1",)}, "LLMToolCall"),
        ({"tool_calls": (_call(),), "content": 42}, "content"),
    ],
)
def test_an_invalid_assistant_tool_call_message_is_rejected(kwargs, message):
    with pytest.raises(ValueError, match=message):
        LLMAssistantToolCalls(**kwargs)


def test_a_text_only_request_keeps_its_original_shape():
    request = LLMRequest(
        "You research carefully.",
        "Summarize the history of Prague.",
        "deepseek/deepseek-v4.1-flash-1214",
        512,
        0.2,
    )

    assert request.temperature == 0.2
    assert request.tools == ()
    assert request.continuation == ()


def test_a_request_with_tools_and_a_completed_continuation_is_valid():
    tool = _tool()
    first = _call("call_1")
    second = _call("call_2", name="other_tool")
    continuation = (
        LLMAssistantToolCalls(tool_calls=(first, second), content="Looking it up."),
        LLMToolResult(call_id="call_1", content='{"id": 1}'),
        LLMToolResult(call_id="call_2", content='{"error": "not found"}'),
    )

    request = _request(tools=(tool,), continuation=continuation)

    assert request.tools == (tool,)
    assert request.continuation == continuation


def test_a_second_tool_round_is_accepted_after_the_first_is_resolved():
    first = _call("call_1")
    second = _call("call_2")
    continuation = (
        LLMAssistantToolCalls(tool_calls=(first,)),
        LLMToolResult(call_id="call_1", content="{}"),
        LLMAssistantToolCalls(tool_calls=(second,)),
        LLMToolResult(call_id="call_2", content="{}"),
    )

    request = _request(continuation=continuation)

    assert request.continuation == continuation


@pytest.mark.parametrize(
    "tools",
    [
        pytest.param((_tool(), _tool()), id="duplicate-name"),
        pytest.param(("search_movie",), id="not-a-definition"),
        pytest.param([_tool()], id="not-a-tuple"),
    ],
)
def test_an_invalid_tool_declaration_list_is_rejected(tools):
    with pytest.raises(ValueError):
        _request(tools=tools)


@pytest.mark.parametrize(
    "continuation",
    [
        pytest.param(
            (LLMToolResult(call_id="call_1", content="{}"),),
            id="orphan-result",
        ),
        pytest.param(
            (LLMAssistantToolCalls(tool_calls=(_call("call_1"),)),),
            id="unresolved-call",
        ),
        pytest.param(
            (
                LLMAssistantToolCalls(tool_calls=(_call("call_1"),)),
                LLMToolResult(call_id="call_2", content="{}"),
            ),
            id="result-for-another-call",
        ),
        pytest.param(
            (
                LLMAssistantToolCalls(tool_calls=(_call("call_1"),)),
                LLMToolResult(call_id="call_1", content="a"),
                LLMToolResult(call_id="call_1", content="b"),
            ),
            id="duplicate-result",
        ),
        pytest.param(
            (LLMAssistantToolCalls(tool_calls=(_call("call_1"), _call("call_1"))),),
            id="duplicate-call-id-in-a-message",
        ),
        pytest.param(
            (
                LLMAssistantToolCalls(tool_calls=(_call("call_1"),)),
                LLMToolResult(call_id="call_1", content="{}"),
                LLMAssistantToolCalls(tool_calls=(_call("call_1"),)),
                LLMToolResult(call_id="call_1", content="{}"),
            ),
            id="duplicate-call-id-across-messages",
        ),
        pytest.param(
            (
                LLMAssistantToolCalls(tool_calls=(_call("call_1"),)),
                "not-a-message",
            ),
            id="unknown-entry",
        ),
        pytest.param(
            (
                LLMAssistantToolCalls(tool_calls=(_call("call_1"),)),
                LLMAssistantToolCalls(tool_calls=(_call("call_2"),)),
            ),
            id="call-before-previous-result",
        ),
    ],
)
def test_an_invalid_continuation_is_rejected(continuation):
    with pytest.raises(ValueError):
        _request(continuation=continuation)


def test_a_tool_only_result_is_valid_and_preserves_the_calls():
    calls = (_call("call_1"), _call("call_2", name="other_tool"))
    result = LLMResult(
        content="",
        provider="fake",
        duration_ms=5,
        actual_model="deepseek/deepseek-v4.1-flash-1214",
        tool_calls=calls,
    )

    assert result.content == ""
    assert result.tool_calls == calls
    assert result.actual_model == "deepseek/deepseek-v4.1-flash-1214"


def test_a_mixed_text_and_tool_call_result_is_valid():
    calls = (_call("call_1"),)
    result = LLMResult(content="Let me check.", provider="fake", duration_ms=5, tool_calls=calls)

    assert result.content == "Let me check."
    assert result.tool_calls == calls


@pytest.mark.parametrize("content", ["", "   ", "\n\t"])
def test_a_result_without_text_or_tool_calls_is_rejected(content):
    with pytest.raises(ValueError, match="usable text or at least one tool call"):
        LLMResult(content=content, provider="fake", duration_ms=1)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"tool_calls": [_call()]}, "tuple of LLMToolCall"),
        ({"tool_calls": ("not-a-call",)}, "tuple of LLMToolCall"),
        ({"content": None}, "content"),
    ],
)
def test_a_malformed_tool_call_result_is_rejected(overrides, message):
    values = {"content": "An answer.", "provider": "fake", "duration_ms": 1}
    values.update(overrides)
    with pytest.raises(ValueError, match=message):
        LLMResult(**values)


def test_the_fake_plays_scripted_outcomes_in_order():
    call = _call("call_1")
    tool_result = LLMResult(
        content="",
        provider="fake",
        duration_ms=3,
        actual_model="deepseek/deepseek-v4.1-flash-1214",
        tool_calls=(call,),
    )
    final = LLMResult(content="The answer.", provider="fake", duration_ms=4)
    provider = FakeLLMProvider(outcomes=(tool_result, final))
    first_request = _request(tools=(_tool(),))
    second_request = _request(
        tools=(_tool(),),
        continuation=(
            LLMAssistantToolCalls(tool_calls=(call,)),
            LLMToolResult(call_id="call_1", content='{"results": []}'),
        ),
    )

    assert provider.generate(first_request) is tool_result
    assert provider.generate(second_request) is final
    assert provider.requests == [first_request, second_request]


def test_the_fake_raises_a_scripted_failure_and_continues_the_script():
    final = LLMResult(content="Recovered.", provider="fake", duration_ms=1)
    provider = FakeLLMProvider(outcomes=(LLMErrorCategory.RATE_LIMITED, final))

    with pytest.raises(LLMProviderError) as raised:
        provider.generate(_request())

    assert raised.value.category is LLMErrorCategory.RATE_LIMITED
    assert provider.generate(_request()) is final
    assert len(provider.requests) == 2


def test_an_exhausted_script_fails_deterministically():
    final = LLMResult(content="Only answer.", provider="fake", duration_ms=1)
    provider = FakeLLMProvider(outcomes=(final,))

    assert provider.generate(_request()) is final
    for _ in range(2):
        with pytest.raises(LLMProviderError) as raised:
            provider.generate(_request())
        assert raised.value.category is LLMErrorCategory.UNAVAILABLE
        assert str(raised.value) == SAFE_MESSAGES[LLMErrorCategory.UNAVAILABLE]

    assert len(provider.requests) == 3


def test_the_scripted_fake_satisfies_the_provider_protocol():
    provider = FakeLLMProvider(
        outcomes=(LLMResult(content="An answer.", provider="fake", duration_ms=1),)
    )

    assert isinstance(provider, LLMProvider)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"outcomes": ()}, "at least one outcome"),
        ({"outcomes": ("not-an-outcome",)}, "each outcome"),
        ({"outcomes": "not-a-sequence"}, "sequence"),
        (
            {
                "outcomes": (LLMResult(content="A.", provider="fake", duration_ms=1),),
                "result": LLMResult(content="B.", provider="fake", duration_ms=1),
            },
            "exactly one of result or failure",
        ),
        (
            {"outcomes": (LLMErrorCategory.TIMEOUT,), "failure": LLMErrorCategory.TIMEOUT},
            "exactly one of result or failure",
        ),
    ],
)
def test_an_invalid_scripted_configuration_is_rejected(kwargs, message):
    with pytest.raises(ValueError, match=message):
        FakeLLMProvider(**kwargs)
