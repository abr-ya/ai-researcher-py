"""Tests of the engine, the session factory and the session dependency."""

from collections.abc import Iterator
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.core.database as database
from app.core.config import get_settings
from app.core.database import get_session

SessionDependency = Annotated[Session, Depends(get_session)]


class RecordingSession(Session):
    """A session that remembers whether it was closed or rolled back."""

    closed = False
    rolled_back = False

    def close(self) -> None:
        self.closed = True
        super().close()

    def rollback(self, *args, **kwargs) -> None:
        self.rolled_back = True
        super().rollback(*args, **kwargs)


@pytest.fixture
def engine() -> Iterator[Engine]:
    """An in-memory database with one table, standing in for PostgreSQL."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE probe (value TEXT NOT NULL)"))
    yield engine
    engine.dispose()


@pytest.fixture
def sessions(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> sessionmaker[Session]:
    """Point the dependency at the in-memory database of the test."""
    factory = sessionmaker(bind=engine, class_=RecordingSession, autoflush=False)
    monkeypatch.setattr(database, "get_session_factory", lambda: factory)
    return factory


def _app(write: bool, fail: bool = False) -> tuple[FastAPI, list[Session]]:
    application = FastAPI()
    seen: list[Session] = []

    @application.get("/probe")
    def probe(session: SessionDependency) -> dict[str, bool]:
        seen.append(session)
        if write:
            session.execute(text("INSERT INTO probe (value) VALUES ('x')"))
        if fail:
            raise RuntimeError("the request failed on purpose")
        return {"ok": True}

    return application, seen


def test_the_session_is_closed_when_the_request_finishes(sessions):
    application, seen = _app(write=False)

    with TestClient(application) as client:
        assert client.get("/probe").status_code == 200

    assert len(seen) == 1
    assert seen[0].closed is True


def test_the_dependency_does_not_commit(sessions, engine):
    application, _ = _app(write=True)

    with TestClient(application) as client:
        assert client.get("/probe").status_code == 200

    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM probe")).scalar_one() == 0


def test_a_failed_request_is_rolled_back_and_closed(sessions, engine):
    application, seen = _app(write=True, fail=True)

    with TestClient(application, raise_server_exceptions=False) as client:
        assert client.get("/probe").status_code == 500

    assert seen[0].rolled_back is True
    assert seen[0].closed is True
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM probe")).scalar_one() == 0


def test_every_request_gets_its_own_session(sessions):
    application, seen = _app(write=False)

    with TestClient(application) as client:
        client.get("/probe")
        client.get("/probe")

    assert len(seen) == 2
    assert seen[0] is not seen[1]
    assert all(session.closed for session in seen)


def test_the_engine_is_built_once_from_the_settings(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:secret@localhost/service")
    get_settings.cache_clear()

    engine = database.get_engine()

    assert engine is database.get_engine()
    assert engine.url.drivername == "postgresql+psycopg"
    assert engine.pool.__class__.__name__ == "QueuePool"
    assert engine.pool._pre_ping is True


def test_an_unconfigured_database_is_an_error():
    with pytest.raises(RuntimeError):
        database.get_engine()
