"""Queries and persistence of the research entity."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.research import Research


class ResearchRepository:
    """Every query the service needs over the research table.

    The repository owns the SQLAlchemy session and the transaction boundary: a method
    returns once its change is committed, so the caller never decides when a transaction
    ends.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, title: str, task: str) -> Research:
        """Store one research record and return it with its generated values."""
        research = Research(title=title, task=task)
        self._session.add(research)
        self._session.commit()
        return research

    def get(self, research_id: uuid.UUID) -> Research | None:
        """Return one record by its identifier, or ``None`` when it does not exist."""
        return self._session.get(Research, research_id)

    def list(self, limit: int, offset: int) -> list[Research]:
        """Return one page of records, newest first.

        The identifier breaks a tie of creation times, so that two records created in the
        same instant cannot make two pages overlap or skip a record.
        """
        statement = (
            select(Research)
            .order_by(Research.created_at.desc(), Research.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(statement))

    def count(self) -> int:
        """Return the number of stored records, independent of any page."""
        return self._session.scalar(select(func.count()).select_from(Research)) or 0

    def delete(self, research_id: uuid.UUID) -> bool:
        """Delete one record and report whether it existed."""
        research = self._session.get(Research, research_id)
        if research is None:
            return False

        self._session.delete(research)
        self._session.commit()
        return True
