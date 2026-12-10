"""Health endpoints of the service.

The router is mounted at the root of the application: the health endpoints are
not part of the versioned API and stay reachable without an API key.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.core.database import check_database
from app.schemas.health import HealthStatus, ReadinessStatus

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthStatus, summary="Liveness probe")
def health() -> HealthStatus:
    """Answer as long as the process is running."""
    return HealthStatus(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadinessStatus,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessStatus}},
    summary="Readiness probe",
)
def readiness(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReadinessStatus:
    """Answer whether the service can serve requests, database included."""
    database_url = settings.database_url.get_secret_value()

    if not database_url:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessStatus(status="not_ready", database="not_configured")

    if not check_database(database_url):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessStatus(status="not_ready", database="unavailable")

    return ReadinessStatus(status="ready", database="connected")
