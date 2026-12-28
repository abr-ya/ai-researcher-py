"""Bounded process-local Math Tutor sessions; no provider or database access."""

from __future__ import annotations

import hashlib
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import RLock
from uuid import UUID, uuid4

from app.services.math_tutor_engine import GeneratedExercise, check_step, generate_exercise

MAX_SESSIONS = 100
MAX_DEMO_SESSIONS_PER_TESTER = 3
MAX_MESSAGES = 40
IDLE_SECONDS = 60 * 60
ABSOLUTE_SECONDS = 2 * 60 * 60


class SessionNotFound(Exception):
    """The ID, token, audience, owner, or lifetime does not authorize access."""


class SessionConflict(Exception):
    """The revision is stale or the exercise has been solved."""


class SessionLimit(Exception):
    """The session has no messages left."""


class SessionCapacity(Exception):
    """The process-local store is full."""


class DemoSessionLimit(Exception):
    """The tester already owns the maximum retained demo sessions."""


@dataclass(frozen=True, slots=True)
class Feedback:
    code: str
    message: str
    degraded: bool = False


@dataclass(frozen=True, slots=True)
class SessionSnapshot:
    id: UUID
    level: str
    initial_equation: str
    current_equation: str
    status: str
    revision: int
    hint_level: int
    remaining_messages: int
    expires_at: datetime
    last_feedback: Feedback | None


@dataclass(frozen=True, slots=True)
class CreatedSession:
    token: str = field(repr=False)
    session: SessionSnapshot


@dataclass(frozen=True, slots=True)
class QuestionReservation:
    """Server-owned context of one admitted question turn; never stored on the wire."""

    session_id: UUID
    revision: int
    level: str
    hint_level: int
    exercise: GeneratedExercise = field(repr=False)
    current_equation: str
    remaining_messages: int


@dataclass(slots=True)
class _Record:
    id: UUID
    exercise: GeneratedExercise = field(repr=False)
    token_digest: bytes = field(repr=False)
    audience: str
    owner: UUID | None
    current_equation: str
    status: str
    revision: int
    hint_level: int
    remaining_messages: int
    idle_expires_at: float
    absolute_expires_at: float
    last_feedback: Feedback | None = None
    question_reserved: bool = False
    reserved_revision: int | None = None
    lock: RLock = field(default_factory=RLock, repr=False)


class MathTutorSessions:
    """One app-owned store; all mutations are serialized per session."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._records: dict[UUID, _Record] = {}
        self._guard = RLock()

    def create(
        self, level: str = "standard", *, audience: str = "direct", owner: UUID | None = None
    ) -> CreatedSession:
        # Generate outside the admission lock; creation is atomic at insertion.
        exercise = generate_exercise(level)
        token = secrets.token_urlsafe(32)
        digest = hashlib.sha256(token.encode("ascii")).digest()
        with self._guard:
            now = self._clock()
            self._purge_expired(now)
            if audience == "demo" and sum(
                record.audience == "demo" and record.owner == owner
                for record in self._records.values()
            ) >= MAX_DEMO_SESSIONS_PER_TESTER:
                raise DemoSessionLimit()
            if len(self._records) >= MAX_SESSIONS:
                raise SessionCapacity()
            record = _Record(
                id=uuid4(),
                exercise=exercise,
                token_digest=digest,
                audience=audience,
                owner=owner,
                current_equation=exercise.view.equation,
                status="active",
                revision=0,
                hint_level=0,
                remaining_messages=MAX_MESSAGES,
                idle_expires_at=now + IDLE_SECONDS,
                absolute_expires_at=now + ABSOLUTE_SECONDS,
            )
            self._records[record.id] = record
            return CreatedSession(token=token, session=self._snapshot(record))

    def read(
        self,
        session_id: UUID,
        token: str | None,
        *,
        audience: str = "direct",
        owner: UUID | None = None,
    ) -> SessionSnapshot:
        record = self._authorized(session_id, token, audience, owner)
        with record.lock:
            if self._expired(record, self._clock()):
                raise SessionNotFound()
            return self._snapshot(record)

    def message(
        self,
        session_id: UUID,
        token: str | None,
        *,
        audience: str = "direct",
        owner: UUID | None = None,
        kind: str,
        expected_revision: int,
        text: str | None = None,
    ) -> SessionSnapshot:
        record = self._authorized(session_id, token, audience, owner)
        with record.lock:
            now = self._clock()
            if self._expired(record, now):
                raise SessionNotFound()
            if (
                record.question_reserved
                or record.revision != expected_revision
                or record.status == "solved"
            ):
                raise SessionConflict()
            if record.remaining_messages == 0:
                raise SessionLimit()
            if kind == "step":
                if text is None:
                    raise ValueError("step text is required")
                verdict = check_step(record.exercise, record.current_equation, text)
                feedback = Feedback(verdict.code, _STEP_MESSAGES[verdict.code])
                if verdict.accepted_equation is not None:
                    record.current_equation = verdict.accepted_equation
                    record.hint_level = 0
                if verdict.completed:
                    record.status = "solved"
            elif kind == "hint":
                record.hint_level, message = hint_feedback_text(
                    record.current_equation, record.hint_level
                )
                feedback = Feedback("hint", message)
            else:
                raise ValueError("unsupported message kind")
            record.last_feedback = feedback
            record.revision += 1
            record.remaining_messages -= 1
            record.idle_expires_at = min(now + IDLE_SECONDS, record.absolute_expires_at)
            return self._snapshot(record)

    def begin_question(
        self,
        session_id: UUID,
        token: str | None,
        *,
        audience: str = "direct",
        owner: UUID | None = None,
        expected_revision: int,
    ) -> QuestionReservation:
        """Reserve one active session for provider work outside every lock."""
        record = self._authorized(session_id, token, audience, owner)
        with record.lock:
            now = self._clock()
            if self._expired(record, now):
                raise SessionNotFound()
            if (
                record.question_reserved
                or record.revision != expected_revision
                or record.status == "solved"
            ):
                raise SessionConflict()
            if record.remaining_messages == 0:
                raise SessionLimit()
            record.question_reserved = True
            record.reserved_revision = expected_revision
            return QuestionReservation(
                session_id=record.id,
                revision=record.revision,
                level=record.exercise.view.level,
                hint_level=record.hint_level,
                exercise=record.exercise,
                current_equation=record.current_equation,
                remaining_messages=record.remaining_messages,
            )

    def cancel_question(
        self,
        session_id: UUID,
        token: str | None,
        *,
        audience: str = "direct",
        owner: UUID | None = None,
        expected_revision: int,
    ) -> None:
        """Release a reserved question without consuming a turn or changing revision."""
        record = self._authorized(session_id, token, audience, owner)
        with record.lock:
            if record.question_reserved and record.reserved_revision == expected_revision:
                record.question_reserved = False
                record.reserved_revision = None

    def complete_question(
        self,
        session_id: UUID,
        token: str | None,
        *,
        audience: str = "direct",
        owner: UUID | None = None,
        expected_revision: int,
        feedback: Feedback,
        hint_level: int | None = None,
    ) -> SessionSnapshot:
        """Apply one admitted question's bounded feedback and clear its reservation."""
        record = self._authorized(session_id, token, audience, owner)
        with record.lock:
            now = self._clock()
            if self._expired(record, now):
                raise SessionNotFound()
            if (
                not record.question_reserved
                or record.reserved_revision != expected_revision
                or record.status == "solved"
            ):
                raise SessionConflict()
            if record.remaining_messages == 0:
                record.question_reserved = False
                record.reserved_revision = None
                raise SessionLimit()
            if hint_level is not None:
                record.hint_level = min(max(hint_level, 0), 2)
            record.last_feedback = feedback
            record.revision += 1
            record.remaining_messages -= 1
            record.idle_expires_at = min(now + IDLE_SECONDS, record.absolute_expires_at)
            record.question_reserved = False
            record.reserved_revision = None
            return self._snapshot(record)

    def _authorized(
        self, session_id: UUID, token: str | None, audience: str, owner: UUID | None
    ) -> _Record:
        if token is None or len(token) > 512:
            raise SessionNotFound()
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        with self._guard:
            record = self._records.get(session_id)
        if record is None:
            raise SessionNotFound()
        if not secrets.compare_digest(record.token_digest, digest):
            raise SessionNotFound()
        if record.audience != audience or record.owner != owner:
            raise SessionNotFound()
        return record

    def _purge_expired(self, now: float) -> None:
        # Caller holds the map guard; mutations never acquire it while holding a record lock.
        for session_id, record in tuple(self._records.items()):
            with record.lock:
                if self._expired(record, now):
                    del self._records[session_id]

    @staticmethod
    def _expired(record: _Record, now: float) -> bool:
        return now >= min(record.idle_expires_at, record.absolute_expires_at)

    @staticmethod
    def _snapshot(record: _Record) -> SessionSnapshot:
        return SessionSnapshot(
            id=record.id,
            level=record.exercise.view.level,
            initial_equation=record.exercise.view.equation,
            current_equation=record.current_equation,
            status=record.status,
            revision=record.revision,
            hint_level=record.hint_level,
            remaining_messages=record.remaining_messages,
            expires_at=datetime.fromtimestamp(
                min(record.idle_expires_at, record.absolute_expires_at), tz=UTC
            ),
            last_feedback=record.last_feedback,
        )


_STEP_MESSAGES = {
    "accepted": "Шаг верный. Продолжайте решать уравнение.",
    "incorrect": "Этот шаг меняет решение уравнения. Проверьте преобразование.",
    "unsupported": "Не удалось проверить запись. Используйте одно линейное равенство.",
    "no_progress": "Это то же равенство. Попробуйте следующее преобразование.",
    "solved": "Верно, уравнение решено.",
}


def hint_feedback_text(current_equation: str, previous_hint_level: int) -> tuple[int, str]:
    """Return the capped next hint level and its deterministic message."""
    hint_level = min(previous_hint_level + 1, 2)
    message = (
        "Подсказки для этого шага закончились. Попробуйте проверить свой шаг."
        if previous_hint_level == 2
        else _hint(current_equation, hint_level)
    )
    return hint_level, message


def _hint(equation: str, level: int) -> str:
    left, right = equation.split("=", 1)
    if "/" in equation:
        topic = "дробь как деление"
    elif "x" in left and "x" in right:
        topic = "члены с x на одной стороне"
    elif "+" in equation or " - " in equation:
        topic = "обратное действие для сложения или вычитания"
    else:
        topic = "обратное действие для умножения"
    if level == 1:
        return f"Подумайте, как использовать {topic}, сохраняя равенство."
    return "Выполняйте одно и то же действие с обеими частями равенства, затем проверьте шаг."
