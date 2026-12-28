"""Small API mappings shared by direct and demo Math Tutor routes."""

from uuid import UUID

from fastapi import HTTPException

from app.core.config import Settings
from app.schemas.math_tutor import SessionRead
from app.services.math_tutor_questions import (
    MathTutorQuestions,
    QuestionContext,
    QuestionRateLimit,
)
from app.services.math_tutor_sessions import (
    DemoSessionLimit,
    Feedback,
    MathTutorSessions,
    SessionCapacity,
    SessionConflict,
    SessionLimit,
    SessionNotFound,
    SessionSnapshot,
)
from app.services.math_tutor_tools import MathToolContext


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
    if isinstance(exc, QuestionRateLimit):
        return HTTPException(status_code=429, detail="Question rate limit reached")
    if isinstance(exc, SessionCapacity):
        return HTTPException(status_code=503, detail="Session capacity reached")
    raise exc


def answer_question(
    store: MathTutorSessions,
    questions: MathTutorQuestions,
    session_id: UUID,
    token: str | None,
    *,
    audience: str,
    owner: UUID | None,
    principal_id: str,
    expected_revision: int,
    text: str,
    settings: Settings,
) -> SessionSnapshot:
    """Reserve a session, run one bounded question outside every lock and apply it."""
    reservation = store.begin_question(
        session_id,
        token,
        audience=audience,
        owner=owner,
        expected_revision=expected_revision,
    )
    context = QuestionContext(
        level=reservation.level,
        hint_level=reservation.hint_level,
        tool=MathToolContext(
            exercise=reservation.exercise,
            current_equation=reservation.current_equation,
        ),
    )

    def cancel() -> None:
        store.cancel_question(
            session_id,
            token,
            audience=audience,
            owner=owner,
            expected_revision=expected_revision,
        )

    try:
        answer = questions.answer(
            text,
            context,
            settings=settings,
            audience=audience,
            principal_id=principal_id,
        )
    except Exception:
        cancel()
        raise
    try:
        return store.complete_question(
            session_id,
            token,
            audience=audience,
            owner=owner,
            expected_revision=expected_revision,
            feedback=Feedback(answer.code, answer.message, answer.degraded),
            hint_level=answer.hint_level,
        )
    except Exception:
        cancel()
        raise
