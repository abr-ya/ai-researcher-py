"""The research record of the service."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

CREATED_STATUS = "created"
TITLE_LENGTH = 255
STATUS_LENGTH = 30


def utc_now() -> datetime:
    """Return the current time in UTC."""
    return datetime.now(UTC)


class Research(Base):
    """One research task submitted by a user.

    The identifier is assigned by the application before the record reaches the
    database. Both timestamps keep their time zone and are written in UTC; a change of
    the record refreshes ``updated_at`` and leaves ``created_at`` alone.
    """

    __tablename__ = "research"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(TITLE_LENGTH), nullable=False)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(STATUS_LENGTH), nullable=False, default=CREATED_STATUS
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="title_not_blank"),
        CheckConstraint("length(btrim(task)) > 0", name="task_not_blank"),
    )
