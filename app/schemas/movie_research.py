"""Wire format of the movie research search and question-and-answer route."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TITLE_MAX_LENGTH = 255
YEAR_MIN = 1000
YEAR_MAX = 9999
QUERY_MAX_LENGTH = 500


class MovieResearchRequest(BaseModel):
    """The body of a movie search request.

    Only the title-search mode is published: unsupported fields are refused and the
    optional year is a strict integer within the supported range.
    """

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


class MovieSummaryRead(BaseModel):
    """One movie candidate as a client sees it."""

    model_config = ConfigDict(from_attributes=True)

    movie_id: int = Field(gt=0)
    title: str
    release_date: str | None = None
    overview: str | None = None


class MovieResearchResponse(BaseModel):
    """The ordered movie candidates; an empty list when nothing matches."""

    items: list[MovieSummaryRead]


class MovieQueryRequest(BaseModel):
    """The body of a movie question request.

    Only the free-form question mode is published: unsupported fields are
    refused and the query is a nonblank string of at most 500 characters
    after trimming.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    query: str

    @field_validator("query")
    @classmethod
    def _clean_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query must not be blank")
        if len(cleaned) > QUERY_MAX_LENGTH:
            raise ValueError(f"query must be at most {QUERY_MAX_LENGTH} characters")
        return cleaned


class MovieSourceRead(BaseModel):
    """One movie an executed tool actually returned, in execution order."""

    model_config = ConfigDict(from_attributes=True)

    tool: str
    movie_id: int = Field(gt=0)
    title: str
    release_date: str | None = None


class MovieTraceEventRead(BaseModel):
    """One sanitized execution event as a client sees it.

    The vocabulary is fixed: ``kind`` is one of the four execution event
    kinds, ``outcome`` is ``started`` or ``completed`` — a failure never
    reaches a client body — and ``tool_name`` is an approved movie-tool name
    on tool events only. ``duration_ms`` is ``null`` for the request start
    and measured nonnegative milliseconds for every ended operation.
    """

    model_config = ConfigDict(from_attributes=True)

    sequence: int = Field(ge=1)
    kind: Literal["request", "model", "tool", "completion"]
    outcome: Literal["started", "completed"]
    duration_ms: int | None = Field(default=None, ge=0)
    tool_name: (
        Literal["search_movies", "get_movie_details", "get_similar_movies"] | None
    ) = None


class MovieUsageRead(BaseModel):
    """The observed usage summary as a client sees it.

    ``model_calls`` and ``tool_calls`` count started external attempts. The
    token totals sum the provider-reported counts of every completed
    generation and stay ``null`` when any completed generation omits or
    invalidates its count; a reported zero remains zero, and a failed call is
    never assigned an invented value.
    """

    model_config = ConfigDict(from_attributes=True)

    duration_ms: int = Field(ge=0)
    model_calls: int = Field(ge=0)
    tool_calls: int = Field(ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)


class MovieQueryResponse(BaseModel):
    """The final answer, the observed sources, the trace and the usage of one Q&A."""

    answer: str
    sources: list[MovieSourceRead]
    trace: list[MovieTraceEventRead]
    usage: MovieUsageRead
