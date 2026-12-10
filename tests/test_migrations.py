"""Tests of the migration path."""

import io
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.core.config import get_settings
from app.models.base import Base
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

    assert script.get_heads() == ["20261210_0001"]
    assert len(revisions) == 1
    assert revisions[0].down_revision is None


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


def test_the_downgrade_sql_drops_the_table(config):
    sql = _offline_sql(config, direction="downgrade")

    assert "DROP TABLE research" in sql


def test_the_migration_and_the_model_name_the_same_columns(config):
    sql = _offline_sql(config, direction="upgrade")

    for column in Research.__table__.columns:
        assert column.name in sql
    assert set(Base.metadata.tables) == {"research"}


def test_the_offline_sql_never_prints_the_connection_string(config):
    sql = _offline_sql(config, direction="upgrade")

    assert OFFLINE_URL not in sql
    assert "secret" not in sql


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
            command.downgrade(config, "20261210_0001:base", sql=True)
    return buffer.getvalue()
