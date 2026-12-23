"""Demo session routes and their dependencies."""

import logging
import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.models.demo_tester import USERNAME_LENGTH, DemoTester
from app.repositories.demo_testers import DemoTesterRepository
from app.schemas.demo import DemoSessionRequest, DemoSessionResponse, DemoSessionState
from app.services.demo_testers import (
    AUTH_EXPIRED,
    AUTH_OK,
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    STATUS_ACTIVE,
    STATUS_SUSPENDED,
    DemoTesterError,
    DemoTesterService,
    SignInThrottle,
    create_session_token,
    normalize_username,
    read_session_token,
    tester_status,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/demo/v1", tags=["demo"])

SERVICE_UNAVAILABLE_MESSAGE = "Service temporarily unavailable"
INVALID_CREDENTIALS_MESSAGE = "Invalid demo credentials"
EXPIRED_CREDENTIALS_MESSAGE = "Demo access period has expired"
INVALID_SESSION_MESSAGE = "Invalid or missing demo session"
SUSPENDED_NOTICE = "Demo access is suspended"

SOURCE_ADDRESS_HEADER = "X-Real-IP"
UNKNOWN_ADDRESS = "unknown"
USER_AGENT_MAX_LENGTH = 120
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


def get_demo_session_secret(
    settings: Annotated[Settings, Depends(get_settings)],
) -> str:
    """Return the configured demo secret or fail the demo API closed."""
    secret = settings.demo_session_secret.get_secret_value()
    if not secret:
        raise _service_unavailable()
    return secret


DemoSessionSecret = Annotated[str, Depends(get_demo_session_secret)]


def get_demo_tester_service(
    session: Annotated[Session, Depends(get_session)],
) -> DemoTesterService:
    """Build the tester service of one request on top of its own session."""
    return DemoTesterService(DemoTesterRepository(session))


DemoTesterServiceDependency = Annotated[
    DemoTesterService, Depends(get_demo_tester_service)
]


def require_demo_session(
    request: Request,
    secret: DemoSessionSecret,
    service: DemoTesterServiceDependency,
) -> DemoTester:
    """Resolve the tester identity from a verified cookie and its current row."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise _invalid_session()
    username = read_session_token(token, secret)
    if username is None:
        raise _invalid_session()
    tester = service.get_tester(username)
    if tester is None or tester_status(tester) not in (STATUS_ACTIVE, STATUS_SUSPENDED):
        raise _invalid_session()
    return tester


DemoTesterDependency = Annotated[DemoTester, Depends(require_demo_session)]


@router.post("/session", response_model=DemoSessionResponse)
def create_demo_session(
    body: DemoSessionRequest,
    request: Request,
    response: Response,
    secret: DemoSessionSecret,
    service: DemoTesterServiceDependency,
) -> DemoSessionResponse:
    """Verify tester credentials and set the signed HttpOnly session cookie."""
    throttle: SignInThrottle = request.app.state.demo_sign_in_throttle
    log_username = _log_username(body.username)
    if not throttle.check(log_username):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS_MESSAGE,
        )
    outcome, tester = service.verify_credentials(body.username, body.secret)
    if outcome == AUTH_EXPIRED:
        _log_sign_in(log_username, "failed", request)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=EXPIRED_CREDENTIALS_MESSAGE,
        )
    if outcome != AUTH_OK or tester is None:
        throttle.record_failure(log_username)
        _log_sign_in(log_username, "failed", request)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS_MESSAGE,
        )
    throttle.record_success(log_username)
    _log_sign_in(log_username, "ok", request)
    token = create_session_token(tester.username, secret)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return DemoSessionResponse(username=tester.username, status=tester_status(tester))


@router.get("/session", response_model=DemoSessionState, response_model_exclude_none=True)
def read_demo_session(tester: DemoTesterDependency) -> DemoSessionState:
    """Return the verified tester state, with the fixed notice when suspended."""
    state = tester_status(tester)
    if state == STATUS_SUSPENDED:
        return DemoSessionState(
            username=tester.username,
            status=STATUS_SUSPENDED,
            notice=SUSPENDED_NOTICE,
        )
    return DemoSessionState(username=tester.username, status=STATUS_ACTIVE)


@router.delete("/session", status_code=status.HTTP_204_NO_CONTENT)
def delete_demo_session(secret: DemoSessionSecret) -> Response:
    """Clear the demo session cookie idempotently."""
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return response


def _service_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=SERVICE_UNAVAILABLE_MESSAGE,
    )


def _invalid_session() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=INVALID_SESSION_MESSAGE,
    )


def _sanitize_log_value(value: str, limit: int | None = None) -> str:
    """Return a single-line, control-free copy of a client-controlled value."""
    cleaned = _CONTROL_CHARACTERS.sub("", value)
    if limit is not None:
        cleaned = cleaned[:limit]
    return cleaned


def _log_username(username: str) -> str:
    """Return the throttle/log key: the normalized username or a sanitized copy."""
    try:
        return normalize_username(username)
    except DemoTesterError:
        return _sanitize_log_value(username, USERNAME_LENGTH)


def _log_sign_in(username: str, outcome: str, request: Request) -> None:
    """Write the single-line record of one verified credential attempt."""
    address = _sanitize_log_value(
        request.headers.get(SOURCE_ADDRESS_HEADER, UNKNOWN_ADDRESS)
    )
    user_agent = _sanitize_log_value(
        request.headers.get("User-Agent", ""), USER_AGENT_MAX_LENGTH
    )
    logger.info(
        "event=demo_sign_in username=%s outcome=%s ip=%s ua=\"%s\"",
        username,
        outcome,
        address,
        user_agent,
    )
