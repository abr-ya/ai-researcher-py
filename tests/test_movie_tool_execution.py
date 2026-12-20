"""Tests of the bounded model-selected movie tool execution service.

Every case is offline: the scripted fake provider plays the model rounds and the
movie-data service is a real ``MovieDataService`` over ``httpx.MockTransport``.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from app.core.config import Settings
from app.core.llm import (
    FakeLLMProvider,
    LLMAssistantToolCalls,
    LLMErrorCategory,
    LLMProviderError,
    LLMResult,
    LLMToolCall,
    LLMUsage,
)
from app.services.movie_data import (
    MovieDataError,
    MovieDataErrorCategory,
    MovieDataService,
    MovieSummary,
)
from app.services.movie_tool_execution import (
    MAX_ARGUMENT_BYTES,
    MAX_OUTPUT_TOKENS,
    MAX_QUESTION_LENGTH,
    SEARCH_MOVIES_TOOL,
    SYSTEM_INSTRUCTION,
    TITLE_SNIPPET_LENGTH,
    MovieToolExecutionError,
    MovieToolExecutionErrorCategory,
    MovieToolExecutionResult,
    MovieToolExecutionService,
    create_movie_tool_execution,
)

ORIGIN = "https://tmdb.test"
TOKEN = "tmdb-test-token"
ROOT = Path(__file__).resolve().parents[1]
MODEL = "deepseek/deepseek-v4.1-flash-1214"
QUESTION = "Which film is about a hacker learning the truth?"
FINAL_TEXT = "The Matrix (1999) is about a hacker learning the truth."
MESSAGES = {
    MovieToolExecutionErrorCategory.INVALID_QUESTION: "The movie research question is invalid",
    MovieToolExecutionErrorCategory.INVALID_TOOL_CALL: (
        "The model selected an invalid movie tool call"
    ),
    MovieToolExecutionErrorCategory.LIMIT_REACHED: (
        "The movie research execution limit was reached"
    ),
}
MATRIX_RESULTS = {
    "results": [
        {
            "id": 603,
            "title": "The Matrix",
            "release_date": "1999-03-31",
            "overview": "A hacker learns the truth.",
        },
        {
            "id": 604,
            "title": "The Matrix Reloaded",
            "release_date": "2003-05-15",
            "overview": "Neo returns.",
        },
    ]
}


def _direct(text: str = FINAL_TEXT) -> LLMResult:
    return LLMResult(content=text, provider="fake", duration_ms=4)


def _call(
    call_id: str = "call_1",
    name: str = "search_movies",
    arguments: str = '{"title":"The Matrix","year":1999}',
) -> LLMToolCall:
    return LLMToolCall(call_id=call_id, name=name, arguments=arguments)


def _tool_result(call: LLMToolCall, content: str = "") -> LLMResult:
    return LLMResult(
        content=content,
        provider="fake",
        duration_ms=10,
        actual_model=MODEL,
        usage=LLMUsage(input_tokens=20, output_tokens=5),
        finish_reason="tool_calls",
        tool_calls=(call,),
    )


def _movie_data(handler=None) -> tuple[MovieDataService, list[httpx.Request]]:
    calls: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if handler is None:
            return httpx.Response(200, json={"results": []})
        return handler(request)

    client = httpx.Client(
        base_url=ORIGIN,
        timeout=5.0,
        headers={"Authorization": f"Bearer {TOKEN}"},
        transport=httpx.MockTransport(respond),
    )
    return MovieDataService(client), calls


def _service(outcomes, movie_data, **overrides):
    values: dict[str, object] = {
        "model": MODEL,
        "max_output_tokens": 500,
        "temperature": 0.2,
    }
    values.update(overrides)
    provider = FakeLLMProvider(outcomes=outcomes)
    return MovieToolExecutionService(provider, movie_data, **values), provider


def test_a_direct_answer_returns_text_without_movie_data():
    movie_data, calls = _movie_data()
    service, provider = _service((_direct(),), movie_data)

    result = service.execute(f"  {QUESTION}  ")

    assert result == MovieToolExecutionResult(text=FINAL_TEXT)
    assert result.candidates == ()
    assert calls == []
    assert len(provider.requests) == 1
    request = provider.requests[0]
    assert request.system_prompt == SYSTEM_INSTRUCTION
    assert request.user_prompt == QUESTION
    assert request.model == MODEL
    assert request.max_output_tokens == 500
    assert request.temperature == 0.2
    assert request.tools == (SEARCH_MOVIES_TOOL,)
    assert request.continuation == ()


def test_the_tool_declaration_matches_the_search_contract():
    schema = SEARCH_MOVIES_TOOL.parameters

    assert SEARCH_MOVIES_TOOL.name == "search_movies"
    assert schema["type"] == "object"
    assert schema["required"] == ["title"]
    assert schema["additionalProperties"] is False
    assert schema["properties"]["title"] == {
        "type": "string",
        "minLength": 1,
        "maxLength": 255,
    }
    assert schema["properties"]["year"] == {
        "type": "integer",
        "minimum": 1000,
        "maximum": 9999,
    }


@pytest.mark.parametrize(
    "question",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="blank"),
        pytest.param("a" * 501, id="too-long"),
        pytest.param(None, id="missing"),
        pytest.param(42, id="not-a-string"),
    ],
)
def test_an_invalid_question_is_rejected_before_any_call(question):
    movie_data, calls = _movie_data()
    service, provider = _service((_direct(),), movie_data)

    with pytest.raises(MovieToolExecutionError) as error:
        service.execute(question)

    assert error.value.category is MovieToolExecutionErrorCategory.INVALID_QUESTION
    assert str(error.value) == MESSAGES[MovieToolExecutionErrorCategory.INVALID_QUESTION]
    assert provider.requests == []
    assert calls == []


def test_a_question_of_the_maximum_length_is_accepted():
    question = "a" * MAX_QUESTION_LENGTH
    movie_data, _ = _movie_data()
    service, provider = _service((_direct(),), movie_data)

    result = service.execute(question)

    assert result.text == FINAL_TEXT
    assert provider.requests[0].user_prompt == question


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        pytest.param("movie_details", '{"title":"The Matrix"}', id="unknown-tool"),
        pytest.param("search_movies", "{not json", id="malformed-json"),
        pytest.param("search_movies", '["The Matrix"]', id="json-not-object"),
        pytest.param("search_movies", '"The Matrix"', id="json-string"),
        pytest.param("search_movies", '{"title":"The Matrix","year":NaN}', id="json-nan"),
        pytest.param("search_movies", "{}", id="missing-title"),
        pytest.param("search_movies", '{"title":"   "}', id="blank-title"),
        pytest.param("search_movies", json.dumps({"title": "a" * 256}), id="long-title"),
        pytest.param("search_movies", '{"title":"The Matrix","query":"x"}', id="extra-field"),
        pytest.param("search_movies", '{"title": 42}', id="title-not-a-string"),
        pytest.param("search_movies", '{"title":"The Matrix","year":"1999"}', id="year-string"),
        pytest.param("search_movies", '{"title":"The Matrix","year":1999.5}', id="year-fraction"),
        pytest.param("search_movies", '{"title":"The Matrix","year":true}', id="year-boolean"),
        pytest.param("search_movies", '{"title":"The Matrix","year":null}', id="year-null"),
        pytest.param("search_movies", '{"title":"The Matrix","year":999}', id="year-too-small"),
        pytest.param(
            "search_movies", '{"title":"The Matrix","year":10000}', id="year-too-large"
        ),
        pytest.param(
            "search_movies",
            '{"title":"The Matrix"' + " " * (MAX_ARGUMENT_BYTES + 1) + "}",
            id="oversized",
        ),
    ],
)
def test_an_invalid_selected_call_is_rejected_before_movie_data(name, arguments):
    call = _call(name=name, arguments=arguments)
    movie_data, calls = _movie_data()
    service, provider = _service((_tool_result(call),), movie_data)

    with pytest.raises(MovieToolExecutionError) as error:
        service.execute(QUESTION)

    assert error.value.category is MovieToolExecutionErrorCategory.INVALID_TOOL_CALL
    assert str(error.value) == MESSAGES[MovieToolExecutionErrorCategory.INVALID_TOOL_CALL]
    assert len(provider.requests) == 1
    assert calls == []


def test_an_invalid_call_error_does_not_echo_raw_arguments():
    secret = "sk-secret-should-not-leak"
    call = _call(arguments='{"title":"The Matrix","extra":"' + secret + '"}')
    movie_data, _ = _movie_data()
    service, _ = _service((_tool_result(call),), movie_data)

    with pytest.raises(MovieToolExecutionError) as error:
        service.execute(QUESTION)

    assert secret not in str(error.value)
    assert error.value.__cause__ is None


def test_more_than_one_selected_call_is_rejected_before_movie_data():
    first = _call("call_1")
    second = _call("call_2")
    result = LLMResult(
        content="", provider="fake", duration_ms=1, tool_calls=(first, second)
    )
    movie_data, calls = _movie_data()
    service, provider = _service((result,), movie_data)

    with pytest.raises(MovieToolExecutionError) as error:
        service.execute(QUESTION)

    assert error.value.category is MovieToolExecutionErrorCategory.LIMIT_REACHED
    assert str(error.value) == MESSAGES[MovieToolExecutionErrorCategory.LIMIT_REACHED]
    assert calls == []
    assert len(provider.requests) == 1


def test_one_selected_search_returns_text_and_correlated_observed_candidates():
    call = _call()
    movie_data, calls = _movie_data(lambda request: httpx.Response(200, json=MATRIX_RESULTS))
    service, provider = _service((_tool_result(call), _direct()), movie_data)

    result = service.execute(QUESTION)

    assert result.text == FINAL_TEXT
    assert result.candidates == (
        MovieSummary(
            movie_id=603,
            title="The Matrix",
            release_date="1999-03-31",
            overview="A hacker learns the truth.",
        ),
        MovieSummary(
            movie_id=604,
            title="The Matrix Reloaded",
            release_date="2003-05-15",
            overview="Neo returns.",
        ),
    )
    assert len(provider.requests) == 2
    first_request, second_request = provider.requests
    assert first_request.tools == (SEARCH_MOVIES_TOOL,)
    assert second_request.tools == (SEARCH_MOVIES_TOOL,)
    assert second_request.model == MODEL
    assert second_request.user_prompt == QUESTION
    assert second_request.continuation[0] == LLMAssistantToolCalls(
        tool_calls=(call,), content=""
    )
    assert second_request.continuation[1].call_id == "call_1"
    tool_content = second_request.continuation[1].content
    assert tool_content == (
        '{"results":['
        '{"movie_id":603,"title":"The Matrix","release_date":"1999-03-31"},'
        '{"movie_id":604,"title":"The Matrix Reloaded","release_date":"2003-05-15"}'
        "]}"
    )
    assert "overview" not in tool_content
    assert "A hacker learns the truth." not in tool_content
    assert len(calls) == 1
    assert calls[0].url.path == "/search/movie"
    params = dict(calls[0].url.params)
    assert params["query"] == "The Matrix"
    assert params["primary_release_year"] == "1999"


def test_a_title_only_call_trims_the_title_and_omits_the_year_filter():
    call = _call(arguments='{"title":"  Alien  "}')
    movie_data, calls = _movie_data(lambda request: httpx.Response(200, json={"results": []}))
    service, provider = _service((_tool_result(call), _direct("The answer.")), movie_data)

    result = service.execute(QUESTION)

    assert result.text == "The answer."
    assert result.candidates == ()
    assert len(calls) == 1
    params = dict(calls[0].url.params)
    assert params["query"] == "Alien"
    assert "primary_release_year" not in params
    assert provider.requests[1].continuation[1].content == '{"results":[]}'


def test_the_tool_result_keeps_bounded_titles_and_omits_the_overview():
    long_title = "T" * 250
    results = {
        "results": [
            {
                "id": 9,
                "title": long_title,
                "release_date": "2020-01-02",
                "overview": "SECRET-OVERVIEW",
            }
        ]
    }
    call = _call(arguments='{"title":"Long"}')
    movie_data, _ = _movie_data(lambda request: httpx.Response(200, json=results))
    service, provider = _service((_tool_result(call), _direct()), movie_data)

    result = service.execute(QUESTION)

    assert result.candidates == (
        MovieSummary(
            movie_id=9,
            title=long_title,
            release_date="2020-01-02",
            overview="SECRET-OVERVIEW",
        ),
    )
    content = provider.requests[1].continuation[1].content
    assert json.loads(content) == {
        "results": [
            {
                "movie_id": 9,
                "title": "T" * TITLE_SNIPPET_LENGTH,
                "release_date": "2020-01-02",
            }
        ]
    }
    assert "SECRET-OVERVIEW" not in content


def test_a_first_response_with_text_and_a_call_keeps_its_text_in_the_continuation():
    call = _call()
    movie_data, _ = _movie_data(lambda request: httpx.Response(200, json={"results": []}))
    service, provider = _service((_tool_result(call, "Let me search."), _direct()), movie_data)

    service.execute(QUESTION)

    assert provider.requests[1].continuation[0] == LLMAssistantToolCalls(
        tool_calls=(call,), content="Let me search."
    )


class _TrackingProvider:
    """A provider that records its generated requests and whether it was closed."""

    def __init__(self, outcomes=None) -> None:
        self._inner = FakeLLMProvider(outcomes=outcomes) if outcomes is not None else None
        self.requests = self._inner.requests if self._inner is not None else []
        self.closed = False

    def generate(self, request):
        if self._inner is None:
            raise AssertionError("no outcome configured")
        return self._inner.generate(request)

    def close(self) -> None:
        self.closed = True


class _TrackingMovieData:
    """A movie-data client that records searches and whether it was closed."""

    def __init__(self, candidates=()) -> None:
        self._candidates = list(candidates)
        self.calls: list[tuple[str, int | None]] = []
        self.closed = False

    def search_movies(self, title: str, year: int | None = None) -> list[MovieSummary]:
        self.calls.append((title, year))
        return list(self._candidates)

    def close(self) -> None:
        self.closed = True


class _RawProvider:
    """A minimal provider returning prepared outcomes without LLMResult validation."""

    def __init__(self, outcomes) -> None:
        self._outcomes = list(outcomes)
        self.requests = []
        self.closed = False

    def generate(self, request):
        self.requests.append(request)
        return self._outcomes.pop(0)

    def close(self) -> None:
        self.closed = True


def _enabled_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "llm_enabled": True,
        "llm_api_key": "llm-test-key",
        "llm_timeout_seconds": 30.0,
        "llm_max_output_tokens": 2000,
        "tmdb_enabled": True,
        "tmdb_read_access_token": "tmdb-test-token",
        "tmdb_timeout_seconds": 20.0,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.mark.parametrize(
    (
        "llm_timeout",
        "tmdb_timeout",
        "max_tokens",
        "expected_llm",
        "expected_tmdb",
        "expected_tokens",
    ),
    [
        pytest.param(30.0, 20.0, 2000, 10.0, 5.0, MAX_OUTPUT_TOKENS, id="clamped-to-caps"),
        pytest.param(10.0, 5.0, 500, 10.0, 5.0, MAX_OUTPUT_TOKENS, id="at-the-caps"),
        pytest.param(4.0, 2.0, 300, 4.0, 2.0, 300, id="below-the-caps"),
    ],
)
def test_the_factory_clamps_deadlines_and_caps_output_tokens(
    monkeypatch,
    llm_timeout,
    tmdb_timeout,
    max_tokens,
    expected_llm,
    expected_tmdb,
    expected_tokens,
):
    captured: dict[str, Settings] = {}
    provider = _TrackingProvider(outcomes=(_direct(),))
    movie_data = _TrackingMovieData()

    def fake_provider(settings: Settings) -> _TrackingProvider:
        captured["llm"] = settings
        return provider

    def fake_movie_data(settings: Settings) -> _TrackingMovieData:
        captured["tmdb"] = settings
        return movie_data

    monkeypatch.setattr(
        "app.services.movie_tool_execution.create_llm_provider", fake_provider
    )
    monkeypatch.setattr(
        "app.services.movie_tool_execution.create_movie_data_service", fake_movie_data
    )
    settings = _enabled_settings(
        llm_timeout_seconds=llm_timeout,
        tmdb_timeout_seconds=tmdb_timeout,
        llm_max_output_tokens=max_tokens,
        llm_temperature=0.3,
    )

    service = create_movie_tool_execution(settings)
    result = service.execute(QUESTION)

    assert result.text == FINAL_TEXT
    assert captured["llm"].llm_timeout_seconds == expected_llm
    assert captured["tmdb"].tmdb_timeout_seconds == expected_tmdb
    assert provider.requests[0].max_output_tokens == expected_tokens
    assert provider.requests[0].model == settings.llm_model
    assert provider.requests[0].temperature == 0.3
    service.close()
    assert provider.closed is True
    assert movie_data.closed is True


@pytest.mark.parametrize(
    ("limit", "expected"),
    [
        pytest.param(800, MAX_OUTPUT_TOKENS, id="above-the-cap"),
        pytest.param(MAX_OUTPUT_TOKENS, MAX_OUTPUT_TOKENS, id="at-the-cap"),
        pytest.param(1, 1, id="below-the-cap"),
    ],
)
def test_the_service_caps_the_output_limit_at_500_tokens(limit, expected):
    movie_data, _ = _movie_data()
    service, provider = _service((_direct(),), movie_data, max_output_tokens=limit)

    service.execute(QUESTION)

    assert provider.requests[0].max_output_tokens == expected


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"model": ""}, id="blank-model"),
        pytest.param({"model": "   "}, id="spaces-model"),
        pytest.param({"max_output_tokens": 0}, id="zero-tokens"),
        pytest.param({"max_output_tokens": -1}, id="negative-tokens"),
        pytest.param({"max_output_tokens": True}, id="boolean-tokens"),
    ],
)
def test_an_invalid_service_configuration_is_rejected(overrides):
    movie_data, _ = _movie_data()
    values: dict[str, object] = {"model": MODEL, "max_output_tokens": 500}
    values.update(overrides)

    with pytest.raises(ValueError):
        MovieToolExecutionService(
            FakeLLMProvider(outcomes=(_direct(),)), movie_data, **values
        )


def test_the_service_closes_both_clients_and_is_a_context_manager():
    provider = _TrackingProvider(outcomes=(_direct(),))
    movie_data = _TrackingMovieData()
    service = MovieToolExecutionService(provider, movie_data, model=MODEL)

    with service as entered:
        assert entered is service
        assert provider.closed is False
        assert movie_data.closed is False
        assert service.execute(QUESTION).text == FINAL_TEXT

    assert provider.closed is True
    assert movie_data.closed is True


def test_a_provider_without_close_does_not_break_cleanup():
    movie_data = _TrackingMovieData()
    service = MovieToolExecutionService(
        FakeLLMProvider(outcomes=(_direct(),)), movie_data, model=MODEL
    )

    service.close()

    assert movie_data.closed is True


def test_the_factory_closes_the_provider_when_movie_data_construction_fails(monkeypatch):
    provider = _TrackingProvider()

    def failing_movie_data(settings: Settings):
        raise MovieDataError(MovieDataErrorCategory.UNAVAILABLE)

    monkeypatch.setattr(
        "app.services.movie_tool_execution.create_llm_provider", lambda settings: provider
    )
    monkeypatch.setattr(
        "app.services.movie_tool_execution.create_movie_data_service", failing_movie_data
    )

    with pytest.raises(MovieDataError) as error:
        create_movie_tool_execution(_enabled_settings())

    assert error.value.category is MovieDataErrorCategory.UNAVAILABLE
    assert provider.closed is True


def test_the_factory_propagates_a_disabled_provider_before_movie_data(monkeypatch):
    movie_data_calls: list[Settings] = []

    def fake_movie_data(settings: Settings) -> _TrackingMovieData:
        movie_data_calls.append(settings)
        return _TrackingMovieData()

    monkeypatch.setattr(
        "app.services.movie_tool_execution.create_movie_data_service", fake_movie_data
    )

    with pytest.raises(LLMProviderError) as error:
        create_movie_tool_execution(Settings())

    assert error.value.category is LLMErrorCategory.UNAVAILABLE
    assert movie_data_calls == []


def test_the_factory_closes_the_provider_when_movie_data_is_disabled(monkeypatch):
    provider = _TrackingProvider()
    monkeypatch.setattr(
        "app.services.movie_tool_execution.create_llm_provider", lambda settings: provider
    )
    settings = _enabled_settings(tmdb_enabled=False, tmdb_read_access_token="")

    with pytest.raises(MovieDataError) as error:
        create_movie_tool_execution(settings)

    assert error.value.category is MovieDataErrorCategory.UNAVAILABLE
    assert provider.closed is True


def test_a_failing_execution_still_closes_both_clients_through_the_context_manager():
    call = _call()
    provider = _TrackingProvider(outcomes=(_tool_result(call), LLMErrorCategory.TIMEOUT))
    movie_data = _TrackingMovieData()
    service = MovieToolExecutionService(provider, movie_data, model=MODEL)

    with pytest.raises(LLMProviderError):
        with service:
            service.execute(QUESTION)

    assert provider.closed is True
    assert movie_data.closed is True


def test_a_second_round_tool_call_is_a_limit_failure_without_another_call():
    call = _call()
    second_call = _call("call_2", arguments='{"title":"Other"}')
    extra = LLMResult(
        content="", provider="fake", duration_ms=1, tool_calls=(second_call,)
    )
    movie_data, calls = _movie_data(lambda request: httpx.Response(200, json=MATRIX_RESULTS))
    service, provider = _service(
        (_tool_result(call), extra, _direct()), movie_data
    )

    with pytest.raises(MovieToolExecutionError) as error:
        service.execute(QUESTION)

    assert error.value.category is MovieToolExecutionErrorCategory.LIMIT_REACHED
    assert str(error.value) == MESSAGES[MovieToolExecutionErrorCategory.LIMIT_REACHED]
    assert len(provider.requests) == 2
    assert len(calls) == 1


def test_an_empty_final_text_is_a_safe_invalid_response_without_extra_calls():
    call = _call()
    blank = SimpleNamespace(content="   ", tool_calls=())
    provider = _RawProvider((_tool_result(call), blank))
    movie_data, calls = _movie_data(lambda request: httpx.Response(200, json={"results": []}))
    service = MovieToolExecutionService(provider, movie_data, model=MODEL)

    with pytest.raises(LLMProviderError) as error:
        service.execute(QUESTION)

    assert error.value.category is LLMErrorCategory.INVALID_RESPONSE
    assert str(error.value) == "The LLM provider returned a response that cannot be used"
    assert len(provider.requests) == 2
    assert len(calls) == 1


def test_an_empty_first_response_without_calls_is_a_safe_invalid_response():
    provider = _RawProvider((SimpleNamespace(content="", tool_calls=()),))
    movie_data, calls = _movie_data()
    service = MovieToolExecutionService(provider, movie_data, model=MODEL)

    with pytest.raises(LLMProviderError) as error:
        service.execute(QUESTION)

    assert error.value.category is LLMErrorCategory.INVALID_RESPONSE
    assert len(provider.requests) == 1
    assert calls == []


@pytest.mark.parametrize("category", list(LLMErrorCategory))
def test_a_first_generation_failure_is_propagated_without_movie_data(category):
    movie_data, calls = _movie_data()
    service, provider = _service((category,), movie_data)

    with pytest.raises(LLMProviderError) as error:
        service.execute(QUESTION)

    assert error.value.category is category
    assert len(provider.requests) == 1
    assert calls == []


def test_a_second_generation_failure_is_propagated_without_extra_calls():
    call = _call()
    movie_data, calls = _movie_data(lambda request: httpx.Response(200, json=MATRIX_RESULTS))
    service, provider = _service((_tool_result(call), LLMErrorCategory.TIMEOUT), movie_data)

    with pytest.raises(LLMProviderError) as error:
        service.execute(QUESTION)

    assert error.value.category is LLMErrorCategory.TIMEOUT
    assert len(provider.requests) == 2
    assert len(calls) == 1


def _raise_timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("secret upstream detail")


def _raise_connect(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("secret upstream detail")


@pytest.mark.parametrize(
    ("handler", "category"),
    [
        pytest.param(
            lambda request: httpx.Response(401, json={"status_message": "secret upstream detail"}),
            MovieDataErrorCategory.AUTHENTICATION,
            id="authentication",
        ),
        pytest.param(
            lambda request: httpx.Response(429, json={"status_message": "secret upstream detail"}),
            MovieDataErrorCategory.RATE_LIMIT,
            id="rate-limit",
        ),
        pytest.param(
            lambda request: httpx.Response(500, json={"status_message": "secret upstream detail"}),
            MovieDataErrorCategory.UNAVAILABLE,
            id="server-error",
        ),
        pytest.param(
            lambda request: httpx.Response(404, json={"status_message": "secret upstream detail"}),
            MovieDataErrorCategory.NOT_FOUND,
            id="not-found",
        ),
        pytest.param(
            lambda request: httpx.Response(200, content=b"{not json"),
            MovieDataErrorCategory.INVALID_RESPONSE,
            id="malformed-json",
        ),
        pytest.param(
            lambda request: httpx.Response(200, json={"results": "not-a-list"}),
            MovieDataErrorCategory.INVALID_RESPONSE,
            id="malformed-payload",
        ),
        pytest.param(_raise_timeout, MovieDataErrorCategory.TIMEOUT, id="timeout"),
        pytest.param(_raise_connect, MovieDataErrorCategory.UNAVAILABLE, id="transport"),
    ],
)
def test_a_movie_data_failure_stops_before_the_final_generation(handler, category):
    call = _call()
    movie_data, calls = _movie_data(handler)
    service, provider = _service((_tool_result(call), _direct()), movie_data)

    with pytest.raises(MovieDataError) as error:
        service.execute(QUESTION)

    assert error.value.category is category
    assert str(error.value) == str(MovieDataError(category))
    assert "secret upstream detail" not in str(error.value)
    assert "tmdb-test-token" not in str(error.value)
    assert "tmdb.test" not in str(error.value)
    assert len(provider.requests) == 1
    assert len(calls) == 1


def test_the_documented_examples_match_the_service_outputs():
    document = (ROOT / "docs" / "architecture" / "movie-tool-execution.md").read_text(
        encoding="utf-8"
    )

    assert (
        '{"results":['
        '{"movie_id":603,"title":"The Matrix","release_date":"1999-03-31"},'
        '{"movie_id":604,"title":"The Matrix Reloaded","release_date":"2003-05-15"}'
        "]}"
    ) in document
    assert FINAL_TEXT in document
    assert QUESTION in document
    assert SYSTEM_INSTRUCTION in document
    for message in MESSAGES.values():
        assert message in document
    for limit in ("4096", "500", "10 seconds", "5 seconds", "25 seconds", "200 characters"):
        assert limit in document
