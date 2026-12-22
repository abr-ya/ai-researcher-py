"""HTTP endpoints of the movie research search and question answering."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings, get_settings
from app.core.llm import LLMProviderError
from app.schemas.movie_research import (
    MovieQueryRequest,
    MovieQueryResponse,
    MovieResearchRequest,
    MovieResearchResponse,
    MovieSourceRead,
    MovieSummaryRead,
    MovieTraceEventRead,
    MovieUsageRead,
)
from app.services.movie_data import (
    MovieDataError,
    MovieDataService,
    create_movie_data_service,
)
from app.services.movie_tool_execution import (
    MovieToolExecutionError,
    MovieToolExecutionService,
    create_movie_tool_execution,
)

router = APIRouter(prefix="/movie-research", tags=["movie-research"])

SERVICE_UNAVAILABLE_MESSAGE = "Service temporarily unavailable"


def get_movie_data_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[MovieDataService]:
    """Yield one request-scoped movie-data service and close it after the request.

    TMDB is disabled by default: constructing the service without a configured
    credential fails closed, which is answered as an unavailable dependency.
    """
    try:
        service = create_movie_data_service(settings)
    except MovieDataError:
        raise _service_unavailable() from None
    try:
        yield service
    finally:
        service.close()


MovieDataServiceDependency = Annotated[MovieDataService, Depends(get_movie_data_service)]


def get_movie_tool_execution_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[MovieToolExecutionService]:
    """Yield one request-scoped execution service and close it after the request.

    The LLM path or TMDB may be disabled: constructing the service without the
    configured credentials fails closed, which is answered as an unavailable
    dependency.
    """
    try:
        service = create_movie_tool_execution(settings)
    except (LLMProviderError, MovieDataError):
        raise _service_unavailable() from None
    try:
        yield service
    finally:
        service.close()


MovieToolExecutionServiceDependency = Annotated[
    MovieToolExecutionService, Depends(get_movie_tool_execution_service)
]


@router.post(
    "",
    response_model=MovieResearchResponse,
    summary="Search movie candidates by title",
)
def search_movie_research(
    body: MovieResearchRequest,
    service: MovieDataServiceDependency,
) -> MovieResearchResponse:
    """Answer with up to ten candidates in provider order; it never picks one."""
    try:
        summaries = service.search_movies(body.title, body.year)
    except MovieDataError:
        raise _service_unavailable() from None
    return MovieResearchResponse(
        items=[MovieSummaryRead.model_validate(summary) for summary in summaries]
    )


@router.post(
    "/query",
    response_model=MovieQueryResponse,
    summary="Answer a movie question with grounded sources",
)
def query_movie_research(
    body: MovieQueryRequest,
    service: MovieToolExecutionServiceDependency,
) -> MovieQueryResponse:
    """Answer with the final model text, the movies the executed tools returned,
    and the sanitized trace and usage of the bounded execution."""
    try:
        result = service.execute(body.query)
    except (MovieToolExecutionError, LLMProviderError, MovieDataError):
        raise _service_unavailable() from None
    return MovieQueryResponse(
        answer=result.text,
        sources=[MovieSourceRead.model_validate(source) for source in result.sources],
        trace=[MovieTraceEventRead.model_validate(event) for event in result.trace],
        usage=MovieUsageRead.model_validate(result.usage),
    )


def _service_unavailable() -> HTTPException:
    """Build the fixed safe answer of a movie-data failure."""
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=SERVICE_UNAVAILABLE_MESSAGE,
    )
