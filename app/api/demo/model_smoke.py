"""Protected demo-only fixed model action and owner-filtered history."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.demo.session import (
    SUSPENDED_NOTICE,
    DemoTesterDependency,
)
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.models.demo_model_interaction import DemoModelInteraction
from app.repositories.demo_model_interactions import DemoModelInteractionRepository
from app.schemas.demo import DemoSessionState
from app.schemas.demo_model_smoke import (
    EmptySmokeRequest,
    FixedQuestion,
    SmokeActionResponse,
    SmokeHistoryResponse,
    SmokeInteraction,
    SmokeUsage,
    SmokeUsageTotals,
)
from app.services.demo_model_smoke import (
    QUESTION_ID,
    QUESTION_TEXT,
    DemoModelSmokeService,
    SmokeBusy,
    SmokeLimitReached,
    SmokeUnavailable,
)
from app.services.demo_testers import STATUS_SUSPENDED, tester_status

router = APIRouter(prefix="/api/demo/v1", tags=["demo"])
UNAVAILABLE_MESSAGE = "Service temporarily unavailable"
LIMIT_MESSAGE = "Demo model call limit reached"
BUSY_MESSAGE = "Demo model call in progress"
ORIGIN_MESSAGE = "Invalid demo request origin"


def get_smoke_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DemoModelSmokeService:
    return DemoModelSmokeService(DemoModelInteractionRepository(session), settings)


SmokeServiceDependency = Annotated[DemoModelSmokeService, Depends(get_smoke_service)]
SettingsDependency = Annotated[Settings, Depends(get_settings)]


def _check_enabled(settings: Settings) -> None:
    if not settings.demo_model_smoke_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")


def _suspended(tester) -> DemoSessionState:
    return DemoSessionState(
        username=tester.username,
        status=STATUS_SUSPENDED,
        notice=SUSPENDED_NOTICE,
    )


def _interaction(record: DemoModelInteraction) -> SmokeInteraction:
    return SmokeInteraction(
        id=record.id,
        question_id=record.question_id,
        outcome=record.outcome,
        answer=record.answer,
        usage=SmokeUsage(
            input_tokens=record.input_tokens,
            output_tokens=record.output_tokens,
        ),
        started_at=record.started_at,
        completed_at=record.completed_at,
        duration_ms=record.duration_ms,
    )


@router.post(
    "/model-smoke",
    response_model=SmokeActionResponse | DemoSessionState,
)
def run_model_smoke(
    body: EmptySmokeRequest,
    request: Request,
    tester: DemoTesterDependency,
    settings: SettingsDependency,
    service: SmokeServiceDependency,
) -> SmokeActionResponse | DemoSessionState:
    """Run only the server-defined question under the verified tester identity."""
    _check_enabled(settings)
    if tester_status(tester) == STATUS_SUSPENDED:
        return _suspended(tester)
    if request.headers.get("origin") != settings.demo_model_smoke_allowed_origin:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=ORIGIN_MESSAGE)
    try:
        record = service.run(tester.id)
    except SmokeLimitReached:
        raise HTTPException(status_code=429, detail=LIMIT_MESSAGE) from None
    except SmokeBusy:
        raise HTTPException(status_code=429, detail=BUSY_MESSAGE) from None
    except SmokeUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=UNAVAILABLE_MESSAGE,
        ) from None
    return SmokeActionResponse(interaction=_interaction(record))


@router.get(
    "/model-smoke",
    response_model=SmokeHistoryResponse | DemoSessionState,
)
def read_model_smoke(
    tester: DemoTesterDependency,
    settings: SettingsDependency,
    service: SmokeServiceDependency,
) -> SmokeHistoryResponse | DemoSessionState:
    """Return only this tester's bounded records and usage totals."""
    _check_enabled(settings)
    if tester_status(tester) == STATUS_SUSPENDED:
        return _suspended(tester)
    try:
        records, totals = service.history(tester.id)
    except SmokeUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=UNAVAILABLE_MESSAGE,
        ) from None
    return SmokeHistoryResponse(
        fixed_question=FixedQuestion(id=QUESTION_ID, text=QUESTION_TEXT),
        items=[_interaction(record) for record in records],
        total=totals.attempts,
        usage_totals=SmokeUsageTotals(
            attempts=totals.attempts,
            input_tokens=totals.input_tokens,
            output_tokens=totals.output_tokens,
            unknown_usage=totals.unknown_usage,
        ),
    )
