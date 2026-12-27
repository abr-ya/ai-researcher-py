"""Direct API-key-protected Math Tutor sessions."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.core.config import Settings, get_settings
from app.schemas.math_tutor import (
    CreateResponse,
    SessionCreate,
    SessionMessage,
    SessionRead,
    SessionResponse,
)
from app.services.math_tutor_sessions import (
    MathTutorSessions,
    SessionCapacity,
    SessionConflict,
    SessionLimit,
    SessionNotFound,
    SessionSnapshot,
)

router = APIRouter(prefix="/math-tutor/sessions", tags=["math-tutor"])
SettingsDependency = Annotated[Settings, Depends(get_settings)]
SessionToken = Annotated[str | None, Header(alias="X-Math-Session-Token")]


def _enabled(settings: Settings) -> None:
    if not settings.math_tutor_enabled:
        raise HTTPException(status_code=404, detail="Not Found")


def _store(request: Request) -> MathTutorSessions:
    return request.app.state.math_tutor_sessions


def _read(snapshot: SessionSnapshot) -> SessionRead:
    return SessionRead.model_validate(snapshot, from_attributes=True)


def _error(exc: Exception) -> HTTPException:
    if isinstance(exc, SessionNotFound):
        return HTTPException(status_code=404, detail="Session not found")
    if isinstance(exc, SessionConflict):
        return HTTPException(status_code=409, detail="Session revision conflict")
    if isinstance(exc, SessionLimit):
        return HTTPException(status_code=429, detail="Session message limit reached")
    if isinstance(exc, SessionCapacity):
        return HTTPException(status_code=503, detail="Session capacity reached")
    raise exc


@router.post("", response_model=CreateResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    body: SessionCreate, request: Request, settings: SettingsDependency
) -> CreateResponse:
    _enabled(settings)
    try:
        created = _store(request).create(body.level)
    except SessionCapacity as exc:
        raise _error(exc) from None
    return CreateResponse(session_token=created.token, session=_read(created.session))


@router.get("/{session_id}", response_model=SessionResponse)
def read_session(
    session_id: UUID,
    request: Request,
    settings: SettingsDependency,
    x_math_session_token: SessionToken = None,
) -> SessionResponse:
    _enabled(settings)
    try:
        snapshot = _store(request).read(session_id, x_math_session_token)
    except SessionNotFound as exc:
        raise _error(exc) from None
    return SessionResponse(session=_read(snapshot))


@router.post("/{session_id}/messages", response_model=SessionResponse)
def send_message(
    session_id: UUID,
    body: SessionMessage,
    request: Request,
    settings: SettingsDependency,
    x_math_session_token: SessionToken = None,
) -> SessionResponse:
    _enabled(settings)
    try:
        snapshot = _store(request).message(
            session_id,
            x_math_session_token,
            kind=body.type,
            expected_revision=body.expected_revision,
            text=getattr(body, "text", None),
        )
    except (SessionNotFound, SessionConflict, SessionLimit) as exc:
        raise _error(exc) from None
    return SessionResponse(session=_read(snapshot))
