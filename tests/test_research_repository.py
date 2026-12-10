"""Tests of the research repository.

The tests run the real SQLAlchemy statements against an in-memory SQLite database. The
table is built from the columns of the model, without the PostgreSQL-only checks: these
tests cover the queries, while the checks are covered by the model and migration tests.
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import CheckConstraint, MetaData, create_engine, event, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.research import Research
from app.repositories.research import ResearchRepository


@pytest.fixture
def engine() -> Iterator[Engine]:
    """A database that carries the research table of the model."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    table = Research.__table__.to_metadata(metadata)
    for constraint in list(table.constraints):
        if isinstance(constraint, CheckConstraint):
            table.constraints.discard(constraint)
    metadata.create_all(engine)

    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session over the database of the test."""
    with sessionmaker(bind=engine)() as session:
        yield session


@pytest.fixture
def repository(session: Session) -> ResearchRepository:
    return ResearchRepository(session)


def test_a_record_is_stored_with_its_generated_values(repository):
    research = repository.create("History of Prague", "Research the history of Prague")

    assert isinstance(research.id, uuid.UUID)
    assert research.title == "History of Prague"
    assert research.task == "Research the history of Prague"
    assert research.status == "created"
    assert research.created_at is not None
    assert research.updated_at is not None


def test_a_stored_record_is_read_back_by_identifier(repository, session):
    stored = repository.create("History of Prague", "Research it")
    session.expire_all()

    found = repository.get(stored.id)

    assert found is not None
    assert found.id == stored.id
    assert found.title == "History of Prague"


def test_an_unknown_identifier_is_reported_as_missing(repository):
    assert repository.get(uuid.uuid4()) is None


def test_the_page_is_ordered_from_newest_to_oldest(repository, session):
    oldest = repository.create("Oldest", "task")
    middle = repository.create("Middle", "task")
    newest = repository.create("Newest", "task")
    _set_created_at(session, oldest, 1)
    _set_created_at(session, middle, 2)
    _set_created_at(session, newest, 3)

    page = repository.list(limit=10, offset=0)

    assert [record.title for record in page] == ["Newest", "Middle", "Oldest"]


def test_the_page_honours_the_limit_and_the_offset(repository, session):
    oldest = repository.create("Oldest", "task")
    middle = repository.create("Middle", "task")
    newest = repository.create("Newest", "task")
    _set_created_at(session, oldest, 1)
    _set_created_at(session, middle, 2)
    _set_created_at(session, newest, 3)

    page = repository.list(limit=1, offset=1)

    assert [record.title for record in page] == ["Middle"]


def test_the_count_reports_every_record(repository):
    repository.create("First", "task")
    repository.create("Second", "task")

    assert repository.count() == 2


def test_an_empty_table_counts_zero(repository):
    assert repository.count() == 0


def test_a_record_is_deleted_once(repository, session):
    stored = repository.create("History of Prague", "Research it")

    assert repository.delete(stored.id) is True
    assert repository.get(stored.id) is None
    assert repository.delete(stored.id) is False


def test_the_page_statement_is_ordered_and_bounded(repository, engine):
    statements: list[str] = []
    event.listen(
        engine,
        "before_cursor_execute",
        lambda connection, cursor, statement, *args: statements.append(statement),
    )

    repository.list(limit=5, offset=10)

    page_statement = next(statement for statement in statements if "FROM research" in statement)
    assert "ORDER BY research.created_at DESC, research.id DESC" in page_statement
    assert "LIMIT" in page_statement
    assert "OFFSET" in page_statement


def _set_created_at(session: Session, research: Research, seconds: int) -> None:
    """Give a record a known creation time, so that the order is not a race."""
    moment = datetime(2026, 1, 1, 12, 0, seconds, tzinfo=UTC)
    session.execute(
        update(Research).where(Research.id == research.id).values(created_at=moment)
    )
    session.commit()
