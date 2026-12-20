"""Bounded execution of model-selected Movie Data tools.

The model selects at most one tool call per generation from the three approved
tools — ``search_movies``, ``get_movie_details`` and ``get_similar_movies`` —
and the server decides what may run: the raw arguments are untrusted input
validated against the fixed schema before any TMDB request, one call runs per
generation, and every exchange stays inside the agreed budgets (at most four
generations, three executed tool calls and 45 seconds of wall clock). Each
verified result travels back to the model under the same call identifier, and
the loop ends with the final text plus the sources — one entry per movie the
executed tools actually returned, built programmatically so no invented film
can enter them.
"""

import json
from dataclasses import dataclass
from enum import Enum
from time import monotonic
from types import TracebackType
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from app.core.config import Settings
from app.core.llm import (
    LLMAssistantToolCalls,
    LLMErrorCategory,
    LLMProvider,
    LLMProviderError,
    LLMRequest,
    LLMToolCall,
    LLMToolDefinition,
    LLMToolResult,
)
from app.core.llm_polza import create_llm_provider
from app.services.movie_data import (
    MovieDataService,
    MovieDetails,
    MovieSummary,
    create_movie_data_service,
)

SEARCH_MOVIES_TOOL_NAME = "search_movies"
GET_MOVIE_DETAILS_TOOL_NAME = "get_movie_details"
GET_SIMILAR_MOVIES_TOOL_NAME = "get_similar_movies"
MAX_QUESTION_LENGTH = 500
MAX_ARGUMENT_BYTES = 4096
TITLE_MAX_LENGTH = 255
YEAR_MIN = 1000
YEAR_MAX = 9999
TITLE_SNIPPET_LENGTH = 200
OVERVIEW_SNIPPET_LENGTH = 500
MAX_LIST_ITEMS = 10
MAX_OUTPUT_TOKENS = 500
MAX_LLM_TIMEOUT_SECONDS = 10.0
MAX_TMDB_TIMEOUT_SECONDS = 5.0
MAX_GENERATIONS = 4
MAX_TOOL_CALLS = 3
EXECUTION_DEADLINE_SECONDS = 45.0

SYSTEM_INSTRUCTION = (
    "You help answer questions about films using the provided movie tools: search_movies "
    "to find films by title, get_movie_details for one film's facts, and get_similar_movies "
    "for similar-film suggestions. Answer in the language of the question. Use only the "
    "facts the tools returned: do not invent films, titles, identifiers, facts or links, "
    "and state unknown facts as unknown. Explain at most three similar films. Compare at "
    "most two films, and only from retrieved facts. Link only the movie identifiers the "
    "tools returned. Select at most one tool call per response, or answer directly with "
    "final text when no lookup is needed."
)

SEARCH_MOVIES_TOOL = LLMToolDefinition(
    name=SEARCH_MOVIES_TOOL_NAME,
    description="Search films by title, with an optional release year.",
    parameters={
        "type": "object",
        "properties": {
            "title": {"type": "string", "minLength": 1, "maxLength": TITLE_MAX_LENGTH},
            "year": {"type": "integer", "minimum": YEAR_MIN, "maximum": YEAR_MAX},
        },
        "required": ["title"],
        "additionalProperties": False,
    },
)
GET_MOVIE_DETAILS_TOOL = LLMToolDefinition(
    name=GET_MOVIE_DETAILS_TOOL_NAME,
    description="Get one film's reported facts by its movie identifier.",
    parameters={
        "type": "object",
        "properties": {"movie_id": {"type": "integer", "minimum": 1}},
        "required": ["movie_id"],
        "additionalProperties": False,
    },
)
GET_SIMILAR_MOVIES_TOOL = LLMToolDefinition(
    name=GET_SIMILAR_MOVIES_TOOL_NAME,
    description="Get similar-film suggestions for one movie identifier.",
    parameters={
        "type": "object",
        "properties": {"movie_id": {"type": "integer", "minimum": 1}},
        "required": ["movie_id"],
        "additionalProperties": False,
    },
)
MOVIE_TOOLS = (SEARCH_MOVIES_TOOL, GET_MOVIE_DETAILS_TOOL, GET_SIMILAR_MOVIES_TOOL)
_TOOL_NAMES = frozenset(
    {SEARCH_MOVIES_TOOL_NAME, GET_MOVIE_DETAILS_TOOL_NAME, GET_SIMILAR_MOVIES_TOOL_NAME}
)


class MovieToolExecutionErrorCategory(Enum):
    """The stable categories an execution failure is normalized into."""

    INVALID_QUESTION = "invalid_question"
    INVALID_TOOL_CALL = "invalid_tool_call"
    LIMIT_REACHED = "limit_reached"


_ERROR_MESSAGES: dict[MovieToolExecutionErrorCategory, str] = {
    MovieToolExecutionErrorCategory.INVALID_QUESTION: "The movie research question is invalid",
    MovieToolExecutionErrorCategory.INVALID_TOOL_CALL: (
        "The model selected an invalid movie tool call"
    ),
    MovieToolExecutionErrorCategory.LIMIT_REACHED: (
        "The movie research execution limit was reached"
    ),
}


class MovieToolExecutionError(Exception):
    """The safe, categorized failure of one movie tool execution."""

    category: MovieToolExecutionErrorCategory

    def __init__(self, category: MovieToolExecutionErrorCategory) -> None:
        self.category = category
        super().__init__(_ERROR_MESSAGES[category])


@dataclass(frozen=True, slots=True)
class MovieToolSource:
    """One movie an executed tool actually returned, in execution order."""

    tool: str
    movie_id: int
    title: str
    release_date: str | None = None


@dataclass(frozen=True, slots=True)
class MovieToolExecutionResult:
    """The final model text plus the sources of every observed movie fact."""

    text: str
    sources: tuple[MovieToolSource, ...] = ()


class _MovieSearchArguments(BaseModel):
    """Strict schema of the model's raw arguments for ``search_movies``."""

    model_config = ConfigDict(extra="forbid", strict=True)

    title: str
    year: int | None = Field(default=None, ge=YEAR_MIN, le=YEAR_MAX)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("title must not be blank")
        if len(cleaned) > TITLE_MAX_LENGTH:
            raise ValueError(f"title must be at most {TITLE_MAX_LENGTH} characters")
        return cleaned

    @model_validator(mode="after")
    def _reject_explicit_null_year(self) -> "_MovieSearchArguments":
        if "year" in self.model_fields_set and self.year is None:
            raise ValueError("year must be an integer between 1000 and 9999")
        return self


class _MovieIdArguments(BaseModel):
    """Strict schema of the model's raw arguments for the identifier tools."""

    model_config = ConfigDict(extra="forbid", strict=True)

    movie_id: int = Field(ge=1)


class MovieToolExecutionService:
    """Runs the bounded, server-controlled loop of model tool calls."""

    def __init__(
        self,
        provider: LLMProvider,
        movie_data: MovieDataService,
        *,
        model: str,
        max_output_tokens: int = MAX_OUTPUT_TOKENS,
        temperature: float | None = None,
    ) -> None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")
        if isinstance(max_output_tokens, bool) or not isinstance(max_output_tokens, int):
            raise ValueError("max_output_tokens must be a positive integer")
        if max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be a positive integer")
        self._provider = provider
        self._movie_data = movie_data
        self._model = model
        self._max_output_tokens = min(max_output_tokens, MAX_OUTPUT_TOKENS)
        self._temperature = temperature

    def execute(self, question: str) -> MovieToolExecutionResult:
        """Answer directly or after validated tool rounds, within the budgets.

        The loop repeats one exchange — a generation that selects at most one
        call, its validation and execution, then the correlated continuation —
        until the model returns usable final text or a budget is exhausted.
        Every budget check happens before the external call it guards, so an
        exhausted request never starts a call it cannot finish.
        """
        cleaned_question = _clean_question(question)
        deadline = monotonic() + EXECUTION_DEADLINE_SECONDS
        generations = 0
        executed_calls = 0
        sources: list[MovieToolSource] = []
        continuation: list[LLMAssistantToolCalls | LLMToolResult] = []
        while True:
            if generations >= MAX_GENERATIONS:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            if deadline - monotonic() < MAX_LLM_TIMEOUT_SECONDS:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            response = self._provider.generate(
                self._request(cleaned_question, continuation=tuple(continuation))
            )
            generations += 1
            if not response.tool_calls:
                return MovieToolExecutionResult(
                    text=_usable_text(response.content), sources=tuple(sources)
                )
            if len(response.tool_calls) > 1:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            if executed_calls >= MAX_TOOL_CALLS:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            call = response.tool_calls[0]
            if deadline - monotonic() < MAX_TMDB_TIMEOUT_SECONDS:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            payload, call_sources = self._execute_call(call)
            executed_calls += 1
            sources.extend(call_sources)
            continuation.append(
                LLMAssistantToolCalls(tool_calls=(call,), content=response.content)
            )
            continuation.append(LLMToolResult(call_id=call.call_id, content=payload))

    def _execute_call(
        self, call: LLMToolCall
    ) -> tuple[str, tuple[MovieToolSource, ...]]:
        """Validate one selected call and execute it against movie data.

        The tool name, the raw argument size and the strict JSON object are
        checked before any TMDB request; an unsupported name or a schema
        failure is a safe ``invalid_tool_call`` with no movie-data call.
        """
        arguments = _parse_json_arguments(call)
        if call.name == SEARCH_MOVIES_TOOL_NAME:
            parsed = _validate_arguments(_MovieSearchArguments, arguments)
            results = self._movie_data.search_movies(parsed.title, parsed.year)
            return _serialize_summaries(results), _summary_sources(
                SEARCH_MOVIES_TOOL_NAME, results
            )
        if call.name == GET_MOVIE_DETAILS_TOOL_NAME:
            parsed = _validate_arguments(_MovieIdArguments, arguments)
            details = self._movie_data.get_movie_details(parsed.movie_id)
            return _serialize_details(details), (
                MovieToolSource(
                    GET_MOVIE_DETAILS_TOOL_NAME,
                    details.movie_id,
                    details.title,
                    details.release_date,
                ),
            )
        if call.name == GET_SIMILAR_MOVIES_TOOL_NAME:
            parsed = _validate_arguments(_MovieIdArguments, arguments)
            similar = self._movie_data.get_similar_movies(parsed.movie_id)
            return _serialize_summaries(similar), _summary_sources(
                GET_SIMILAR_MOVIES_TOOL_NAME, similar
            )
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL)

    def _request(
        self,
        question: str,
        *,
        continuation: tuple[LLMAssistantToolCalls | LLMToolResult, ...] = (),
    ) -> LLMRequest:
        return LLMRequest(
            system_prompt=SYSTEM_INSTRUCTION,
            user_prompt=question,
            model=self._model,
            max_output_tokens=self._max_output_tokens,
            temperature=self._temperature,
            tools=MOVIE_TOOLS,
            continuation=continuation,
        )

    def close(self) -> None:
        """Close the provider client when it is closable and the movie-data client."""
        try:
            provider_close = getattr(self._provider, "close", None)
            if provider_close is not None:
                provider_close()
        finally:
            self._movie_data.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


def create_movie_tool_execution(settings: Settings) -> MovieToolExecutionService:
    """Build the bounded execution service from settings, owning both clients.

    The model deadlines are clamped to at most ten seconds and the movie-data
    deadline to at most five seconds. The raw network deadlines of a full
    budget (four model calls and three tool calls) would sum to at most 55
    seconds; the 45-second total deadline of the loop stops such a request
    before it starts a call it cannot finish. A provider created before a
    failing movie-data client — or any later construction failure — is closed
    instead of being left open.
    """
    effective = settings.model_copy(
        update={
            "llm_timeout_seconds": min(settings.llm_timeout_seconds, MAX_LLM_TIMEOUT_SECONDS),
            "tmdb_timeout_seconds": min(settings.tmdb_timeout_seconds, MAX_TMDB_TIMEOUT_SECONDS),
        }
    )
    provider = create_llm_provider(effective)
    try:
        movie_data = create_movie_data_service(effective)
    except Exception:
        _close_quietly(provider)
        raise
    try:
        return MovieToolExecutionService(
            provider,
            movie_data,
            model=settings.llm_model,
            max_output_tokens=settings.llm_max_output_tokens,
            temperature=settings.llm_temperature,
        )
    except Exception:
        _close_quietly(provider)
        _close_quietly(movie_data)
        raise


def _close_quietly(resource: object) -> None:
    close = getattr(resource, "close", None)
    if close is None:
        return
    try:
        close()
    except Exception:
        pass


def _clean_question(question: object) -> str:
    if not isinstance(question, str):
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_QUESTION)
    cleaned = question.strip()
    if not cleaned or len(cleaned) > MAX_QUESTION_LENGTH:
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_QUESTION)
    return cleaned


def _usable_text(content: str) -> str:
    if not isinstance(content, str) or not content.strip():
        raise LLMProviderError(LLMErrorCategory.INVALID_RESPONSE)
    return content


def _parse_json_arguments(call: LLMToolCall) -> dict[str, object]:
    """Return the strict JSON object of one selected call's raw arguments.

    The size and shape are checked before any TMDB request; ``NaN`` and
    ``Infinity`` are rejected, and anything that is not a JSON object is a
    safe ``invalid_tool_call``.
    """
    if call.name not in _TOOL_NAMES:
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL)
    try:
        raw_size = len(call.arguments.encode("utf-8"))
    except UnicodeEncodeError:
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL) from None
    if raw_size > MAX_ARGUMENT_BYTES:
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL)
    try:
        parsed = json.loads(call.arguments, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL) from None
    if not isinstance(parsed, dict):
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL)
    return parsed


def _validate_arguments(model: type[BaseModel], arguments: dict[str, object]) -> BaseModel:
    try:
        return model.model_validate(arguments)
    except ValidationError:
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL) from None


def _reject_json_constant(constant: str) -> object:
    raise ValueError(f"unsupported JSON constant: {constant}")


def _summary_sources(
    tool_name: str, summaries: list[MovieSummary]
) -> tuple[MovieToolSource, ...]:
    """Build one source entry per returned movie, in provider order."""
    return tuple(
        MovieToolSource(tool_name, summary.movie_id, summary.title, summary.release_date)
        for summary in summaries
    )


def _snippet(value: str, limit: int) -> str:
    return value[:limit]


def _serialize_summaries(summaries: list[MovieSummary]) -> str:
    """Serialize bounded summary facts into compact JSON for the model."""
    payload = {
        "results": [
            {
                "movie_id": summary.movie_id,
                "title": _snippet(summary.title, TITLE_SNIPPET_LENGTH),
                "release_date": summary.release_date,
            }
            for summary in summaries[:MAX_LIST_ITEMS]
        ]
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _serialize_details(details: MovieDetails) -> str:
    """Serialize one film's bounded facts into compact JSON for the model."""
    payload = {
        "movie_id": details.movie_id,
        "title": _snippet(details.title, TITLE_SNIPPET_LENGTH),
        "release_date": details.release_date,
        "runtime": details.runtime,
        "rating": details.rating,
        "vote_count": details.vote_count,
        "overview": (
            None
            if details.overview is None
            else _snippet(details.overview, OVERVIEW_SNIPPET_LENGTH)
        ),
        "genres": list(details.genres[:MAX_LIST_ITEMS]),
        "directors": list(details.directors[:MAX_LIST_ITEMS]),
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
