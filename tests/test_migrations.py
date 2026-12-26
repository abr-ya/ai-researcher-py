"""Tests of the migration path."""

import io
import uuid
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.models.base import Base
from app.models.demo_model_interaction import DemoModelInteraction
from app.models.demo_tester import DemoTester
from app.models.research import Research

ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = ROOT / "alembic.ini"
OFFLINE_URL = "postgresql+psycopg://user:secret@localhost/service"


@pytest.fixture
def config(monkeypatch: pytest.MonkeyPatch) -> Config:
    """A configuration whose connection string only lives in the process."""
    monkeypatch.setenv("DATABASE_URL", OFFLINE_URL)
    get_settings.cache_clear()
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    return config


def test_the_revision_chain_has_one_head(config):
    script = ScriptDirectory.from_config(config)
    revisions = list(script.walk_revisions())

    assert script.get_heads() == ["20261226_0001"]
    assert len(revisions) == 3
    chain = {revision.revision: revision.down_revision for revision in revisions}
    assert chain == {
        "20261226_0001": "20261222_0001",
        "20261222_0001": "20261210_0001",
        "20261210_0001": None,
    }


def test_the_upgrade_sql_creates_the_table(config):
    sql = _offline_sql(config, direction="upgrade")

    assert "CREATE TABLE research" in sql
    for fragment in (
        "id UUID",
        "title VARCHAR(255)",
        "task TEXT",
        "status VARCHAR(30)",
        "created_at TIMESTAMP WITH TIME ZONE",
        "updated_at TIMESTAMP WITH TIME ZONE",
        "CONSTRAINT pk_research PRIMARY KEY (id)",
        "CONSTRAINT ck_research_title_not_blank CHECK (length(btrim(title)) > 0)",
        "CONSTRAINT ck_research_task_not_blank CHECK (length(btrim(task)) > 0)",
    ):
        assert fragment in sql


def test_the_upgrade_sql_creates_the_demo_testers_table(config):
    sql = _offline_sql(config, direction="upgrade")

    assert "CREATE TABLE demo_testers" in sql
    for fragment in (
        "id UUID",
        "username VARCHAR(64)",
        "secret VARCHAR(255) NOT NULL",
        "expires_at TIMESTAMP WITH TIME ZONE NOT NULL",
        "revoked_at TIMESTAMP WITH TIME ZONE",
        "suspended_at TIMESTAMP WITH TIME ZONE",
        "created_at TIMESTAMP WITH TIME ZONE",
        "updated_at TIMESTAMP WITH TIME ZONE",
        "CONSTRAINT pk_demo_testers PRIMARY KEY (id)",
        "CONSTRAINT uq_demo_testers_username UNIQUE (username)",
        "CONSTRAINT ck_demo_testers_username_not_blank CHECK (length(btrim(username)) > 0)",
        "CONSTRAINT ck_demo_testers_secret_not_blank CHECK (length(btrim(secret)) > 0)",
    ):
        assert fragment in sql


def test_the_downgrade_sql_drops_both_tables(config):
    sql = _offline_sql(config, direction="downgrade")

    assert "DROP TABLE demo_model_interactions" in sql
    assert "DROP TABLE demo_testers" in sql
    assert "DROP TABLE research" in sql


def test_the_migration_and_the_model_name_the_same_columns(config):
    sql = _offline_sql(config, direction="upgrade")

    for table in (Research.__table__, DemoTester.__table__, DemoModelInteraction.__table__):
        for column in table.columns:
            assert column.name in sql
    assert set(Base.metadata.tables) == {"research", "demo_testers", "demo_model_interactions"}


def test_the_offline_sql_never_prints_the_connection_string(config):
    sql = _offline_sql(config, direction="upgrade")

    assert OFFLINE_URL not in sql
    assert "user:secret@" not in sql


def test_the_migrations_run_up_and_down_against_postgresql(test_engine, monkeypatch):
    name = f"research_migration_{uuid.uuid4().hex[:12]}"
    admin_engine = create_engine(test_engine.url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        temporary_url = (
            make_url(test_engine.url)
            .set(database=name)
            .render_as_string(hide_password=False)
        )
        monkeypatch.setenv("DATABASE_URL", temporary_url)
        get_settings.cache_clear()
        config = Config(str(ALEMBIC_INI))
        config.set_main_option("script_location", str(ROOT / "migrations"))

        command.upgrade(config, "head")
        temporary_engine = create_engine(temporary_url)
        try:
            assert {"research", "demo_testers", "demo_model_interactions"} <= set(
                inspect(temporary_engine).get_table_names()
            )
        finally:
            temporary_engine.dispose()

        command.downgrade(config, "base")
        temporary_engine = create_engine(temporary_url)
        try:
            assert not {"research", "demo_testers", "demo_model_interactions"} & set(
                inspect(temporary_engine).get_table_names()
            )
        finally:
            temporary_engine.dispose()
    finally:
        with admin_engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin_engine.dispose()
        get_settings.cache_clear()


def test_the_application_never_creates_tables_at_startup():
    sources = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "app").rglob("*.py"))

    assert "create_all" not in sources


def _offline_sql(config: Config, direction: str) -> str:
    """Return the SQL Alembic emits without connecting to a database."""
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        if direction == "upgrade":
            command.upgrade(config, "head", sql=True)
        else:
            command.downgrade(config, "20261226_0001:base", sql=True)
    return buffer.getvalue()
