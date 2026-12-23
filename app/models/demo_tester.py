"""Temporary demo tester records.

A tester is an individual invited account for the demo: its username, the stored
key (plaintext by default, self-describing so the same column can also hold a
``pbkdf2_sha256$...`` hash of the rehash escalation path), a mandatory access
period, a suspension mark and a terminal revocation mark. The key is never
logged, and the model opens no connection by itself.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

USERNAME_LENGTH = 64
SECRET_LENGTH = 255


def utc_now() -> datetime:
    """Return the current time in UTC."""
    return datetime.now(UTC)


class DemoTester(Base):
    """One temporary demo tester and the state of its account."""

    __tablename__ = "demo_testers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(
        String(USERNAME_LENGTH), nullable=False, unique=True
    )
    secret: Mapped[str] = mapped_column(String(SECRET_LENGTH), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    __table_args__ = (
        CheckConstraint("length(btrim(username)) > 0", name="username_not_blank"),
        CheckConstraint("length(btrim(secret)) > 0", name="secret_not_blank"),
    )
