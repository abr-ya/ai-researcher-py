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

Every execution also records its own safe observations: one event for the
request, each started model generation and each approved movie-tool call, and
a completion or failure event, together with the attempt counts and the
provider-reported token totals. The observations hold only fixed event
vocabularies, counts and measured milliseconds — never a prompt, a raw
argument, a tool result, an upstream body or a credential. A failed execution
keeps them in one bounded server-side diagnostic record before the existing
categorized error propagates unchanged.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from time import monotonic
from types import TracebackType
from typing import Self, TypeVar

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
    MovieDataError,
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

REQUEST_KIND = "request"
MODEL_KIND = "model"
TOOL_KIND = "tool"
COMPLETION_KIND = "completion"
STARTED_OUTCOME = "started"
COMPLETED_OUTCOME = "completed"
FAILED_OUTCOME = "failed"

_T = TypeVar("_T")
_LOGGER = logging.getLogger(__name__)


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
class MovieTraceEvent:
    """One safe observation of the bounded execution, in observation order.

    ``sequence`` is the stable one-based position inside one execution.
    ``duration_ms`` is ``None`` for the request start and measured
    nonnegative milliseconds for every ended operation. ``tool_name`` appears
    only on approved movie-tool events. Nothing else — no prompt, raw
    argument, tool result, movie fact, provider call ID or chain-of-thought —
    ever enters an event.
    """

    sequence: int
    kind: str
    outcome: str
    duration_ms: int | None
    tool_name: str | None = None


@dataclass(frozen=True, slots=True)
class MovieExecutionUsage:
    """The observed attempts and provider-reported token totals of one execution.

    ``model_calls`` and ``tool_calls`` count started external attempts, not
    only successful ones. ``input_tokens`` and ``output_tokens`` sum the
    completed generations' reported counts independently and are ``None``
    when any completed generation omits or invalidates its count; an observed
    zero stays zero, and a failed call is never assigned an invented value.
    """

    duration_ms: int
    model_calls: int
    tool_calls: int
    input_tokens: int | None
    output_tokens: int | None


@dataclass(frozen=True, slots=True)
class MovieToolExecutionResult:
    """The final model text, its sources and the safe observations of one execution."""

    text: str
    sources: tuple[MovieToolSource, ...]
    trace: tuple[MovieTraceEvent, ...]
    usage: MovieExecutionUsage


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


class _ExecutionRecorder:
    """The request-local collector of one execution's safe observations.

    The recorder is owned by a single ``execute`` call, so its counters
    describe exactly the operations that call started: a model attempt is
    counted immediately before each provider call, and a tool attempt only
    when an approved call is about to start. Every stored value is a fixed
    event vocabulary, a nonnegative count or measured milliseconds — a
    prompt, raw argument, tool result, upstream body, provider call ID or
    credential can never enter it.
    """

    def __init__(self) -> None:
        self._started_at = monotonic()
        self._operation_started_at = self._started_at
        self._finished_at: float | None = None
        self._events: list[MovieTraceEvent] = []
        self._model_calls = 0
        self._tool_calls = 0
        self._input_tokens: int | None = 0
        self._output_tokens: int | None = 0
        self._add(REQUEST_KIND, STARTED_OUTCOME, None, None)

    @property
    def started_at(self) -> float:
        return self._started_at

    @property
    def events(self) -> tuple[MovieTraceEvent, ...]:
        return tuple(self._events)

    def model_call_started(self) -> None:
        self._model_calls += 1
        self._operation_started_at = monotonic()

    def model_call_completed(self, result: object) -> None:
        self._absorb_tokens(result)
        self._add(MODEL_KIND, COMPLETED_OUTCOME, self._operation_ms(), None)

    def model_call_failed(self) -> None:
        self._add(MODEL_KIND, FAILED_OUTCOME, self._operation_ms(), None)

    def tool_call_started(self) -> None:
        self._tool_calls += 1
        self._operation_started_at = monotonic()

    def tool_call_completed(self, tool_name: str) -> None:
        self._add(TOOL_KIND, COMPLETED_OUTCOME, self._operation_ms(), tool_name)

    def tool_call_failed(self, tool_name: str) -> None:
        self._add(TOOL_KIND, FAILED_OUTCOME, self._operation_ms(), tool_name)

    def completed(self) -> None:
        self._finished_at = monotonic()
        self._add(COMPLETION_KIND, COMPLETED_OUTCOME, self._total_ms(), None)

    def failed(self) -> None:
        self._finished_at = monotonic()
        self._add(COMPLETION_KIND, FAILED_OUTCOME, self._total_ms(), None)

    def usage(self) -> MovieExecutionUsage:
        return MovieExecutionUsage(
            duration_ms=self._total_ms(),
            model_calls=self._model_calls,
            tool_calls=self._tool_calls,
            input_tokens=self._input_tokens,
            output_tokens=self._output_tokens,
        )

    def diagnostics(self, outcome: str) -> dict[str, object]:
        """Build the one bounded safe record of a failed execution."""
        return {
            "outcome": outcome,
            "events": [_event_payload(event) for event in self._events],
            "usage": {
                "duration_ms": self._total_ms(),
                "model_calls": self._model_calls,
                "tool_calls": self._tool_calls,
                "input_tokens": self._input_tokens,
                "output_tokens": self._output_tokens,
                "complete": False,
            },
        }

    def _absorb_tokens(self, result: object) -> None:
        usage = getattr(result, "usage", None)
        self._input_tokens = _merged_total(
            self._input_tokens, _reported_tokens(getattr(usage, "input_tokens", None))
        )
        self._output_tokens = _merged_total(
            self._output_tokens, _reported_tokens(getattr(usage, "output_tokens", None))
        )

    def _operation_ms(self) -> int:
        return _milliseconds(monotonic() - self._operation_started_at)

    def _total_ms(self) -> int:
        finished = self._finished_at if self._finished_at is not None else monotonic()
        return _milliseconds(finished - self._started_at)

    def _add(
        self,
        kind: str,
        outcome: str,
        duration_ms: int | None,
        tool_name: str | None,
    ) -> None:
        self._events.append(
            MovieTraceEvent(len(self._events) + 1, kind, outcome, duration_ms, tool_name)
        )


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
        exhausted request never starts a call it cannot finish. The request's
        safe observations travel back with the result; a failure keeps them in
        one bounded server-side diagnostic record before the existing
        categorized error propagates unchanged.
        """
        cleaned_question = _clean_question(question)
        recorder = _ExecutionRecorder()
        try:
            return self._run(cleaned_question, recorder)
        except (MovieToolExecutionError, LLMProviderError, MovieDataError) as error:
            recorder.failed()
            _log_failure(recorder.diagnostics(_failure_outcome(error)))
            raise

    def _run(
        self, question: str, recorder: _ExecutionRecorder
    ) -> MovieToolExecutionResult:
        deadline = recorder.started_at + EXECUTION_DEADLINE_SECONDS
        generations = 0
        executed_calls = 0
        sources: list[MovieToolSource] = []
        continuation: list[LLMAssistantToolCalls | LLMToolResult] = []
        while True:
            if generations >= MAX_GENERATIONS:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            if deadline - monotonic() < MAX_LLM_TIMEOUT_SECONDS:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            recorder.model_call_started()
            try:
                response = self._provider.generate(
                    self._request(question, continuation=tuple(continuation))
                )
            except LLMProviderError:
                recorder.model_call_failed()
                raise
            generations += 1
            recorder.model_call_completed(response)
            if not response.tool_calls:
                text = _usable_text(response.content)
                recorder.completed()
                return MovieToolExecutionResult(
                    text=text,
                    sources=tuple(sources),
                    trace=recorder.events,
                    usage=recorder.usage(),
                )
            if len(response.tool_calls) > 1:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            if executed_calls >= MAX_TOOL_CALLS:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            call = response.tool_calls[0]
            if deadline - monotonic() < MAX_TMDB_TIMEOUT_SECONDS:
                raise MovieToolExecutionError(MovieToolExecutionErrorCategory.LIMIT_REACHED)
            payload, call_sources = self._execute_call(call, recorder)
            executed_calls += 1
            sources.extend(call_sources)
            continuation.append(
                LLMAssistantToolCalls(tool_calls=(call,), content=response.content)
            )
            continuation.append(LLMToolResult(call_id=call.call_id, content=payload))

    def _execute_call(
        self, call: LLMToolCall, recorder: _ExecutionRecorder
    ) -> tuple[str, tuple[MovieToolSource, ...]]:
        """Validate one selected call and execute it against movie data.

        The tool name, the raw argument size and the strict JSON object are
        checked before any TMDB request; an unsupported name or a schema
        failure is a safe ``invalid_tool_call`` with no movie-data call and
        no counted tool attempt. Only an approved call about to start is
        counted and timed.
        """
        arguments = _parse_json_arguments(call)
        if call.name == SEARCH_MOVIES_TOOL_NAME:
            parsed = _validate_arguments(_MovieSearchArguments, arguments)
            results = self._run_tool(
                recorder,
                SEARCH_MOVIES_TOOL_NAME,
                lambda: self._movie_data.search_movies(parsed.title, parsed.year),
            )
            return _serialize_summaries(results), _summary_sources(
                SEARCH_MOVIES_TOOL_NAME, results
            )
        if call.name == GET_MOVIE_DETAILS_TOOL_NAME:
            parsed = _validate_arguments(_MovieIdArguments, arguments)
            details = self._run_tool(
                recorder,
                GET_MOVIE_DETAILS_TOOL_NAME,
                lambda: self._movie_data.get_movie_details(parsed.movie_id),
            )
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
            similar = self._run_tool(
                recorder,
                GET_SIMILAR_MOVIES_TOOL_NAME,
                lambda: self._movie_data.get_similar_movies(parsed.movie_id),
            )
            return _serialize_summaries(similar), _summary_sources(
                GET_SIMILAR_MOVIES_TOOL_NAME, similar
            )
        raise MovieToolExecutionError(MovieToolExecutionErrorCategory.INVALID_TOOL_CALL)

    def _run_tool(
        self,
        recorder: _ExecutionRecorder,
        tool_name: str,
        operation: Callable[[], _T],
    ) -> _T:
        """Run one approved movie-tool operation inside the recorder's timing."""
        recorder.tool_call_started()
        try:
            result = operation()
        except MovieDataError:
            recorder.tool_call_failed(tool_name)
            raise
        recorder.tool_call_completed(tool_name)
        return result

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


def _failure_outcome(
    error: MovieToolExecutionError | LLMProviderError | MovieDataError,
) -> str:
    """Return the fixed safe outcome of one failed execution.

    Every failure this execution can raise carries a stable category whose
    value is published vocabulary — the outcome never contains an upstream
    body, an exception message or a credential.
    """
    return error.category.value


def _log_failure(record: dict[str, object]) -> None:
    """Emit the one bounded diagnostic record of a failed execution."""
    _LOGGER.warning(
        "movie tool execution failed: %s", json.dumps(record, separators=(",", ":"))
    )


def _event_payload(event: MovieTraceEvent) -> dict[str, object]:
    """Project one trace event onto its safe wire/log shape."""
    return {
        "sequence": event.sequence,
        "kind": event.kind,
        "outcome": event.outcome,
        "duration_ms": event.duration_ms,
        "tool_name": event.tool_name,
    }


def _reported_tokens(value: object) -> int | None:
    """Return one reported token count, or ``None`` when it is not a valid count.

    A negative, boolean or non-integer count is treated as unknown — the
    provider did not report a usable number — and never as zero.
    """
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _merged_total(total: int | None, count: int | None) -> int | None:
    """Sum one reported count into a total that is ``None`` once unknown."""
    if total is None or count is None:
        return None
    return total + count


def _milliseconds(seconds: float) -> int:
    """Return measured elapsed milliseconds, never negative."""
    return max(0, int(seconds * 1000))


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
