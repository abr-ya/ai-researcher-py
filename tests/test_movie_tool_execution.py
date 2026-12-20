"""Tests of the bounded model-selected movie tool execution service.

Every case is offline: the scripted fake provider plays the model rounds and the
movie-data service is a real ``MovieDataService`` over ``httpx.MockTransport``.
"""

import json

import httpx
import pytest

from app.core.llm import (
    FakeLLMProvider,
    LLMAssistantToolCalls,
    LLMResult,
    LLMToolCall,
    LLMUsage,
)
from app.services.movie_data import MovieDataService, MovieSummary
from app.services.movie_tool_execution import (
    MAX_ARGUMENT_BYTES,
    MAX_QUESTION_LENGTH,
    SEARCH_MOVIES_TOOL,
    SYSTEM_INSTRUCTION,
    TITLE_SNIPPET_LENGTH,
    MovieToolExecutionError,
    MovieToolExecutionErrorCategory,
    MovieToolExecutionResult,
    MovieToolExecutionService,
)

ORIGIN = "https://tmdb.test"
TOKEN = "tmdb-test-token"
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

