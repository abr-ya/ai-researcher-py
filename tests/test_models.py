"""Tests of the Research model."""

import uuid
from datetime import timedelta

from sqlalchemy import CheckConstraint, DateTime, String, Text, Uuid
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.core.database import get_engine
from app.models.base import Base
from app.models.demo_model_interaction import DemoModelInteraction
from app.models.demo_tester import DemoTester
from app.models.research import CREATED_STATUS, Research, utc_now


def test_the_table_is_declared_once():
    assert Research.__tablename__ == "research"
    assert DemoTester.__tablename__ == "demo_testers"
    assert DemoModelInteraction.__tablename__ == "demo_model_interactions"
    assert set(Base.metadata.tables) == {"research", "demo_testers", "demo_model_interactions"}


def test_the_columns_match_the_data_model():
    columns = Research.__table__.columns

    assert [column.name for column in columns] == [
        "id",
        "title",
        "task",
        "status",
        "created_at",
        "updated_at",
    ]
    assert isinstance(columns["id"].type, Uuid)
    assert isinstance(columns["title"].type, String)
    assert columns["title"].type.length == 255
    assert isinstance(columns["task"].type, Text)
    assert isinstance(columns["status"].type, String)
    assert columns["status"].type.length == 30
    assert isinstance(columns["created_at"].type, DateTime)
    assert columns["created_at"].type.timezone is True
    assert columns["updated_at"].type.timezone is True
    assert all(not column.nullable for column in columns)


def test_the_identifier_comes_from_the_application():
    column = Research.__table__.columns["id"]

    assert column.primary_key is True
    assert column.server_default is None
    assert column.default is not None
    assert column.default.is_callable is True

    generated = column.default.arg(None)
    assert isinstance(generated, uuid.UUID)
    assert generated.version == 4


def test_a_new_record_starts_as_created():
    column = Research.__table__.columns["status"]

    assert CREATED_STATUS == "created"
    assert column.default is not None
    assert column.default.is_scalar is True
    assert column.default.arg == "created"


def test_the_timestamps_are_written_in_utc():
    created_at = Research.__table__.columns["created_at"]
    updated_at = Research.__table__.columns["updated_at"]

    assert created_at.default.is_callable is True
    assert created_at.onupdate is None
    assert updated_at.default.is_callable is True
    assert updated_at.onupdate is not None
    assert updated_at.onupdate.is_callable is True

    for value in (
        created_at.default.arg(None),
        updated_at.default.arg(None),
        updated_at.onupdate.arg(None),
        utc_now(),
    ):
        assert value.tzinfo is not None
        assert value.utcoffset() == timedelta(0)


def test_the_non_empty_rules_are_constraints_of_the_table():
    checks = {
        str(constraint.sqltext)
        for constraint in Research.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert checks == {"length(btrim(title)) > 0", "length(btrim(task)) > 0"}


def test_the_table_compiles_for_postgresql():
    ddl = str(CreateTable(Research.__table__).compile(dialect=postgresql.dialect()))

    assert "CREATE TABLE research" in ddl
    assert "id UUID NOT NULL" in ddl
    assert "title VARCHAR(255) NOT NULL" in ddl
    assert "task TEXT NOT NULL" in ddl
    assert "status VARCHAR(30) NOT NULL" in ddl
    assert "created_at TIMESTAMP WITH TIME ZONE NOT NULL" in ddl
    assert "updated_at TIMESTAMP WITH TIME ZONE NOT NULL" in ddl
    assert "CONSTRAINT pk_research PRIMARY KEY (id)" in ddl
    assert "CONSTRAINT ck_research_title_not_blank CHECK (length(btrim(title)) > 0)" in ddl
    assert "CONSTRAINT ck_research_task_not_blank CHECK (length(btrim(task)) > 0)" in ddl


def test_the_model_opens_no_connection():
    assert get_engine.cache_info().currsize == 0
