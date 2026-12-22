"""Queries and persistence of the demo tester entity."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.demo_tester import DemoTester


class DemoTesterRepository:
    """Every query the operator CLI and the demo session need over the testers table.

    The repository owns the SQLAlchemy session and the transaction boundary: a write
    commits before returning.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        username: str,
        secret_hash: str,
        expires_at: datetime | None = None,
    ) -> DemoTester:
        """Store one tester record and return it with its generated values."""
        tester = DemoTester(
            username=username,
            secret_hash=secret_hash,
            expires_at=expires_at,
        )
        self._session.add(tester)
        self._session.commit()
        return tester

    def get_by_username(self, username: str) -> DemoTester | None:
        """Return one tester by username, or ``None`` when it does not exist."""
        return self._session.scalar(
            select(DemoTester).where(DemoTester.username == username)
        )

    def list(self) -> list[DemoTester]:
        """Return every tester ordered by username."""
        statement = select(DemoTester).order_by(DemoTester.username)
        return list(self._session.scalars(statement))

    def save(self, tester: DemoTester) -> DemoTester:
        """Commit the changed state of one tester record."""
        self._session.add(tester)
        self._session.commit()
        return tester
