"""Tests of the runtime configuration."""

from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from app.core.config import Settings, get_settings

ROOT = Path(__file__).resolve().parents[1]
LLM_SETTING_NAMES = (
    "LLM_ENABLED",
    "LLM_PROVIDER",
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_MODEL",
    "LLM_TIMEOUT_SECONDS",
    "LLM_MAX_OUTPUT_TOKENS",
    "LLM_TEMPERATURE",
)
TMDB_SETTING_NAMES = (
    "TMDB_ENABLED",
    "TMDB_BASE_URL",
    "TMDB_READ_ACCESS_TOKEN",
    "TMDB_TIMEOUT_SECONDS",
)


def _env_example_values(prefix: str) -> dict[str, str]:
    """Every value of one prefix declared in the committed environment example."""
    values: dict[str, str] = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or "=" not in stripped:
            continue
        name, _, value = stripped.partition("=")
        if name.strip().startswith(prefix):
            values[name.strip()] = value.strip()
    return values


def _enabled_llm_settings() -> dict[str, object]:
    return {
        "llm_enabled": True,
        "llm_provider": "polza",
        "llm_base_url": "https://polza.ai/api/v1",
        "llm_api_key": "provider-secret-key",
        "llm_model": "deepseek/deepseek-v4.1-flash-1214",
        "llm_timeout_seconds": 30.0,
        "llm_max_output_tokens": 2000,
        "llm_temperature": 0.2,
    }


def _enabled_tmdb_settings() -> dict[str, object]:
    return {
        "tmdb_enabled": True,
        "tmdb_base_url": "https://api.themoviedb.org/3",
        "tmdb_read_access_token": "tmdb-read-token-of-the-test",
        "tmdb_timeout_seconds": 5.0,
    }


def test_the_settings_declare_the_whole_configuration_contract():
    assert set(Settings.model_fields) == {
        "app_env",
        "app_name",
        "api_v1_prefix",
        "database_url",
        "api_key",
        "log_level",
        "llm_enabled",
        "llm_provider",
        "llm_base_url",
        "llm_api_key",
        "llm_model",
        "llm_timeout_seconds",
        "llm_max_output_tokens",
        "llm_temperature",
        "tmdb_enabled",
        "tmdb_base_url",
        "tmdb_read_access_token",
        "tmdb_timeout_seconds",
        "math_tutor_enabled",
        "math_tutor_demo_allowed_origin",
        "demo_session_secret",
        "demo_model_smoke_enabled",
        "demo_model_smoke_allowed_origin",
        "demo_model_smoke_per_tester_limit",
        "demo_model_smoke_global_limit",
    }


def test_a_setting_without_a_value_falls_back_to_its_default():
    settings = Settings()

    assert settings.app_env == "development"
    assert settings.app_name == "AI Researcher"
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.database_url.get_secret_value() == ""
    assert settings.api_key.get_secret_value() == ""
    assert settings.log_level == "INFO"
    assert settings.llm_enabled is False
    assert settings.llm_provider == "polza"
    assert settings.llm_base_url == "https://polza.ai/api/v1"
    assert settings.llm_api_key.get_secret_value() == ""
    assert settings.llm_model == "deepseek/deepseek-v4.1-flash-1214"
    assert settings.llm_timeout_seconds == 30.0
    assert settings.llm_max_output_tokens == 2000
    assert settings.llm_temperature is None
    assert settings.tmdb_enabled is False
    assert settings.tmdb_base_url == "https://api.themoviedb.org/3"
    assert settings.tmdb_read_access_token.get_secret_value() == ""
    assert settings.tmdb_timeout_seconds == 5.0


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


def test_every_llm_setting_is_documented_in_the_env_example():
    assert set(_env_example_values("LLM_")) == set(LLM_SETTING_NAMES)


def test_the_env_example_llm_values_are_the_documented_defaults(monkeypatch):
    for name, value in _env_example_values("LLM_").items():
        monkeypatch.setenv(name, value)

    settings = Settings()

    assert settings.llm_enabled is False
    assert settings.llm_provider == "polza"
    assert settings.llm_base_url == "https://polza.ai/api/v1"
    assert settings.llm_model == "deepseek/deepseek-v4.1-flash-1214"
    assert settings.llm_timeout_seconds == 30.0
    assert settings.llm_max_output_tokens == 2000
    assert settings.llm_temperature is None
    assert settings.llm_api_key.get_secret_value() == ""


def test_blank_llm_values_mean_the_defaults_while_llm_is_disabled(monkeypatch):
    for name in LLM_SETTING_NAMES:
        monkeypatch.setenv(name, "")

    settings = Settings()

    assert settings.llm_enabled is False
    assert settings.llm_provider == "polza"
    assert settings.llm_base_url == "https://polza.ai/api/v1"
    assert settings.llm_model == "deepseek/deepseek-v4.1-flash-1214"
    assert settings.llm_timeout_seconds == 30.0
    assert settings.llm_max_output_tokens == 2000
    assert settings.llm_temperature is None


def test_a_valid_enabled_llm_configuration_is_accepted():
    settings = Settings(**_enabled_llm_settings())

    assert settings.llm_enabled is True
    assert settings.llm_provider == "polza"
    assert settings.llm_base_url == "https://polza.ai/api/v1"
    assert settings.llm_model == "deepseek/deepseek-v4.1-flash-1214"
    assert settings.llm_timeout_seconds == 30.0
    assert settings.llm_max_output_tokens == 2000
    assert settings.llm_temperature == 0.2
    assert settings.llm_api_key.get_secret_value() == "provider-secret-key"


@pytest.mark.parametrize("temperature", [0, 0.0, 2, 2.0])
def test_the_temperature_bounds_are_accepted(temperature):
    settings = Settings(**{**_enabled_llm_settings(), "llm_temperature": temperature})

    assert settings.llm_temperature == temperature


def test_an_enabled_llm_without_a_temperature_is_accepted():
    settings = Settings(**{**_enabled_llm_settings(), "llm_temperature": None})

    assert settings.llm_temperature is None


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"llm_api_key": ""}, "LLM_API_KEY"),
        ({"llm_api_key": "   "}, "LLM_API_KEY"),
        ({"llm_provider": "openai"}, "LLM_PROVIDER"),
        ({"llm_provider": ""}, "LLM_PROVIDER"),
        ({"llm_base_url": "http://polza.ai/api/v1"}, "LLM_BASE_URL"),
        ({"llm_base_url": "polza.ai/api/v1"}, "LLM_BASE_URL"),
        ({"llm_base_url": ""}, "LLM_BASE_URL"),
        ({"llm_model": ""}, "LLM_MODEL"),
        ({"llm_model": "   "}, "LLM_MODEL"),
        ({"llm_timeout_seconds": 0}, "LLM_TIMEOUT_SECONDS"),
        ({"llm_timeout_seconds": -1}, "LLM_TIMEOUT_SECONDS"),
        ({"llm_timeout_seconds": "inf"}, "LLM_TIMEOUT_SECONDS"),
        ({"llm_max_output_tokens": 0}, "LLM_MAX_OUTPUT_TOKENS"),
        ({"llm_max_output_tokens": -5}, "LLM_MAX_OUTPUT_TOKENS"),
        ({"llm_temperature": -0.1}, "LLM_TEMPERATURE"),
        ({"llm_temperature": 2.1}, "LLM_TEMPERATURE"),
    ],
)
def test_an_invalid_enabled_llm_configuration_is_rejected(overrides, message):
    with pytest.raises(ValidationError) as error:
        Settings(**{**_enabled_llm_settings(), **overrides})

    assert message in str(error.value)


def test_the_llm_key_is_masked(monkeypatch):
    for name, value in _enabled_llm_settings().items():
        monkeypatch.setenv(name.upper(), str(value))

    settings = Settings()

    assert settings.llm_api_key.get_secret_value() == "provider-secret-key"
    printed = repr(settings)
    assert "provider-secret-key" not in printed
    assert "**********" in printed


def test_a_rejected_configuration_does_not_print_the_llm_key():
    with pytest.raises(ValidationError) as error:
        Settings(**{**_enabled_llm_settings(), "llm_base_url": "http://insecure.invalid"})

    assert "provider-secret-key" not in str(error.value)


def test_every_tmdb_setting_is_documented_in_the_env_example():
    assert set(_env_example_values("TMDB_")) == set(TMDB_SETTING_NAMES)


def test_the_env_example_tmdb_values_are_the_documented_defaults(monkeypatch):
    for name, value in _env_example_values("TMDB_").items():
        monkeypatch.setenv(name, value)

    settings = Settings()

    assert settings.tmdb_enabled is False
    assert settings.tmdb_base_url == "https://api.themoviedb.org/3"
    assert settings.tmdb_timeout_seconds == 5.0
    assert settings.tmdb_read_access_token.get_secret_value() == ""


def test_blank_tmdb_values_mean_the_defaults_while_tmdb_is_disabled(monkeypatch):
    for name in TMDB_SETTING_NAMES:
        monkeypatch.setenv(name, "")

    settings = Settings()

    assert settings.tmdb_enabled is False
    assert settings.tmdb_base_url == "https://api.themoviedb.org/3"
    assert settings.tmdb_read_access_token.get_secret_value() == ""
    assert settings.tmdb_timeout_seconds == 5.0


def test_a_valid_enabled_tmdb_configuration_is_accepted():
    settings = Settings(**_enabled_tmdb_settings())

    assert settings.tmdb_enabled is True
    assert settings.tmdb_base_url == "https://api.themoviedb.org/3"
    assert settings.tmdb_read_access_token.get_secret_value() == "tmdb-read-token-of-the-test"
    assert settings.tmdb_timeout_seconds == 5.0


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"tmdb_read_access_token": ""}, "TMDB_READ_ACCESS_TOKEN"),
        ({"tmdb_read_access_token": "   "}, "TMDB_READ_ACCESS_TOKEN"),
        ({"tmdb_base_url": "https://api.themoviedb.org/4"}, "TMDB_BASE_URL"),
        ({"tmdb_base_url": "http://api.themoviedb.org/3"}, "TMDB_BASE_URL"),
        ({"tmdb_base_url": ""}, "TMDB_BASE_URL"),
        ({"tmdb_timeout_seconds": 0}, "TMDB_TIMEOUT_SECONDS"),
        ({"tmdb_timeout_seconds": -1}, "TMDB_TIMEOUT_SECONDS"),
        ({"tmdb_timeout_seconds": "inf"}, "TMDB_TIMEOUT_SECONDS"),
    ],
)
def test_an_invalid_enabled_tmdb_configuration_is_rejected(overrides, message):
    with pytest.raises(ValidationError) as error:
        Settings(**{**_enabled_tmdb_settings(), **overrides})

    assert message in str(error.value)


def test_a_disabled_tmdb_configuration_needs_no_token():
    settings = Settings(tmdb_enabled=False)

    assert settings.tmdb_enabled is False
    assert settings.tmdb_read_access_token.get_secret_value() == ""


def test_the_tmdb_token_is_masked(monkeypatch):
    for name, value in _enabled_tmdb_settings().items():
        monkeypatch.setenv(name.upper(), str(value))

    settings = Settings()

    assert settings.tmdb_read_access_token.get_secret_value() == "tmdb-read-token-of-the-test"
    printed = repr(settings)
    assert "tmdb-read-token-of-the-test" not in printed
    assert "**********" in printed


def test_a_rejected_configuration_does_not_print_the_tmdb_token():
    with pytest.raises(ValidationError) as error:
        Settings(**{**_enabled_tmdb_settings(), "tmdb_timeout_seconds": 0})

    assert "tmdb-read-token-of-the-test" not in str(error.value)



def test_the_demo_session_secret_is_documented_empty_in_the_env_example():
    assert _env_example_values("DEMO_") == {
        "DEMO_SESSION_SECRET": "",
        "DEMO_MODEL_SMOKE_ENABLED": "false",
        "DEMO_MODEL_SMOKE_ALLOWED_ORIGIN": "",
        "DEMO_MODEL_SMOKE_PER_TESTER_LIMIT": "3",
        "DEMO_MODEL_SMOKE_GLOBAL_LIMIT": "20",
    }
    assert Settings(demo_session_secret="").demo_session_secret.get_secret_value() == ""


def test_a_blank_demo_session_secret_is_allowed():
    assert Settings().demo_session_secret.get_secret_value() == ""
    assert Settings(demo_session_secret="   ").demo_session_secret.get_secret_value() == ""


def test_a_short_demo_session_secret_is_rejected():
    with pytest.raises(ValidationError, match="DEMO_SESSION_SECRET"):
        Settings(demo_session_secret="too-short")


def test_a_valid_demo_session_secret_is_accepted_and_masked():
    secret = "d" * 32
    settings = Settings(demo_session_secret=f"  {secret}  ")

    assert settings.demo_session_secret.get_secret_value() == secret
    printed = repr(settings)
    assert secret not in printed
    assert "**********" in printed


def test_demo_model_smoke_defaults_to_disabled_with_hard_caps():
    settings = Settings()
    assert settings.demo_model_smoke_enabled is False
    assert settings.demo_model_smoke_allowed_origin == ""
    assert settings.demo_model_smoke_per_tester_limit == 3
    assert settings.demo_model_smoke_global_limit == 20
    assert settings.demo_model_smoke_timeout_seconds == 8.0
    assert settings.demo_model_smoke_max_output_tokens == 128


@pytest.mark.parametrize(
    ("app_env", "origin"),
    [
        ("production", "https://31.187.73.201.sslip.io"),
        ("development", "http://127.0.0.1:5173"),
        ("development", "http://localhost:5173"),
    ],
)
def test_demo_model_smoke_accepts_exact_safe_origins(app_env, origin):
    settings = Settings(
        app_env=app_env,
        demo_model_smoke_enabled=True,
        demo_model_smoke_allowed_origin=origin,
    )
    assert settings.demo_model_smoke_allowed_origin == origin
    assert settings.llm_enabled is False  # Route stays fail-closed without provider setup.


@pytest.mark.parametrize(
    "origin",
    [
        "", "http://example.org", "https://example.org/path",
        "https://example.org/", "https://user@example.org",
        "https://example.org?x=1", "https://example.org:bad",
        "https://[broken", "https://example.org#fragment",
    ],
)
def test_demo_model_smoke_rejects_untrusted_origins(origin):
    with pytest.raises(ValidationError, match="DEMO_MODEL_SMOKE_ALLOWED_ORIGIN"):
        Settings(
            app_env="production",
            demo_model_smoke_enabled=True,
            demo_model_smoke_allowed_origin=origin,
        )


@pytest.mark.parametrize("field,value", [
    ("demo_model_smoke_per_tester_limit", 0),
    ("demo_model_smoke_per_tester_limit", 4),
    ("demo_model_smoke_global_limit", 0),
    ("demo_model_smoke_global_limit", 21),
])
def test_demo_model_smoke_rejects_invalid_budgets(field, value):
    with pytest.raises(ValidationError, match="DEMO_MODEL_SMOKE"):
        Settings(
            demo_model_smoke_enabled=True,
            demo_model_smoke_allowed_origin="https://demo.example.org",
            **{field: value},
        )


def test_demo_model_smoke_cannot_expand_provider_limits():
    settings = Settings(
        demo_model_smoke_enabled=True,
        demo_model_smoke_allowed_origin="https://demo.example.org",
        **{**_enabled_llm_settings(), "llm_timeout_seconds": 4, "llm_max_output_tokens": 32},
    )
    assert settings.demo_model_smoke_timeout_seconds == 4
    assert settings.demo_model_smoke_max_output_tokens == 32
