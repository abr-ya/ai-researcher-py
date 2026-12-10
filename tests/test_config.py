"""Tests of the runtime configuration."""

from sqlalchemy.engine import make_url

from app.core.config import Settings, get_settings


def test_the_settings_declare_the_whole_configuration_contract():
    assert set(Settings.model_fields) == {
        "app_env",
        "app_name",
        "api_v1_prefix",
        "database_url",
        "api_key",
        "log_level",
    }


def test_a_setting_without_a_value_falls_back_to_its_default():
    settings = Settings()

    assert settings.app_env == "development"
    assert settings.app_name == "AI Researcher"
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.database_url.get_secret_value() == ""
    assert settings.api_key.get_secret_value() == ""
    assert settings.log_level == "INFO"


def test_a_setting_present_in_the_environment_is_used(monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("APP_NAME", "Researcher")

    settings = Settings()

    assert settings.app_env == "staging"
    assert settings.app_name == "Researcher"


def test_a_local_environment_file_is_used(tmp_path):
    (tmp_path / ".env").write_text(
        "APP_ENV=local\nAPP_NAME=Local Researcher\nDATABASE_URL=postgresql+psycopg://u:p@h/db\n"
    )

    settings = Settings()

    assert settings.app_env == "local"
    assert settings.app_name == "Local Researcher"
    assert settings.database_url.get_secret_value() == "postgresql+psycopg://u:p@h/db"


def test_the_environment_wins_over_the_local_environment_file(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("APP_NAME=Local Researcher\n")
    monkeypatch.setenv("APP_NAME", "Environment Researcher")

    settings = Settings()

    assert settings.app_name == "Environment Researcher"


def test_the_secret_values_are_masked(monkeypatch):
    database_url = "postgresql+psycopg://user:password@host/database"
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("API_KEY", "super-secret-key")

    settings = Settings()

    assert settings.database_url.get_secret_value() == database_url
    assert settings.api_key.get_secret_value() == "super-secret-key"

    printed = repr(settings)
    assert "super-secret-key" not in printed
    assert "password" not in printed
    assert "**********" in printed


def test_the_settings_accessor_returns_one_object():
    assert get_settings() is get_settings()


def test_the_plain_postgresql_url_gets_the_driver_of_the_project(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:password@host/database?sslmode=require")

    settings = Settings()

    assert settings.database_url.get_secret_value() == (
        "postgresql+psycopg://user:password@host/database?sslmode=require"
    )
    assert make_url(settings.database_url.get_secret_value()).drivername == "postgresql+psycopg"


def test_a_url_with_an_explicit_driver_is_kept(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:password@host/database")

    settings = Settings()

    assert settings.database_url.get_secret_value() == (
        "postgresql+psycopg://user:password@host/database"
    )
