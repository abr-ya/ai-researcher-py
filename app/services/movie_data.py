"""Internal movie-data access through the official TMDB API.

The service is the product-side boundary later Movie Research orchestration
calls: it validates inputs before any network I/O, makes exactly one
synchronous request per operation, and normalizes TMDB responses into
immutable values. A fact TMDB did not report stays unknown — ``None`` or an
empty collection — and is never fabricated; a corrupt item among the results
is a failure, not a silently skipped entry.

Failures are one typed exception with stable categories and fixed safe text:
upstream bodies, request URLs and the bearer token stay inside this module
and never reach a caller or a log line.
"""

import json
import math
from dataclasses import dataclass
from enum import Enum
from types import TracebackType
from typing import Self

import httpx

from app.core.config import Settings

MAX_RESULTS_PER_OPERATION = 10
_SEARCH_PATH = "/search/movie"
_DETAILS_PATH = "/movie/{movie_id}"
_SIMILAR_PATH = "/movie/{movie_id}/similar"
_LANGUAGE = "en-US"


class MovieDataErrorCategory(Enum):
    """The stable categories a movie-data failure is normalized into."""

    INVALID_INPUT = "invalid_input"
    NOT_FOUND = "not_found"
    AUTHENTICATION = "authentication"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    UNAVAILABLE = "unavailable"
    INVALID_RESPONSE = "invalid_response"


_ERROR_MESSAGES: dict[MovieDataErrorCategory, str] = {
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


class MovieDataError(Exception):
    """The safe, categorized failure of one movie-data operation.

    The exception carries the category and its fixed message only, so the
    text a caller logs can never contain an upstream body, a request URL or
    the bearer token.
    """

    category: MovieDataErrorCategory

    def __init__(self, category: MovieDataErrorCategory) -> None:
        self.category = category
        super().__init__(_ERROR_MESSAGES[category])


@dataclass(frozen=True, slots=True)
class MovieSummary:
    """One movie as TMDB reports it, with optional facts unknown when absent."""

    movie_id: int
    title: str
    release_date: str | None = None
    overview: str | None = None


@dataclass(frozen=True, slots=True)
class MovieDetails:
    """One film's reported facts, with every unsupported fact left out.

    A fact TMDB omitted stays ``None`` or an empty collection, while a valid
    explicit zero stays zero — a rating of nobody's votes is a fact, not an
    unknown. Directors come from the appended credits, and a film without a
    director credit has an empty list, never an invented name.
    """

    movie_id: int
    title: str
    release_date: str | None = None
    runtime: int | None = None
    rating: float | None = None
    vote_count: int | None = None
    overview: str | None = None
    genres: tuple[str, ...] = ()
    directors: tuple[str, ...] = ()


class MovieDataService:
    """Bounded access to TMDB search, details and similar-film results."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def search_movies(self, title: str, year: int | None = None) -> list[MovieSummary]:
        """Search films by title and optional year, preserving provider order.

        The input is checked before any network I/O, so a blank title or a
        year outside 1000–9999 can never reach TMDB. Several plausible
        matches stay several matches: the operation never picks one film for
        the caller.
        """
        cleaned_title = _required_search_title(title)
        if year is not None and not _is_valid_year(year):
            raise MovieDataError(MovieDataErrorCategory.INVALID_INPUT)

        params: dict[str, str] = {
            "query": cleaned_title,
            "include_adult": "false",
            "page": "1",
            "language": _LANGUAGE,
        }
        if year is not None:
            params["primary_release_year"] = str(year)

        payload = self._request_json(_SEARCH_PATH, params)
        return _summaries(payload)

    def get_movie_details(self, movie_id: int) -> MovieDetails:
        """Return one film's facts, with its directors from the appended credits.

        The identifier is checked before any network I/O, so a non-positive
        or non-integer identifier can never reach TMDB. One request carries
        both the details and the credits, an omitted fact stays unknown, and
        no director is invented for a film without a director credit.
        """
        identifier = _required_movie_id(movie_id)
        payload = self._request_json(
            _DETAILS_PATH.format(movie_id=identifier), {"append_to_response": "credits"}
        )
        return _details(payload)

    def get_similar_movies(self, movie_id: int) -> list[MovieSummary]:
        """Return the provider's similar-film suggestions for one film.

        The identifier is checked before any network I/O. The suggestions
        are the first ten entries of the first page in provider order —
        suggestions only, never claims of verified similarity.
        """
        identifier = _required_movie_id(movie_id)
        payload = self._request_json(_SIMILAR_PATH.format(movie_id=identifier), {"page": "1"})
        return _summaries(payload)

    def close(self) -> None:
        """Close the underlying network client without requiring a call."""
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def _request_json(self, path: str, params: dict[str, str]) -> object:
        """Make exactly one request and return its decoded JSON body.

        Every failure mode is normalized to a safe category: status codes and
        transport exceptions are mapped, and a body that is not valid JSON is
        an invalid response. No upstream detail leaves this method.
        """
        try:
            response = self._client.get(path, params=params)
        except httpx.TimeoutException:
            raise MovieDataError(MovieDataErrorCategory.TIMEOUT) from None
        except httpx.HTTPError:
            raise MovieDataError(MovieDataErrorCategory.UNAVAILABLE) from None

        status = response.status_code
        if status in (401, 403):
            raise MovieDataError(MovieDataErrorCategory.AUTHENTICATION)
        if status == 429:
            raise MovieDataError(MovieDataErrorCategory.RATE_LIMIT)
        if status == 404:
            raise MovieDataError(MovieDataErrorCategory.NOT_FOUND)
        if status != 200:
            raise MovieDataError(MovieDataErrorCategory.UNAVAILABLE)

        try:
            return response.json()
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
            raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE) from None


def create_movie_data_service(settings: Settings) -> MovieDataService:
    """Build the configured service, refusing before any client exists when disabled.

    The credential travels only into the ``Authorization`` header of the
    client, the origin is the validated fixed base URL, and the deadline of
    every request is the configured finite timeout.
    """
    if not settings.tmdb_enabled:
        raise MovieDataError(MovieDataErrorCategory.UNAVAILABLE)
    client = httpx.Client(
        base_url=settings.tmdb_base_url,
        timeout=settings.tmdb_timeout_seconds,
        headers={
            "Authorization": f"Bearer {settings.tmdb_read_access_token.get_secret_value()}"
        },
    )
    return MovieDataService(client)


def _required_search_title(title: object) -> str:
    """Return the trimmed title, rejecting anything blank before network I/O."""
    if not isinstance(title, str) or not title.strip():
        raise MovieDataError(MovieDataErrorCategory.INVALID_INPUT)
    return title.strip()


def _required_movie_id(movie_id: object) -> int:
    """Return a positive movie identifier, rejecting anything else before network I/O."""
    if isinstance(movie_id, bool) or not isinstance(movie_id, int) or movie_id <= 0:
        raise MovieDataError(MovieDataErrorCategory.INVALID_INPUT)
    return movie_id


def _is_valid_year(year: object) -> bool:
    """Report whether a year is an integer within 1000 through 9999."""
    if isinstance(year, bool) or not isinstance(year, int):
        return False
    return 1000 <= year <= 9999


def _summaries(payload: object) -> list[MovieSummary]:
    """Normalize one results page into at most ten summaries, in provider order.

    An absent collection is empty; a collection that is not a list, and an
    item without a usable identifier or title, are invalid responses — the
    first ten positions are inspected, and corruption among them is never
    silently skipped.
    """
    results = _collection(payload)
    summaries: list[MovieSummary] = []
    for item in results:
        if len(summaries) == MAX_RESULTS_PER_OPERATION:
            break
        summaries.append(_summary(item))
    return summaries


def _collection(payload: object) -> list[object]:
    """Return the results collection of a payload, which may be absent."""
    if not isinstance(payload, dict):
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    results = payload.get("results")
    if results is None:
        return []
    if not isinstance(results, list):
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    return results


def _summary(item: object) -> MovieSummary:
    """Turn one TMDB item into a summary, rejecting an unusable identity."""
    if not isinstance(item, dict):
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    movie_id = _positive_identifier(item.get("id"))
    title = _nonblank_text(item.get("title"))
    if movie_id is None or title is None:
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    return MovieSummary(
        movie_id=movie_id,
        title=title,
        release_date=_text_or_none(item.get("release_date")),
        overview=_text_or_none(item.get("overview")),
    )


def _positive_identifier(value: object) -> int | None:
    """Return the value as a positive identifier, or ``None`` when it is not one."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None
    return value


def _nonblank_text(value: object) -> str | None:
    """Return the value as nonblank text, or ``None`` when it is not usable."""
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _text_or_none(value: object) -> str | None:
    """Return optional text as-is when present, unknown when absent or blank."""
    return _nonblank_text(value)


def _details(payload: object) -> MovieDetails:
    """Turn one details payload into facts, rejecting an unusable identity."""
    if not isinstance(payload, dict):
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    movie_id = _positive_identifier(payload.get("id"))
    title = _nonblank_text(payload.get("title"))
    if movie_id is None or title is None:
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    return MovieDetails(
        movie_id=movie_id,
        title=title,
        release_date=_text_or_none(payload.get("release_date")),
        runtime=_count_or_none(payload.get("runtime")),
        rating=_rating_or_none(payload.get("vote_average")),
        vote_count=_count_or_none(payload.get("vote_count")),
        overview=_text_or_none(payload.get("overview")),
        genres=_genre_names(payload.get("genres")),
        directors=_director_names(payload.get("credits")),
    )


def _count_or_none(value: object) -> int | None:
    """Return an optional count as reported, keeping a valid zero and dropping the rest."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _rating_or_none(value: object) -> float | None:
    """Return an optional rating as reported, keeping a valid zero and dropping the rest."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
    ):
        return None
    return float(value)


def _genre_names(value: object) -> tuple[str, ...]:
    """Return genre names in provider order; an absent collection stays empty."""
    if value is None:
        return ()
    if not isinstance(value, list):
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    names: list[str] = []
    for entry in value:
        if not isinstance(entry, dict):
            raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
        name = _nonblank_text(entry.get("name"))
        if name is None:
            raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
        names.append(name)
    return tuple(names)


def _director_names(value: object) -> tuple[str, ...]:
    """Return the credited directors in provider order; no credit means none."""
    if value is None:
        return ()
    if not isinstance(value, dict):
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    crew = value.get("crew")
    if crew is None:
        return ()
    if not isinstance(crew, list):
        raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
    names: list[str] = []
    for entry in crew:
        if not isinstance(entry, dict):
            raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
        if entry.get("job") != "Director":
            continue
        name = _nonblank_text(entry.get("name"))
        if name is None:
            raise MovieDataError(MovieDataErrorCategory.INVALID_RESPONSE)
        names.append(name)
    return tuple(names)
