"""A bounded technical demo model attempt, owned by a verified tester."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.demo_tester import utc_now


class DemoModelInteraction(Base):
    """Durable admission and outcome of one fixed-question model call."""

    __tablename__ = "demo_model_interactions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tester_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("demo_testers.id"), nullable=False, index=True
    )
    question_id: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "outcome IN ('reserved', 'succeeded', 'failed')",
            name="valid_outcome",
        ),
        CheckConstraint(
            "(outcome = 'succeeded' AND answer IS NOT NULL AND "
            "length(answer) BETWEEN 1 AND 1000) OR "
            "(outcome <> 'succeeded' AND answer IS NULL)",
            name="answer_matches_outcome",
        ),
        CheckConstraint(
            "(input_tokens IS NULL OR input_tokens >= 0) AND "
            "(output_tokens IS NULL OR output_tokens >= 0)",
            name="usage_nonnegative",
        ),
        CheckConstraint(
            "duration_ms IS NULL OR duration_ms BETWEEN 0 AND 60000",
            name="duration_bounded",
        ),
    )
