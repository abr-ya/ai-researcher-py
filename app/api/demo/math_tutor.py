"""Tester-bound Math Tutor sessions through the protected demo gateway."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status

from app.api.demo.session import DemoTesterDependency
from app.api.math_tutor_common import (
    answer_question,
    require_math_tutor,
    session_error,
    session_read,
)
from app.core.config import Settings, get_settings
from app.schemas.demo import DemoSuspendedNotice
from app.schemas.math_tutor import CreateResponse, SessionCreate, SessionMessage, SessionResponse
from app.services.demo_testers import STATUS_SUSPENDED, tester_status
from app.services.math_tutor_questions import MathTutorQuestions, QuestionRateLimit
from app.services.math_tutor_sessions import (
    DemoSessionLimit,
    MathTutorSessions,
    SessionCapacity,
    SessionConflict,
    SessionLimit,
    SessionNotFound,
)

router = APIRouter(prefix="/api/demo/v1/math-tutor/sessions", tags=["demo", "math-tutor"])
SettingsDependency = Annotated[Settings, Depends(get_settings)]
SessionToken = Annotated[str | None, Header(alias="X-Math-Session-Token")]


def _store(request: Request) -> MathTutorSessions:
    return request.app.state.math_tutor_sessions


def _questions(request: Request) -> MathTutorQuestions:
    return request.app.state.math_tutor_questions


def _check_origin(request: Request, settings: Settings) -> None:
    allowed = settings.math_tutor_demo_allowed_origin
    if not allowed or request.headers.get("origin") != allowed:
        raise HTTPException(status_code=400, detail="Invalid demo request origin")


def _suspended(tester: DemoTesterDependency) -> DemoSuspendedNotice | None:
    if tester_status(tester) == STATUS_SUSPENDED:
        return DemoSuspendedNotice()
    return None


@router.post(
    "", response_model=CreateResponse | DemoSuspendedNotice,
    status_code=status.HTTP_201_CREATED,
)
def create_session(
    body: SessionCreate,
    request: Request,
    response: Response,
    tester: DemoTesterDependency,
    settings: SettingsDependency,
) -> CreateResponse | DemoSuspendedNotice:
    require_math_tutor(settings)
    if notice := _suspended(tester):
        response.status_code = status.HTTP_200_OK
        return notice
    _check_origin(request, settings)
    try:
        created = _store(request).create(body.level, audience="demo", owner=tester.id)
    except (DemoSessionLimit, SessionCapacity) as exc:
        raise session_error(exc) from None
    return CreateResponse(session_token=created.token, session=session_read(created.session))


@router.get("/{session_id}", response_model=SessionResponse | DemoSuspendedNotice)
def read_session(
    session_id: UUID,
    request: Request,
    tester: DemoTesterDependency,
    settings: SettingsDependency,
    x_math_session_token: SessionToken = None,
) -> SessionResponse | DemoSuspendedNotice:
    require_math_tutor(settings)
    if notice := _suspended(tester):
        return notice
    try:
        snapshot = _store(request).read(
            session_id, x_math_session_token, audience="demo", owner=tester.id
        )
    except SessionNotFound as exc:
        raise session_error(exc) from None
    return SessionResponse(session=session_read(snapshot))


@router.post("/{session_id}/messages", response_model=SessionResponse | DemoSuspendedNotice)
def send_message(
    session_id: UUID,
    body: SessionMessage,
    request: Request,
    tester: DemoTesterDependency,
    settings: SettingsDependency,
    x_math_session_token: SessionToken = None,
) -> SessionResponse | DemoSuspendedNotice:
    require_math_tutor(settings)
    if notice := _suspended(tester):
        return notice
    _check_origin(request, settings)
    try:
        if body.type == "question":
            snapshot = answer_question(
                _store(request),
                _questions(request),
                session_id,
                x_math_session_token,
                audience="demo",
                owner=tester.id,
                principal_id=str(tester.id),
                expected_revision=body.expected_revision,
                text=body.text,
                settings=settings,
            )
        else:
            snapshot = _store(request).message(
                session_id,
                x_math_session_token,
                audience="demo",
                owner=tester.id,
                kind=body.type,
                expected_revision=body.expected_revision,
                text=getattr(body, "text", None),
            )
    except (SessionNotFound, SessionConflict, SessionLimit, QuestionRateLimit) as exc:
        raise session_error(exc) from None
    return SessionResponse(session=session_read(snapshot))
