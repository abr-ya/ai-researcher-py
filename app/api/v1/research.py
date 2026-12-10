"""HTTP endpoints of the research resource."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.models.research import Research
from app.repositories.research import ResearchRepository
from app.schemas.research import ResearchCreate, ResearchList, ResearchRead
from app.services.research import ResearchService

router = APIRouter(prefix="/research", tags=["research"])

DEFAULT_LIMIT = 20
MAX_LIMIT = 100

LimitParameter = Annotated[
    int, Query(ge=1, le=MAX_LIMIT, description="Records per page, 1 to 100")
]
OffsetParameter = Annotated[int, Query(ge=0, description="Records to skip")]


def get_research_service(
    session: Annotated[Session, Depends(get_session)],
) -> ResearchService:
    """Build the service of one request on top of its own session."""
    return ResearchService(ResearchRepository(session))


ResearchServiceDependency = Annotated[ResearchService, Depends(get_research_service)]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ResearchRead,
    summary="Create a research",
)
def create_research(body: ResearchCreate, service: ResearchServiceDependency) -> Research:
    """Store a research task and answer with the stored record."""
    return service.create(title=body.title, task=body.task)


@router.get("", response_model=ResearchList, summary="List research")
def list_research(
    service: ResearchServiceDependency,
    limit: LimitParameter = DEFAULT_LIMIT,
    offset: OffsetParameter = 0,
) -> ResearchList:
    """Answer with one page of records and the number of records in total."""
    records, total = service.list(limit=limit, offset=offset)
    return ResearchList(
        items=[ResearchRead.model_validate(record) for record in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{research_id}", response_model=ResearchRead, summary="Get a research")
def read_research(research_id: uuid.UUID, service: ResearchServiceDependency) -> Research:
    """Answer with one record, or report it as missing."""
    research = service.get(research_id)
    if research is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Research not found"
        )
    return research


@router.delete(
    "/{research_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a research",
)
def delete_research(research_id: uuid.UUID, service: ResearchServiceDependency) -> Response:
    """Delete one record, or report it as missing."""
    if not service.delete(research_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Research not found"
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
