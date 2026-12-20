"""Tests of the provider-neutral LLM generation contract.

Every case is offline: the contract is plain Python values and a protocol, so
no provider, SDK or network is involved, and the minimal provider of these
tests is the proof that a caller satisfies the boundary without provider
types.
"""

from dataclasses import FrozenInstanceError

import pytest

from app.core.llm import LLMProvider, LLMRequest, LLMResult, LLMUsage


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
