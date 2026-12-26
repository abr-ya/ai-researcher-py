"""Transactional storage for the fixed-question demo model smoke."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import case, func, or_, select, text, update
from sqlalchemy.orm import Session

from app.models.demo_model_interaction import DemoModelInteraction
from app.models.demo_tester import utc_now

_ADMISSION_LOCK_KEY = 84613021
_STALE_AFTER = timedelta(seconds=30)


@dataclass(frozen=True)
class Admission:
    """One admission decision; a refusal has no stored interaction."""

    reason: str
    interaction: DemoModelInteraction | None = None


@dataclass(frozen=True)
class UsageTotals:
    """Reported token totals and the number of attempts with unknown usage."""

    attempts: int
    input_tokens: int
    output_tokens: int
    unknown_usage: int


class DemoModelInteractionRepository:
    """Own SQLAlchemy queries and short transaction boundaries for demo calls."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def reserve(
        self,
        *,
        tester_id: uuid.UUID,
        question_id: str,
        per_tester_limit: int,
        global_limit: int,
        now: datetime | None = None,
    ) -> Admission:
        """Atomically account for an attempt before any provider I/O.

        A transaction-level advisory lock serializes admission across workers.
        No transaction survives this method, including on refusal.
        """
        if per_tester_limit < 1 or global_limit < 1:
            raise ValueError("attempt limits must be positive")
        instant = now or utc_now()
        try:
            self._session.execute(
                text("SELECT pg_advisory_xact_lock(:key)"),
                {"key": _ADMISSION_LOCK_KEY},
            )
            self._session.execute(
                update(DemoModelInteraction)
                .where(
                    DemoModelInteraction.outcome == "reserved",
                    DemoModelInteraction.started_at <= instant - _STALE_AFTER,
                )
                .values(
                    outcome="failed",
                    completed_at=instant,
                    duration_ms=30000,
                )
            )
            global_count = self._count()
            tester_count = self._count(tester_id)
            if global_count >= global_limit or tester_count >= per_tester_limit:
                self._session.commit()
                return Admission("limit")
            in_flight = self._session.scalar(
                select(func.count())
                .select_from(DemoModelInteraction)
                .where(DemoModelInteraction.outcome == "reserved")
            ) or 0
            if in_flight:
                self._session.commit()
                return Admission("busy")
            interaction = DemoModelInteraction(
                tester_id=tester_id,
                question_id=question_id,
                outcome="reserved",
                started_at=instant,
            )
            self._session.add(interaction)
            self._session.commit()
            return Admission("admitted", interaction)
        except Exception:
            self._session.rollback()
            raise

    def finish(
        self,
        *,
        interaction_id: uuid.UUID,
        outcome: str,
        answer: str | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        now: datetime | None = None,
    ) -> DemoModelInteraction | None:
        """Commit a final outcome, returning None if already reconciled."""
        if outcome not in ("succeeded", "failed"):
            raise ValueError("invalid final outcome")
        if outcome == "succeeded" and (not answer or len(answer) > 1000):
            raise ValueError("successful answer must have 1–1000 characters")
        if outcome == "failed" and answer is not None:
            raise ValueError("failed attempt cannot store an answer")
        if any(value is not None and value < 0 for value in (input_tokens, output_tokens)):
            raise ValueError("token counts cannot be negative")
        instant = now or utc_now()
        try:
            interaction = self._session.get(DemoModelInteraction, interaction_id)
            if interaction is None or interaction.outcome != "reserved":
                self._session.rollback()
                return None
            instant = max(instant, interaction.started_at)
            duration_ms = min(
                60000, int((instant - interaction.started_at).total_seconds() * 1000)
            )
            result = self._session.execute(
                update(DemoModelInteraction)
                .where(
                    DemoModelInteraction.id == interaction_id,
                    DemoModelInteraction.outcome == "reserved",
                )
                .values(
                    outcome=outcome,
                    answer=answer,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    completed_at=instant,
                    duration_ms=duration_ms,
                )
            )
            if result.rowcount != 1:
                self._session.rollback()
                return None
            self._session.commit()
            self._session.refresh(interaction)
            return interaction
        except Exception:
            self._session.rollback()
            raise

    def list_for_tester(
        self, tester_id: uuid.UUID, *, limit: int
    ) -> list[DemoModelInteraction]:
        """Return only this tester's newest bounded interaction records."""
        if limit < 1 or limit > 20:
            raise ValueError("history limit must be between 1 and 20")
        statement = (
            select(DemoModelInteraction)
            .where(DemoModelInteraction.tester_id == tester_id)
            .order_by(
                DemoModelInteraction.started_at.desc(),
                DemoModelInteraction.id.desc(),
            )
            .limit(limit)
        )
        return list(self._session.scalars(statement))

    def totals_for_tester(self, tester_id: uuid.UUID) -> UsageTotals:
        """Aggregate only this tester's reported usage; keep unknown explicit."""
        row = self._session.execute(
            select(
                func.count(),
                func.coalesce(func.sum(DemoModelInteraction.input_tokens), 0),
                func.coalesce(func.sum(DemoModelInteraction.output_tokens), 0),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                or_(
                                    DemoModelInteraction.input_tokens.is_(None),
                                    DemoModelInteraction.output_tokens.is_(None),
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
            ).where(DemoModelInteraction.tester_id == tester_id)
        ).one()
        return UsageTotals(*row)

    def _count(self, tester_id: uuid.UUID | None = None) -> int:
        statement = select(func.count()).select_from(DemoModelInteraction)
        if tester_id is not None:
            statement = statement.where(DemoModelInteraction.tester_id == tester_id)
        return self._session.scalar(statement) or 0
