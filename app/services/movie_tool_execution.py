"""Bounded execution of model-selected Movie Data tools.

The model selects one tool call and the server decides what may run: only the
fixed ``search_movies`` operation is offered, the raw arguments are untrusted
input validated against the schema before any TMDB request, and at most one
search runs. The verified result travels back to the model under the same call
identifier for a final text answer.

The service is internal and has no production caller yet: it never trusts the
model for the tool name, the model or its output limit, and it returns the
final text alongside the full observed candidates for a later grounded answer.
"""

import json
from dataclasses import dataclass
from enum import Enum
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
    MovieSummary,
    create_movie_data_service,
)

SEARCH_MOVIES_TOOL_NAME = "search_movies"
MAX_QUESTION_LENGTH = 500
MAX_ARGUMENT_BYTES = 4096
TITLE_MAX_LENGTH = 255
YEAR_MIN = 1000
YEAR_MAX = 9999
TITLE_SNIPPET_LENGTH = 200
MAX_OUTPUT_TOKENS = 500
MAX_LLM_TIMEOUT_SECONDS = 10.0
MAX_TMDB_TIMEOUT_SECONDS = 5.0

SYSTEM_INSTRUCTION = (
    "You help answer questions about films. When the question needs movie data, call the "
    "search_movies tool with a film title and an optional release year. Do not invent films "
    "or facts. Answer from the returned data, or answer directly when no lookup is needed."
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
class MovieToolExecutionResult:
    """The final model text plus the candidates the one search actually returned."""

    text: str
    candidates: tuple[MovieSummary, ...] = ()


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


class MovieToolExecutionService:
    """Runs one bounded, server-controlled model tool round trip."""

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
        """Answer directly or after one validated ``search_movies`` round trip."""
        cleaned_question = _clean_question(question)
        first = self._provider.generate(self._request(cleaned_question))
        if not first.tool_calls:
            return MovieToolExecutionResult(text=_usable_text(first.content))
        if len(first.tool_calls) > 1:
            raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)

        call = first.tool_calls[0]
        title, year = _parse_search_arguments(call)
        candidates = tuple(self._movie_data.search_movies(title, year))
        continuation = (
            LLMAssistantToolCalls(tool_calls=(call,), content=first.content),
            LLMToolResult(call_id=call.call_id, content=_serialize_candidates(candidates)),
        )
        second = self._provider.generate(
            self._request(cleaned_question, continuation=continuation)
        )
        if second.tool_calls:
            raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
        return MovieToolExecutionResult(
            text=_usable_text(second.content), candidates=candidates
        )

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
            tools=(SEARCH_MOVIES_TOOL,),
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
    deadline to at most five seconds; with at most two generations and one
    search the network deadlines sum to at most 25 seconds. A provider created
    before a failing movie-data client — or any later construction failure — is
    closed instead of being left open.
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


def _parse_search_arguments(call: LLMToolCall) -> tuple[str, int | None]:
    """Validate one selected call's name and raw arguments before any TMDB request."""
    if call.name != SEARCH_MOVIES_TOOL_NAME:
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
    try:
        arguments = _MovieSearchArguments.model_validate(parsed)
    except ValidationError:
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL) from None
    return arguments.title, arguments.year


def _reject_json_constant(constant: str) -> object:
    raise ValueError(f"unsupported JSON constant: {constant}")


def _serialize_candidates(candidates: tuple[MovieSummary, ...]) -> str:
    """Serialize bounded candidate facts into compact JSON for the model."""
    payload = {
        "results": [
            {
                "movie_id": candidate.movie_id,
                "title": candidate.title[:TITLE_SNIPPET_LENGTH],
                "release_date": candidate.release_date,
            }
            for candidate in candidates
        ]
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
