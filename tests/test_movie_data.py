"""Tests of the movie-data service through a mocked HTTP transport.

No test reaches TMDB. The service runs for real — it validates its inputs, builds the
request and normalizes the answer — while ``httpx.MockTransport`` supplies the HTTP
responses, so the bearer header, the fixed origin, the single attempt and the safe
failure categories are verified against the client library production uses. No live
credential is involved: the token of the tests never leaves this file.
"""

import httpx
import pytest

from app.core.config import Settings
from app.services.movie_data import (
    MAX_RESULTS_PER_OPERATION,
    MovieDataError,
    MovieDataErrorCategory,
    MovieDataService,
    MovieDetails,
    MovieSummary,
    create_movie_data_service,
)

ORIGIN = "https://api.themoviedb.org/3"
TOKEN = "tmdb-read-token-of-the-test"
UPSTREAM_SECRET = "upstream-body-secret-should-not-leak"
TIMEOUT_SECONDS = 4.5
SAFE_MESSAGES = {
    MovieDataErrorCategory.INVALID_INPUT: "The movie data request is invalid",
    MovieDataErrorCategory.NOT_FOUND: "The requested movie was not found",
    MovieDataErrorCategory.AUTHENTICATION: (
        "The movie data provider rejected the configured credential"
    ),
    MovieDataErrorCategory.RATE_LIMIT: (
        "The movie data provider refused the call because of rate limiting"
    ),
    MovieDataErrorCategory.TIMEOUT: "The movie data provider did not answer in time",
    MovieDataErrorCategory.UNAVAILABLE: "The movie data provider is unavailable",
    MovieDataErrorCategory.INVALID_RESPONSE: (
        "The movie data provider returned a response that cannot be used"
    ),
}


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "tmdb_enabled": True,
        "tmdb_base_url": ORIGIN,
        "tmdb_read_access_token": TOKEN,
        "tmdb_timeout_seconds": TIMEOUT_SECONDS,
    }
    values.update(overrides)
    return Settings(**values)


def _service(handler) -> tuple[MovieDataService, list[httpx.Request], httpx.Client]:
    """The service over a mocked transport, recording every request it makes."""
    calls: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    http_client = httpx.Client(
        base_url=ORIGIN,
        timeout=TIMEOUT_SECONDS,
        headers={"Authorization": f"Bearer {TOKEN}"},
        transport=httpx.MockTransport(respond),
    )
    return MovieDataService(http_client), calls, http_client


def _factory_service(
    handler, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> tuple[MovieDataService, list[httpx.Request]]:
    """The factory-built service, with the client it creates sent through a mocked transport."""
    calls: list[httpx.Request] = []
    created: dict[str, object] = {}

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    real_client = httpx.Client

    def mocked_client(**kwargs: object) -> httpx.Client:
        created.update(kwargs)
        return real_client(transport=httpx.MockTransport(respond), **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "Client", mocked_client)
    service = create_movie_data_service(settings)
    assert created["base_url"] == ORIGIN
    assert created["timeout"] == TIMEOUT_SECONDS
    return service, calls


def _json_response(body: dict, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=body)


def _search_body(*items: object) -> dict:
    return {"page": 1, "total_results": len(items), "results": list(items)}


def _item(movie_id: object, title: object, **extra: object) -> dict:
    return {"id": movie_id, "title": title, **extra}


def _failure(handler) -> MovieDataError:
    """The failure of one search over the mocked transport, with the client closed."""
    service, calls, http_client = _service(handler)
    try:
        service.search_movies("The Matrix")
    except MovieDataError as error:
        return error
    finally:
        service.close()
    raise AssertionError("the search was expected to fail")


def _details_failure(handler) -> MovieDataError:
    """The failure of one details lookup over the mocked transport, client closed."""
    service, _, http_client = _service(handler)
    try:
        service.get_movie_details(603)
    except MovieDataError as error:
        return error
    finally:
        service.close()
    raise AssertionError("the details lookup was expected to fail")


def _details_body(**overrides: object) -> dict:
    body: dict = {
        "id": 603,
        "title": "The Matrix",
        "release_date": "1999-03-31",
        "runtime": 136,
        "vote_average": 8.2,
        "vote_count": 25000,
        "overview": "A hacker…",
        "genres": [{"id": 28, "name": "Action"}, {"id": 878, "name": "Science Fiction"}],
        "credits": {
            "crew": [
                {"id": 933, "name": "Lana Wachowski", "job": "Director"},
                {"id": 934, "name": "Lilly Wachowski", "job": "Director"},
                {"id": 933, "name": "Lana Wachowski", "job": "Writer"},
            ]
        },
    }
    body.update(overrides)
    return body


def _without(body: dict, *keys: str) -> dict:
    """One details body with the named facts unavailable."""
    return {key: value for key, value in body.items() if key not in keys}


# The safe boundary of every request


def test_every_failure_category_has_one_fixed_safe_message():
    for category, message in SAFE_MESSAGES.items():
        assert str(MovieDataError(category)) == message

    assert "tmdb" not in "".join(SAFE_MESSAGES.values()).lower()
    assert "themoviedb" not in "".join(SAFE_MESSAGES.values()).lower()


def test_disabled_access_fails_before_any_client_exists(monkeypatch):
    def forbidden_client(*args: object, **kwargs: object) -> httpx.Client:
        raise AssertionError("no network client may be created while access is disabled")

    monkeypatch.setattr(httpx, "Client", forbidden_client)

    with pytest.raises(MovieDataError) as error:
        create_movie_data_service(Settings())

    assert error.value.category is MovieDataErrorCategory.UNAVAILABLE


def test_the_factory_builds_a_service_from_the_validated_settings(monkeypatch):
    service, calls = _factory_service(
        lambda request: _json_response(_search_body(_item(603, "The Matrix"))),
        _settings(),
        monkeypatch,
    )

    summaries = service.search_movies("The Matrix")
    service.close()

    assert [summary.movie_id for summary in summaries] == [603]
    assert len(calls) == 1
    assert calls[0].headers["Authorization"] == f"Bearer {TOKEN}"


def test_a_search_uses_the_exact_official_path_and_fixed_query():
    service, calls, http_client = _service(
        lambda request: _json_response(_search_body(_item(603, "The Matrix")))
    )

    service.search_movies("The Matrix")
    service.close()

    assert len(calls) == 1
    assert calls[0].url.host == "api.themoviedb.org"
    assert calls[0].url.path == "/3/search/movie"
    assert dict(calls[0].url.params) == {
        "query": "The Matrix",
        "include_adult": "false",
        "page": "1",
        "language": "en-US",
    }


@pytest.mark.parametrize("status", [401, 403])
def test_a_rejected_credential_is_a_safe_authentication_failure(status):
    error = _failure(lambda request: _json_response({"error": UPSTREAM_SECRET}, status))

    assert error.category is MovieDataErrorCategory.AUTHENTICATION


def test_a_rate_limited_call_fails_safely_after_exactly_one_attempt():
    service, calls, http_client = _service(
        lambda request: _json_response({"error": UPSTREAM_SECRET}, 429)
    )

    with pytest.raises(MovieDataError) as error:
        service.search_movies("The Matrix")
    service.close()

    assert error.value.category is MovieDataErrorCategory.RATE_LIMIT
    assert len(calls) == 1


def test_an_unanswered_movie_is_a_safe_not_found_failure():
    error = _failure(lambda request: _json_response({"error": UPSTREAM_SECRET}, 404))

    assert error.category is MovieDataErrorCategory.NOT_FOUND


@pytest.mark.parametrize("status", [400, 500, 503])
def test_a_server_or_transport_level_failure_is_a_safe_unavailable(status):
    error = _failure(lambda request: _json_response({"error": UPSTREAM_SECRET}, status))

    assert error.category is MovieDataErrorCategory.UNAVAILABLE


def test_a_server_failure_is_tried_exactly_once():
    service, calls, http_client = _service(
        lambda request: _json_response({"error": UPSTREAM_SECRET}, 503)
    )

    with pytest.raises(MovieDataError) as error:
        service.search_movies("The Matrix")
    service.close()

    assert error.value.category is MovieDataErrorCategory.UNAVAILABLE
    assert len(calls) == 1


def test_a_timed_out_call_is_a_safe_timeout_failure():
    def timed_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("the mocked read timed out")

    error = _failure(timed_out)

    assert error.category is MovieDataErrorCategory.TIMEOUT


def test_a_broken_connection_is_a_safe_unavailable_failure():
    def unreachable(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("the mocked connection failed")

    error = _failure(unreachable)

    assert error.category is MovieDataErrorCategory.UNAVAILABLE


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (401, MovieDataErrorCategory.AUTHENTICATION),
        (403, MovieDataErrorCategory.AUTHENTICATION),
        (404, MovieDataErrorCategory.NOT_FOUND),
        (429, MovieDataErrorCategory.RATE_LIMIT),
        (500, MovieDataErrorCategory.UNAVAILABLE),
        (503, MovieDataErrorCategory.UNAVAILABLE),
    ],
)
def test_a_failure_never_leaks_the_token_or_the_upstream_body(status, category):
    error = _failure(
        lambda request: _json_response(
            {"error": f"{UPSTREAM_SECRET} {TOKEN}", "token": TOKEN}, status
        )
    )

    assert str(error) == SAFE_MESSAGES[category]
    assert TOKEN not in str(error)
    assert UPSTREAM_SECRET not in str(error)


# The search operation


def test_a_title_and_year_search_returns_normalized_summaries():
    service, calls, http_client = _service(
        lambda request: _json_response(
            _search_body(
                _item(603, "The Matrix", release_date="1999-03-31", overview="A hacker…"),
                _item(696374, "The Matrix Resurrections", release_date="2021-12-22"),
            )
        )
    )

    summaries = service.search_movies("The Matrix", 1999)
    service.close()

    assert summaries == [
        MovieSummary(
            movie_id=603,
            title="The Matrix",
            release_date="1999-03-31",
            overview="A hacker…",
        ),
        MovieSummary(
            movie_id=696374,
            title="The Matrix Resurrections",
            release_date="2021-12-22",
        ),
    ]
    assert len(calls) == 1
    assert dict(calls[0].url.params)["primary_release_year"] == "1999"


def test_the_title_is_trimmed_before_the_request():
    service, calls, http_client = _service(
        lambda request: _json_response(_search_body(_item(603, "The Matrix")))
    )

    service.search_movies("  The Matrix  ")
    service.close()

    assert dict(calls[0].url.params)["query"] == "The Matrix"


def test_several_plausible_matches_stay_in_provider_order():
    service, _, http_client = _service(
        lambda request: _json_response(
            _search_body(
                _item(696374, "The Matrix Resurrections"),
                _item(603, "The Matrix"),
                _item(301528, "The Matrix Reloaded"),
            )
        )
    )

    summaries = service.search_movies("The Matrix")
    service.close()

    assert [summary.title for summary in summaries] == [
        "The Matrix Resurrections",
        "The Matrix",
        "The Matrix Reloaded",
    ]


def test_no_match_returns_an_empty_collection():
    service, _, http_client = _service(lambda request: _json_response(_search_body()))

    summaries = service.search_movies("A film that does not exist")
    service.close()

    assert summaries == []


def test_an_absent_results_collection_is_empty():
    service, _, http_client = _service(lambda request: _json_response({"page": 1}))

    summaries = service.search_movies("The Matrix")
    service.close()

    assert summaries == []


def test_optional_facts_stay_unknown_when_absent():
    service, _, http_client = _service(
        lambda request: _json_response(
            _search_body(_item(603, "The Matrix"), _item(1, "Known", overview="   "))
        )
    )

    summaries = service.search_movies("The Matrix")
    service.close()

    assert summaries[0].release_date is None
    assert summaries[0].overview is None
    assert summaries[1].overview is None


def test_more_than_ten_results_are_capped_at_ten_in_provider_order():
    items = [_item(index, f"Film {index}") for index in range(1, 13)]
    service, _, http_client = _service(lambda request: _json_response(_search_body(*items)))

    summaries = service.search_movies("Film")
    service.close()

    assert MAX_RESULTS_PER_OPERATION == 10
    assert [summary.movie_id for summary in summaries] == list(range(1, 11))


def test_a_corrupt_item_within_the_first_ten_is_a_failure():
    service, _, http_client = _service(
        lambda request: _json_response(
            _search_body(_item(603, "The Matrix"), _item(None, "No identifier"))
        )
    )

    with pytest.raises(MovieDataError) as error:
        service.search_movies("The Matrix")
    service.close()

    assert error.value.category is MovieDataErrorCategory.INVALID_RESPONSE


def test_an_entry_beyond_the_first_ten_is_not_inspected():
    items = [_item(index, f"Film {index}") for index in range(1, 11)]
    items.append({"title": "No identifier beyond the cap"})
    service, _, http_client = _service(lambda request: _json_response(_search_body(*items)))

    summaries = service.search_movies("Film")
    service.close()

    assert len(summaries) == 10


@pytest.mark.parametrize("title", ["", "   ", None, 42])
def test_a_title_without_usable_text_is_rejected_before_network_io(title):
    service, calls, http_client = _service(
        lambda request: _json_response(_search_body(_item(603, "The Matrix")))
    )

    with pytest.raises(MovieDataError) as error:
        service.search_movies(title)
    service.close()

    assert error.value.category is MovieDataErrorCategory.INVALID_INPUT
    assert calls == []


@pytest.mark.parametrize("year", [999, 10000, "1999", 4.5, True])
def test_a_year_outside_1000_through_9999_is_rejected_before_network_io(year):
    service, calls, http_client = _service(
        lambda request: _json_response(_search_body(_item(603, "The Matrix")))
    )

    with pytest.raises(MovieDataError) as error:
        service.search_movies("The Matrix", year)
    service.close()

    assert error.value.category is MovieDataErrorCategory.INVALID_INPUT
    assert calls == []


def test_a_body_that_is_not_json_is_a_safe_invalid_response():
    error = _failure(lambda request: httpx.Response(200, text="not-json{"))

    assert error.category is MovieDataErrorCategory.INVALID_RESPONSE


def test_a_results_collection_that_is_not_a_list_is_a_safe_invalid_response():
    error = _failure(lambda request: _json_response({"results": "not-a-list"}))

    assert error.category is MovieDataErrorCategory.INVALID_RESPONSE


@pytest.mark.parametrize(
    "item",
    [
        "not-a-dict",
        {"title": "No identifier"},
        {"id": 603},
        {"id": 0, "title": "Zero"},
        {"id": -1, "title": "Negative"},
        {"id": 603, "title": "   "},
        {"id": True, "title": "Boolean identifier"},
    ],
)
def test_an_item_without_a_usable_identity_is_a_safe_invalid_response(item):
    service, _, http_client = _service(
        lambda request: _json_response(_search_body(item))
    )

    with pytest.raises(MovieDataError) as error:
        service.search_movies("The Matrix")
    service.close()

    assert error.value.category is MovieDataErrorCategory.INVALID_RESPONSE

# The details operation


def test_complete_details_are_normalized_with_their_directors():
    service, calls, http_client = _service(
        lambda request: _json_response(_details_body())
    )

    details = service.get_movie_details(603)
    service.close()

    assert details == MovieDetails(
        movie_id=603,
        title="The Matrix",
        release_date="1999-03-31",
        runtime=136,
        rating=8.2,
        vote_count=25000,
        overview="A hacker…",
        genres=("Action", "Science Fiction"),
        directors=("Lana Wachowski", "Lilly Wachowski"),
    )
    assert len(calls) == 1
    assert calls[0].url.path == "/3/movie/603"
    assert dict(calls[0].url.params) == {"append_to_response": "credits"}


def test_partial_details_keep_facts_unknown_and_directors_empty():
    service, _, http_client = _service(
        lambda request: _json_response(
            _without(
                _details_body(),
                "release_date",
                "runtime",
                "vote_average",
                "vote_count",
                "overview",
                "genres",
                "credits",
            )
        )
    )

    details = service.get_movie_details(603)
    service.close()

    assert details.movie_id == 603
    assert details.title == "The Matrix"
    assert details.release_date is None
    assert details.runtime is None
    assert details.rating is None
    assert details.vote_count is None
    assert details.overview is None
    assert details.genres == ()
    assert details.directors == ()


def test_credits_without_a_director_credit_leave_the_list_empty():
    service, _, http_client = _service(
        lambda request: _json_response(
            _details_body(
                credits={"crew": [{"id": 933, "name": "Lana Wachowski", "job": "Writer"}]}
            )
        )
    )

    details = service.get_movie_details(603)
    service.close()

    assert details.directors == ()


def test_an_explicit_zero_stays_zero_rather_than_unknown():
    service, _, http_client = _service(
        lambda request: _json_response(
            _details_body(runtime=0, vote_average=0.0, vote_count=0)
        )
    )

    details = service.get_movie_details(603)
    service.close()

    assert details.runtime == 0
    assert details.rating == 0.0
    assert details.vote_count == 0


def test_optional_facts_of_an_unusable_type_stay_unknown():
    service, _, http_client = _service(
        lambda request: _json_response(
            _details_body(runtime="136", vote_average="8.2", vote_count=25000.5)
        )
    )

    details = service.get_movie_details(603)
    service.close()

    assert details.runtime is None
    assert details.rating is None
    assert details.vote_count is None


@pytest.mark.parametrize("movie_id", [0, -1, "603", None, True])
def test_an_invalid_movie_identifier_for_details_is_rejected_before_network_io(movie_id):
    service, calls, http_client = _service(
        lambda request: _json_response(_details_body())
    )

    with pytest.raises(MovieDataError) as error:
        service.get_movie_details(movie_id)
    service.close()

    assert error.value.category is MovieDataErrorCategory.INVALID_INPUT
    assert calls == []


def test_a_missing_film_is_a_safe_not_found_failure():
    error = _details_failure(
        lambda request: _json_response({"error": UPSTREAM_SECRET}, 404)
    )

    assert error.category is MovieDataErrorCategory.NOT_FOUND


def test_a_details_failure_is_tried_exactly_once():
    service, calls, http_client = _service(
        lambda request: _json_response({"error": UPSTREAM_SECRET}, 429)
    )

    with pytest.raises(MovieDataError) as error:
        service.get_movie_details(603)
    service.close()

    assert error.value.category is MovieDataErrorCategory.RATE_LIMIT
    assert len(calls) == 1


@pytest.mark.parametrize(
    "body",
    [
        "not-a-dict",
        _without(_details_body(), "id"),
        _details_body(id=0),
        _details_body(title="   "),
    ],
)
def test_details_without_a_usable_identity_are_a_safe_invalid_response(body):
    error = _details_failure(lambda request: _json_response(body))

    assert error.category is MovieDataErrorCategory.INVALID_RESPONSE


@pytest.mark.parametrize(
    "body",
    [
        _details_body(genres="not-a-list"),
        _details_body(genres=["not-a-dict"]),
        _details_body(genres=[{"id": 28}]),
    ],
)
def test_a_corrupt_genres_collection_is_a_safe_invalid_response(body):
    error = _details_failure(lambda request: _json_response(body))

    assert error.category is MovieDataErrorCategory.INVALID_RESPONSE


@pytest.mark.parametrize(
    "credits",
    [
        "not-a-dict",
        {"crew": "not-a-list"},
        {"crew": ["not-a-dict"]},
        {"crew": [{"id": 933, "job": "Director"}]},
    ],
)
def test_corrupt_credits_are_a_safe_invalid_response(credits):
    error = _details_failure(
        lambda request: _json_response(_details_body(credits=credits))
    )

    assert error.category is MovieDataErrorCategory.INVALID_RESPONSE


# The similar-film operation


def test_similar_candidates_are_returned_in_provider_order():
    service, calls, http_client = _service(
        lambda request: _json_response(
            _search_body(
                _item(11, "Star Wars", release_date="1977-05-25"),
                _item(603, "The Matrix", overview="A hacker…"),
                _item(68718, "Inception"),
            )
        )
    )

    summaries = service.get_similar_movies(603)
    service.close()

    assert summaries == [
        MovieSummary(movie_id=11, title="Star Wars", release_date="1977-05-25"),
        MovieSummary(movie_id=603, title="The Matrix", overview="A hacker…"),
        MovieSummary(movie_id=68718, title="Inception"),
    ]
    assert len(calls) == 1
    assert calls[0].url.path == "/3/movie/603/similar"
    assert dict(calls[0].url.params) == {"page": "1"}


def test_no_similar_candidates_returns_an_empty_collection():
    service, _, http_client = _service(lambda request: _json_response(_search_body()))

    summaries = service.get_similar_movies(603)
    service.close()

    assert summaries == []


def test_similar_candidates_are_capped_at_ten_in_provider_order():
    items = [_item(index, f"Film {index}") for index in range(1, 13)]
    service, _, http_client = _service(lambda request: _json_response(_search_body(*items)))

    summaries = service.get_similar_movies(603)
    service.close()

    assert [summary.movie_id for summary in summaries] == list(range(1, 11))


@pytest.mark.parametrize("movie_id", [0, -1, "603", None, True])
def test_an_invalid_movie_identifier_for_similar_is_rejected_before_network_io(movie_id):
    service, calls, http_client = _service(
        lambda request: _json_response(_search_body(_item(603, "The Matrix")))
    )

    with pytest.raises(MovieDataError) as error:
        service.get_similar_movies(movie_id)
    service.close()

    assert error.value.category is MovieDataErrorCategory.INVALID_INPUT
    assert calls == []


def test_a_corrupt_similar_item_is_a_safe_invalid_response():
    service, _, http_client = _service(
        lambda request: _json_response(_search_body(_item(603, "The Matrix"), "not-a-dict"))
    )

    with pytest.raises(MovieDataError) as error:
        service.get_similar_movies(603)
    service.close()

    assert error.value.category is MovieDataErrorCategory.INVALID_RESPONSE


def test_a_similar_failure_is_tried_exactly_once():
    service, calls, http_client = _service(
        lambda request: _json_response({"error": UPSTREAM_SECRET}, 500)
    )

    with pytest.raises(MovieDataError) as error:
        service.get_similar_movies(603)
    service.close()

    assert error.value.category is MovieDataErrorCategory.UNAVAILABLE
    assert len(calls) == 1
