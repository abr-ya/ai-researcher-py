"""Small API mappings shared by direct and demo Math Tutor routes."""

from fastapi import HTTPException

from app.core.config import Settings
from app.schemas.math_tutor import SessionRead
from app.services.math_tutor_sessions import (
    DemoSessionLimit,
    SessionCapacity,
    SessionConflict,
    SessionLimit,
    SessionNotFound,
    SessionSnapshot,
)


def require_math_tutor(settings: Settings) -> None:
    if not settings.math_tutor_enabled:
        raise HTTPException(status_code=404, detail="Not Found")


def session_read(snapshot: SessionSnapshot) -> SessionRead:
    return SessionRead.model_validate(snapshot, from_attributes=True)


def session_error(exc: Exception) -> HTTPException:
    if isinstance(exc, SessionNotFound):
        return HTTPException(status_code=404, detail="Session not found")
    if isinstance(exc, SessionConflict):
        return HTTPException(status_code=409, detail="Session revision conflict")
    if isinstance(exc, DemoSessionLimit):
        return HTTPException(status_code=429, detail="Demo session limit reached")
    if isinstance(exc, SessionLimit):
        return HTTPException(status_code=429, detail="Session message limit reached")
    if isinstance(exc, SessionCapacity):
        return HTTPException(status_code=503, detail="Session capacity reached")
    raise exc
