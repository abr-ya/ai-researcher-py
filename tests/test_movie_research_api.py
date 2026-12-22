"""Tests of the movie research search and question endpoints.

The movie-data service is a real ``MovieDataService`` over ``httpx.MockTransport`` and the
model is the scripted ``FakeLLMProvider``, so every case proves the HTTP contract and the
boundary with TMDB and the LLM without a network call.
"""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.v1.movie_research import (
    get_movie_data_service,
    get_movie_tool_execution_service,
)
from app.core.config import Settings, get_settings
from app.core.llm import (
    FakeLLMProvider,
    LLMErrorCategory,
    LLMResult,
    LLMToolCall,
    LLMUsage,
)
from app.core.security import API_KEY_HEADER_NAME
from app.main import create_app
from app.schemas.movie_research import MovieQueryResponse
from app.services.movie_data import (
    MovieDataError,
    MovieDataErrorCategory,
    MovieDataService,
)
from app.services.movie_tool_execution import (
    MovieExecutionUsage,
    MovieToolExecutionResult,
    MovieToolExecutionService,
    MovieTraceEvent,
)

MOVIE_PATH = "/api/v1/movie-research"
QUERY_PATH = "/api/v1/movie-research/query"
TEST_API_KEY = "key-of-the-test"
ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://tmdb.test"
TOKEN = "tmdb-test-token"
MODEL = "deepseek/deepseek-v4.1-flash-1214"
QUESTION = "Which film is about a hacker learning the truth?"
FINAL_TEXT = "The Matrix (1999) is about a hacker learning the truth."
SERVICE_UNAVAILABLE = {
    "code": "service_unavailable",
    "message": "Service temporarily unavailable",
}


def _response(body: dict, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=body)


def _raise_timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("secret upstream body")


def _raise_connect(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("secret upstream body")


@contextmanager
def _api(
    handler=None,
    *,
    service=None,
    send_key: bool = True,
) -> Iterator[tuple[TestClient, list[httpx.Request]]]:
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(api_key=TEST_API_KEY)
    calls: list[httpx.Request] = []

    if service is None:

        def respond(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            if handler is None:
                return _response({"results": []})
            return handler(request)

        http_client = httpx.Client(
            base_url=ORIGIN,
            timeout=5.0,
            headers={"Authorization": f"Bearer {TOKEN}"},
            transport=httpx.MockTransport(respond),
        )
        service = MovieDataService(http_client)

    application.dependency_overrides[get_movie_data_service] = lambda: service
    try:
        with TestClient(application) as client:
            if send_key:
                client.headers[API_KEY_HEADER_NAME] = TEST_API_KEY
            yield client, calls
    finally:
        service.close()


def test_a_search_sends_the_title_and_year_and_returns_ordered_candidates():
    results = {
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

    with _api(lambda request: _response(results)) as (client, calls):
        response = client.post(MOVIE_PATH, json={"title": "The Matrix", "year": 1999})

    assert response.status_code == 200
    body = response.json()
    assert body["items"] == [
        {
            "movie_id": 603,
            "title": "The Matrix",
            "release_date": "1999-03-31",
            "overview": "A hacker learns the truth.",
        },
        {
            "movie_id": 604,
            "title": "The Matrix Reloaded",
            "release_date": "2003-05-15",
            "overview": "Neo returns.",
        },
    ]
    assert len(calls) == 1
    request = calls[0]
    assert request.url.path == "/search/movie"
    assert dict(request.url.params)["query"] == "The Matrix"
    assert dict(request.url.params)["primary_release_year"] == "1999"
    assert request.headers["authorization"] == f"Bearer {TOKEN}"


def test_a_title_only_search_trims_the_title_and_omits_the_year_filter():
    with _api() as (client, calls):
        response = client.post(MOVIE_PATH, json={"title": "  The Matrix  "})

    assert response.status_code == 200
    assert response.json() == {"items": []}
    assert len(calls) == 1
    params = dict(calls[0].url.params)
    assert params["query"] == "The Matrix"
    assert "primary_release_year" not in params


def test_at_most_ten_candidates_are_returned_in_provider_order():
    items = [{"id": number, "title": f"Movie {number}"} for number in range(1, 13)]

    with _api(lambda request: _response({"results": items})) as (client, _):
        response = client.post(MOVIE_PATH, json={"title": "Movie"})

    assert response.status_code == 200
    candidates = response.json()["items"]
    assert [item["movie_id"] for item in candidates] == list(range(1, 11))


def test_absent_optional_facts_are_null():
    results = {
        "results": [
            {"id": 7, "title": "Unknown Film"},
            {"id": 8, "title": "Other", "release_date": "", "overview": ""},
        ]
    }

    with _api(lambda request: _response(results)) as (client, _):
        response = client.post(MOVIE_PATH, json={"title": "Film"})

    assert response.status_code == 200
    items = response.json()["items"]
    assert items[0] == {
        "movie_id": 7,
        "title": "Unknown Film",
        "release_date": None,
        "overview": None,
    }
    assert items[1]["release_date"] is None
    assert items[1]["overview"] is None


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="missing-title"),
        pytest.param({"title": ""}, id="empty-title"),
        pytest.param({"title": "   "}, id="blank-title"),
        pytest.param({"title": "a" * 256}, id="long-title"),
        pytest.param({"title": "The Matrix", "year": 999}, id="year-too-small"),
        pytest.param({"title": "The Matrix", "year": 10000}, id="year-too-large"),
        pytest.param({"title": "The Matrix", "year": "1999"}, id="year-not-an-integer"),
        pytest.param({"title": "The Matrix", "year": 1999.5}, id="year-fractional"),
        pytest.param({"title": "The Matrix", "year": True}, id="year-a-boolean"),
        pytest.param({"title": "The Matrix", "query": "The Matrix"}, id="extra-field"),
        pytest.param({"title": 42}, id="title-not-a-string"),
    ],
)
def test_an_invalid_body_answers_422_and_never_calls_movie_data(body):
    with _api() as (client, calls):
        response = client.post(MOVIE_PATH, json=body)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["message"] == "Request validation failed"
    assert error["details"]
    assert calls == []


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({}, id="missing"),
        pytest.param({API_KEY_HEADER_NAME: "not-the-key"}, id="wrong"),
    ],
)
def test_a_missing_or_wrong_key_answers_401_before_movie_data(headers):
    with _api(send_key=False) as (client, calls):
        response = client.post(MOVIE_PATH, json={"title": "The Matrix"}, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert calls == []


def test_a_body_that_is_not_json_answers_400_before_movie_data():
    with _api() as (client, calls):
        response = client.post(
            MOVIE_PATH,
            content="{not json",
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 400
    assert response.json()["error"] == {
        "code": "bad_request",
        "message": "Malformed request body",
    }
    assert calls == []


class _RaisingService:
    """A movie-data service that raises one chosen failure category."""

    def __init__(self, error: MovieDataError) -> None:
        self._error = error

    def search_movies(self, title: str, year: int | None = None) -> list[object]:
        raise self._error

    def close(self) -> None:
        pass


@pytest.mark.parametrize("category", list(MovieDataErrorCategory))
def test_every_movie_data_failure_category_answers_the_fixed_503(category):
    service = _RaisingService(MovieDataError(category))

    with _api(service=service) as (client, calls):
        response = client.post(MOVIE_PATH, json={"title": "The Matrix"})

    assert response.status_code == 503
    assert response.json() == {"error": SERVICE_UNAVAILABLE}
    assert calls == []


@pytest.mark.parametrize(
    "handler",
    [
        pytest.param(
            lambda request: _response({"status_message": "secret upstream body"}, 401),
            id="authentication",
        ),
        pytest.param(
            lambda request: _response({"status_message": "secret upstream body"}, 429),
            id="rate-limit",
        ),
        pytest.param(
            lambda request: _response({"status_message": "secret upstream body"}, 500),
            id="server-error",
        ),
        pytest.param(
            lambda request: _response({"status_message": "secret upstream body"}, 404),
            id="not-found",
        ),
        pytest.param(
            lambda request: httpx.Response(200, content=b"{not json"),
            id="malformed-json",
        ),
        pytest.param(
            lambda request: _response({"results": "not-a-list"}),
            id="malformed-payload",
        ),
        pytest.param(_raise_timeout, id="timeout"),
        pytest.param(_raise_connect, id="transport"),
    ],
)
def test_a_movie_data_failure_answers_the_fixed_503_without_leaking_details(handler):
    with _api(handler) as (client, calls):
        response = client.post(MOVIE_PATH, json={"title": "The Matrix"})

    assert response.status_code == 503
    assert response.json() == {"error": SERVICE_UNAVAILABLE}
    text = response.text
    assert "secret upstream body" not in text
    assert TOKEN not in text
    assert ORIGIN not in text
    assert "tmdb" not in text.lower()
    assert len(calls) == 1


def test_disabled_movie_data_answers_the_fixed_503():
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(api_key=TEST_API_KEY)

    with TestClient(application) as client:
        response = client.post(
            MOVIE_PATH,
            json={"title": "The Matrix"},
            headers={API_KEY_HEADER_NAME: TEST_API_KEY},
        )

    assert response.status_code == 503
    assert response.json() == {"error": SERVICE_UNAVAILABLE}


class _TrackingService:
    """A movie-data service that records whether it was closed."""

    def __init__(self, error: MovieDataError | None = None) -> None:
        self.closed = False
        self._error = error

    def search_movies(self, title: str, year: int | None = None) -> list[object]:
        if self._error is not None:
            raise self._error
        return []

    def close(self) -> None:
        self.closed = True


def _client_with_dependency(monkeypatch, service: _TrackingService) -> TestClient:
    monkeypatch.setattr(
        "app.api.v1.movie_research.create_movie_data_service",
        lambda settings: service,
    )
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(
        api_key=TEST_API_KEY,
        tmdb_enabled=True,
        tmdb_read_access_token="test-token",
    )
    return TestClient(application)


def test_the_dependency_closes_the_service_after_the_request(monkeypatch):
    service = _TrackingService()

    with _client_with_dependency(monkeypatch, service) as client:
        response = client.post(
            MOVIE_PATH,
            json={"title": "The Matrix"},
            headers={API_KEY_HEADER_NAME: TEST_API_KEY},
        )

    assert response.status_code == 200
    assert service.closed is True


def test_the_dependency_closes_the_service_after_a_failure(monkeypatch):
    service = _TrackingService(MovieDataError(MovieDataErrorCategory.TIMEOUT))

    with _client_with_dependency(monkeypatch, service) as client:
        response = client.post(
            MOVIE_PATH,
            json={"title": "The Matrix"},
            headers={API_KEY_HEADER_NAME: TEST_API_KEY},
        )

    assert response.status_code == 503
    assert service.closed is True


def test_the_movie_search_route_is_documented_in_openapi():
    application = create_app()

    schema = application.openapi()
    operation = schema["paths"]["/api/v1/movie-research"]["post"]
    request_ref = operation["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    response_ref = operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]

    assert request_ref.endswith("/MovieResearchRequest")
    assert response_ref.endswith("/MovieResearchResponse")
    schemas = schema["components"]["schemas"]
    assert set(schemas["MovieSummaryRead"]["properties"]) == {
        "movie_id",
        "title",
        "release_date",
        "overview",
    }


QUERY_RESULTS = {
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


def _tool_call(
    call_id: str = "call_1",
    name: str = "search_movies",
    arguments: str = '{"title":"The Matrix","year":1999}',
) -> LLMToolCall:
    return LLMToolCall(call_id=call_id, name=name, arguments=arguments)


def _tool_outcome(call: LLMToolCall, content: str = "") -> LLMResult:
    return LLMResult(
        content=content,
        provider="fake",
        duration_ms=10,
        actual_model=MODEL,
        usage=LLMUsage(input_tokens=20, output_tokens=5),
        finish_reason="tool_calls",
        tool_calls=(call,),
    )


def _direct_outcome(text: str = FINAL_TEXT) -> LLMResult:
    return LLMResult(content=text, provider="fake", duration_ms=4)


@contextmanager
def _query_api(outcomes, handler=None, *, send_key: bool = True):
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(api_key=TEST_API_KEY)
    calls: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if handler is None:
            return _response({"results": []})
        return handler(request)

    http_client = httpx.Client(
        base_url=ORIGIN,
        timeout=5.0,
        headers={"Authorization": f"Bearer {TOKEN}"},
        transport=httpx.MockTransport(respond),
    )
    provider = FakeLLMProvider(outcomes=outcomes)
    service = MovieToolExecutionService(provider, MovieDataService(http_client), model=MODEL)
    application.dependency_overrides[get_movie_tool_execution_service] = lambda: service
    try:
        with TestClient(application) as client:
            if send_key:
                client.headers[API_KEY_HEADER_NAME] = TEST_API_KEY
            yield client, provider, calls
    finally:
        service.close()


def _trace_shapes(trace: list[dict]) -> list[tuple[int, str, str, str | None]]:
    """Project a response trace onto its ordered safe shapes, without timings."""
    return [
        (event["sequence"], event["kind"], event["outcome"], event["tool_name"])
        for event in trace
    ]


def test_a_query_returns_the_grounded_answer_sources_trace_and_usage():
    call = _tool_call()
    outcomes = (_tool_outcome(call), _direct_outcome())

    with _query_api(
        outcomes, lambda request: _response(QUERY_RESULTS)
    ) as (client, provider, calls):
        response = client.post(QUERY_PATH, json={"query": f"  {QUESTION}  "})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == FINAL_TEXT
    assert body["sources"] == [
        {
            "tool": "search_movies",
            "movie_id": 603,
            "title": "The Matrix",
            "release_date": "1999-03-31",
        },
        {
            "tool": "search_movies",
            "movie_id": 604,
            "title": "The Matrix Reloaded",
            "release_date": "2003-05-15",
        },
    ]
    assert _trace_shapes(body["trace"]) == [
        (1, "request", "started", None),
        (2, "model", "completed", None),
        (3, "tool", "completed", "search_movies"),
        (4, "model", "completed", None),
        (5, "completion", "completed", None),
    ]
    assert body["trace"][0]["duration_ms"] is None
    for event in body["trace"][1:]:
        assert isinstance(event["duration_ms"], int)
        assert event["duration_ms"] >= 0
    usage = body["usage"]
    assert usage["model_calls"] == 2
    assert usage["tool_calls"] == 1
    assert usage["duration_ms"] >= 0
    assert usage["input_tokens"] is None
    assert usage["output_tokens"] is None
    assert len(calls) == 1
    assert len(provider.requests) == 2
    assert provider.requests[0].user_prompt == QUESTION


def test_a_query_reports_the_summed_usage_of_every_generation():
    call = _tool_call()
    final = LLMResult(
        content=FINAL_TEXT,
        provider="fake",
        duration_ms=4,
        usage=LLMUsage(input_tokens=7, output_tokens=30),
    )

    with _query_api(
        (_tool_outcome(call), final), lambda request: _response(QUERY_RESULTS)
    ) as (client, _, _):
        response = client.post(QUERY_PATH, json={"query": QUESTION})

    assert response.status_code == 200
    usage = response.json()["usage"]
    assert usage["model_calls"] == 2
    assert usage["tool_calls"] == 1
    assert usage["input_tokens"] == 20 + 7
    assert usage["output_tokens"] == 5 + 30
    assert usage["duration_ms"] >= 0


def test_a_direct_answer_returns_the_answer_with_empty_sources_and_no_tool_event():
    with _query_api((_direct_outcome("No lookup was needed."),)) as (client, _, calls):
        response = client.post(QUERY_PATH, json={"query": QUESTION})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "No lookup was needed."
    assert body["sources"] == []
    assert _trace_shapes(body["trace"]) == [
        (1, "request", "started", None),
        (2, "model", "completed", None),
        (3, "completion", "completed", None),
    ]
    usage = body["usage"]
    assert usage["model_calls"] == 1
    assert usage["tool_calls"] == 0
    assert usage["duration_ms"] >= 0
    assert calls == []


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="missing-query"),
        pytest.param({"query": ""}, id="empty-query"),
        pytest.param({"query": "   "}, id="blank-query"),
        pytest.param({"query": "a" * 501}, id="long-query"),
        pytest.param({"query": QUESTION, "title": "The Matrix"}, id="extra-field"),
        pytest.param({"query": 42}, id="query-not-a-string"),
        pytest.param({"query": [QUESTION]}, id="query-not-a-scalar"),
    ],
)
def test_an_invalid_query_answers_422_and_never_starts_an_execution(body):
    with _query_api((_direct_outcome(),)) as (client, provider, calls):
        response = client.post(QUERY_PATH, json=body)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["message"] == "Request validation failed"
    assert error["details"]
    assert provider.requests == []
    assert calls == []


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({}, id="missing"),
        pytest.param({API_KEY_HEADER_NAME: "not-the-key"}, id="wrong"),
    ],
)
def test_a_missing_or_wrong_key_answers_401_before_any_execution(headers):
    with _query_api((_direct_outcome(),), send_key=False) as (client, provider, calls):
        response = client.post(QUERY_PATH, json={"query": QUESTION}, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert provider.requests == []
    assert calls == []


def test_a_query_body_that_is_not_json_answers_400_before_any_execution():
    with _query_api((_direct_outcome(),)) as (client, provider, calls):
        response = client.post(
            QUERY_PATH,
            content="{not json",
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 400
    assert response.json()["error"] == {
        "code": "bad_request",
        "message": "Malformed request body",
    }
    assert provider.requests == []
    assert calls == []


def test_disabled_dependencies_answer_the_fixed_503():
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(api_key=TEST_API_KEY)

    with TestClient(application) as client:
        response = client.post(
            QUERY_PATH,
            json={"query": QUESTION},
            headers={API_KEY_HEADER_NAME: TEST_API_KEY},
        )

    assert response.status_code == 503
    assert response.json() == {"error": SERVICE_UNAVAILABLE}


def test_a_disabled_movie_data_with_an_enabled_llm_answers_the_fixed_503():
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(
        api_key=TEST_API_KEY,
        llm_enabled=True,
        llm_api_key="llm-test-key",
        tmdb_enabled=False,
        tmdb_read_access_token="",
    )

    with TestClient(application) as client:
        response = client.post(
            QUERY_PATH,
            json={"query": QUESTION},
            headers={API_KEY_HEADER_NAME: TEST_API_KEY},
        )

    assert response.status_code == 503
    assert response.json() == {"error": SERVICE_UNAVAILABLE}


@pytest.mark.parametrize("category", list(LLMErrorCategory))
def test_every_provider_failure_category_answers_the_fixed_503(category):
    with _query_api((category,)) as (client, _, calls):
        response = client.post(QUERY_PATH, json={"query": QUESTION})

    assert response.status_code == 503
    assert response.json() == {"error": SERVICE_UNAVAILABLE}
    assert calls == []


@pytest.mark.parametrize(
    ("outcomes", "expected_calls"),
    [
        pytest.param(
            (_tool_outcome(_tool_call(arguments='{"title":"","year":1999}')),),
            0,
            id="invalid-tool-call",
        ),
        pytest.param(
            (
                _tool_outcome(_tool_call("call_1")),
                _tool_outcome(_tool_call("call_2", arguments='{"title":"Reloaded"}')),
                _tool_outcome(_tool_call("call_3", arguments='{"title":"Revolutions"}')),
                _tool_outcome(_tool_call("call_4", arguments='{"title":"Animatrix"}')),
            ),
            3,
            id="exhausted-tool-call-budget",
        ),
    ],
)
def test_execution_failures_answer_the_fixed_503(outcomes, expected_calls):
    with _query_api(outcomes) as (client, _, calls):
        response = client.post(QUERY_PATH, json={"query": QUESTION})

    assert response.status_code == 503
    assert response.json() == {"error": SERVICE_UNAVAILABLE}
    assert len(calls) == expected_calls


def test_a_query_movie_data_failure_answers_the_fixed_503_without_leaking_details():
    call = _tool_call()
    outcomes = (_tool_outcome(call), _direct_outcome())

    with _query_api(
        outcomes,
        lambda request: _response({"status_message": "secret upstream body"}, 500),
    ) as (client, _, calls):
        response = client.post(QUERY_PATH, json={"query": QUESTION})

    assert response.status_code == 503
    assert response.json() == {"error": SERVICE_UNAVAILABLE}
    text = response.text
    assert "secret upstream body" not in text
    assert TOKEN not in text
    assert ORIGIN not in text
    assert "tmdb" not in text.lower()
    assert len(calls) == 1


class _TrackingExecutionService:
    """An execution service that records its runs and whether it was closed."""

    def __init__(self) -> None:
        self.closed = False
        self.executed: list[str] = []

    def execute(self, question: str) -> MovieToolExecutionResult:
        self.executed.append(question)
        return MovieToolExecutionResult(
            text=FINAL_TEXT,
            sources=(),
            trace=(
                MovieTraceEvent(sequence=1, kind="request", outcome="started", duration_ms=None),
                MovieTraceEvent(
                    sequence=2, kind="model", outcome="completed", duration_ms=3
                ),
                MovieTraceEvent(
                    sequence=3, kind="completion", outcome="completed", duration_ms=4
                ),
            ),
            usage=MovieExecutionUsage(
                duration_ms=4,
                model_calls=1,
                tool_calls=0,
                input_tokens=None,
                output_tokens=None,
            ),
        )

    def close(self) -> None:
        self.closed = True


def test_the_dependency_closes_the_execution_service_after_the_request(monkeypatch):
    service = _TrackingExecutionService()
    monkeypatch.setattr(
        "app.api.v1.movie_research.create_movie_tool_execution",
        lambda settings: service,
    )
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(
        api_key=TEST_API_KEY,
        llm_enabled=True,
        llm_api_key="llm-test-key",
        tmdb_enabled=True,
        tmdb_read_access_token="test-token",
    )

    with TestClient(application) as client:
        first = client.post(
            QUERY_PATH, json={"query": QUESTION}, headers={API_KEY_HEADER_NAME: TEST_API_KEY}
        )
        second = client.post(
            QUERY_PATH, json={"query": QUESTION}, headers={API_KEY_HEADER_NAME: TEST_API_KEY}
        )

    assert first.status_code == 200
    assert second.status_code == 200
    assert service.executed == [QUESTION, QUESTION]
    assert service.closed is True


def test_the_movie_query_route_is_documented_in_openapi():
    application = create_app()

    schema = application.openapi()
    query_operation = schema["paths"]["/api/v1/movie-research/query"]["post"]
    request_ref = query_operation["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    response_ref = query_operation["responses"]["200"]["content"]["application/json"]["schema"][
        "$ref"
    ]

    assert request_ref.endswith("/MovieQueryRequest")
    assert response_ref.endswith("/MovieQueryResponse")
    schemas = schema["components"]["schemas"]
    assert set(schemas["MovieQueryRequest"]["properties"]) == {"query"}
    assert set(schemas["MovieSourceRead"]["properties"]) == {
        "tool",
        "movie_id",
        "title",
        "release_date",
    }
    assert set(schemas["MovieTraceEventRead"]["properties"]) == {
        "sequence",
        "kind",
        "outcome",
        "duration_ms",
        "tool_name",
    }
    assert set(schemas["MovieUsageRead"]["properties"]) == {
        "duration_ms",
        "model_calls",
        "tool_calls",
        "input_tokens",
        "output_tokens",
    }
    assert set(schemas["MovieQueryResponse"]["properties"]) == {
        "answer",
        "sources",
        "trace",
        "usage",
    }
    search_operation = schema["paths"]["/api/v1/movie-research"]["post"]
    assert search_operation["requestBody"]["content"]["application/json"]["schema"]["$ref"] \
        .endswith("/MovieResearchRequest")
    assert search_operation["responses"]["200"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/MovieResearchResponse")


def test_the_published_query_example_matches_the_response_schema():
    document = (ROOT / "docs" / "api-contract.md").read_text(encoding="utf-8")
    section = document.split("### Movie answers", 1)[1]
    block = section.split("```json", 1)[1].split("```", 1)[0]
    example = json.loads(block)

    response = MovieQueryResponse.model_validate(example)

    assert response.answer == FINAL_TEXT
    assert [source.movie_id for source in response.sources] == [603, 604]
    assert [event.sequence for event in response.trace] == [1, 2, 3, 4, 5]
    assert [event.kind for event in response.trace] == [
        "request",
        "model",
        "tool",
        "model",
        "completion",
    ]
    assert response.trace[2].tool_name == "search_movies"
    assert response.usage.model_calls == 2
    assert response.usage.tool_calls == 1
    assert response.usage.input_tokens == 1436
    assert response.usage.output_tokens == 210
