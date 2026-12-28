"""Direct API-key-protected Math Tutor sessions."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, status

from app.api.math_tutor_common import (
    answer_question,
    require_math_tutor,
    session_error,
    session_read,
)
from app.core.config import Settings, get_settings
from app.schemas.math_tutor import (
    CreateResponse,
    SessionCreate,
    SessionMessage,
    SessionResponse,
)
from app.services.math_tutor_questions import MathTutorQuestions, QuestionRateLimit
from app.services.math_tutor_sessions import (
    MathTutorSessions,
    SessionCapacity,
    SessionConflict,
    SessionLimit,
    SessionNotFound,
)

router = APIRouter(prefix="/math-tutor/sessions", tags=["math-tutor"])
SettingsDependency = Annotated[Settings, Depends(get_settings)]
SessionToken = Annotated[str | None, Header(alias="X-Math-Session-Token")]


def _store(request: Request) -> MathTutorSessions:
    return request.app.state.math_tutor_sessions


def _questions(request: Request) -> MathTutorQuestions:
    return request.app.state.math_tutor_questions


@router.post("", response_model=CreateResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    body: SessionCreate, request: Request, settings: SettingsDependency
) -> CreateResponse:
    require_math_tutor(settings)
    try:
        created = _store(request).create(body.level)
    except SessionCapacity as exc:
        raise session_error(exc) from None
    return CreateResponse(session_token=created.token, session=session_read(created.session))


@router.get("/{session_id}", response_model=SessionResponse)
def read_session(
    session_id: UUID,
    request: Request,
    settings: SettingsDependency,
    x_math_session_token: SessionToken = None,
) -> SessionResponse:
    require_math_tutor(settings)
    try:
        snapshot = _store(request).read(session_id, x_math_session_token)
    except SessionNotFound as exc:
        raise session_error(exc) from None
    return SessionResponse(session=session_read(snapshot))


@router.post("/{session_id}/messages", response_model=SessionResponse)
def send_message(
    session_id: UUID,
    body: SessionMessage,
    request: Request,
    settings: SettingsDependency,
    x_math_session_token: SessionToken = None,
) -> SessionResponse:
    require_math_tutor(settings)
    try:
        if body.type == "question":
            snapshot = answer_question(
                _store(request),
                _questions(request),
                session_id,
                x_math_session_token,
                audience="direct",
                owner=None,
                principal_id=str(session_id),
                expected_revision=body.expected_revision,
                text=body.text,
                settings=settings,
            )
        else:
            snapshot = _store(request).message(
                session_id,
                x_math_session_token,
                kind=body.type,
                expected_revision=body.expected_revision,
                text=getattr(body, "text", None),
            )
    except (SessionNotFound, SessionConflict, SessionLimit, QuestionRateLimit) as exc:
        raise session_error(exc) from None
    return SessionResponse(session=session_read(snapshot))
