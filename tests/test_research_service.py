"""Tests of the research business rules."""

import uuid
from datetime import UTC, datetime

import pytest

from app.models.research import Research
from app.services.research import ResearchService


class FakeRepository:
    """A repository that keeps its records in memory."""

    def __init__(self) -> None:
        self.stored: list[Research] = []
        self.created: list[tuple[str, str]] = []
        self.bounds: list[tuple[int, int]] = []

    def create(self, title: str, task: str) -> Research:
        self.created.append((title, task))
        record = Research(title=title, task=task)
        record.id = uuid.uuid4()
        record.status = "created"
        record.created_at = datetime.now(UTC)
        record.updated_at = record.created_at
        self.stored.append(record)
        return record

    def get(self, research_id: uuid.UUID) -> Research | None:
        return next((record for record in self.stored if record.id == research_id), None)

    def list(self, limit: int, offset: int) -> list[Research]:
        self.bounds.append((limit, offset))
        return self.stored[offset : offset + limit]

    def count(self) -> int:
        return len(self.stored)

    def delete(self, research_id: uuid.UUID) -> bool:
        record = self.get(research_id)
        if record is None:
            return False
        self.stored.remove(record)
        return True


@pytest.fixture
def repository() -> FakeRepository:
    return FakeRepository()


@pytest.fixture
def service(repository: FakeRepository) -> ResearchService:
    return ResearchService(repository)


def test_a_usable_record_is_created_through_the_repository(service, repository):
    record = service.create(title="History of Prague", task="Research it")

    assert repository.created == [("History of Prague", "Research it")]
    assert record.status == "created"
    assert isinstance(record.id, uuid.UUID)


def test_a_stored_record_is_returned(service):
    created = service.create(title="History of Prague", task="Research it")

    assert service.get(created.id) is created


def test_an_unknown_record_is_reported_as_missing(service):
    assert service.get(uuid.uuid4()) is None


def test_a_page_carries_its_records_and_the_total(service, repository):
    first = service.create(title="First", task="task")
    second = service.create(title="Second", task="task")

    records, total = service.list(limit=1, offset=0)

    assert records == [first]
    assert total == 2
    assert repository.bounds == [(1, 0)]
    assert len(repository.stored) == 2
    assert second in repository.stored


def test_a_missing_record_is_not_deleted(service):
    assert service.delete(uuid.uuid4()) is False


def test_a_stored_record_is_deleted(service):
    record = service.create(title="History of Prague", task="Research it")

    assert service.delete(record.id) is True
    assert service.get(record.id) is None
