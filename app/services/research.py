"""Business rules of the research resource."""

import uuid

from app.models.research import Research
from app.repositories.research import ResearchRepository


class ResearchService:
    """The rules of creating, reading, listing and deleting a research task.

    The service knows nothing about HTTP and nothing about SQLAlchemy: it orchestrates
    the repository and reports a missing record as a value, so that the transport decides
    how to present it.
    """

    def __init__(self, repository: ResearchRepository) -> None:
        self._repository = repository

    def create(self, title: str, task: str) -> Research:
        """Store one research task and return the stored record."""
        return self._repository.create(title=title, task=task)

    def get(self, research_id: uuid.UUID) -> Research | None:
        """Return one record, or ``None`` when it does not exist."""
        return self._repository.get(research_id)

    def list(self, limit: int, offset: int) -> tuple[list[Research], int]:
        """Return one page of records and the number of records in total."""
        return self._repository.list(limit=limit, offset=offset), self._repository.count()

    def delete(self, research_id: uuid.UUID) -> bool:
        """Delete one record and report whether it existed."""
        return self._repository.delete(research_id)
