"""Contract tests of the provider settings passed by the deployment Compose files.

The deployment needs a server and a registry, so the rules that make both providers usable
without secrets in Git are checked against the Compose files and the application settings
themselves: explicit pass-through with disabled defaults, fail-closed validation without an
enabled provider's credential, and a service that still starts with no provider at all.
"""

import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILES = (
    pytest.param(ROOT / "compose.prod.yml", id="production"),
    pytest.param(ROOT / "docker-compose.yml", id="emergency"),
)
PROVIDER_DEFAULTS = {
    "LLM_ENABLED": "false",
    "LLM_PROVIDER": "polza",
    "LLM_BASE_URL": "https://polza.ai/api/v1",
    "LLM_API_KEY": "",
    "LLM_MODEL": "deepseek/deepseek-v4.1-flash-1214",
    "LLM_TIMEOUT_SECONDS": "30",
    "LLM_MAX_OUTPUT_TOKENS": "2000",
    "LLM_TEMPERATURE": "",
    "TMDB_ENABLED": "false",
    "TMDB_BASE_URL": "https://api.themoviedb.org/3",
    "TMDB_READ_ACCESS_TOKEN": "",
    "TMDB_TIMEOUT_SECONDS": "5",
}
PROVIDER_SECRETS = frozenset({"LLM_API_KEY", "TMDB_READ_ACCESS_TOKEN"})
DEMO_SMOKE_DEFAULTS = {
    "DEMO_MODEL_SMOKE_ENABLED": "false",
    "DEMO_MODEL_SMOKE_ALLOWED_ORIGIN": "",
    "DEMO_MODEL_SMOKE_PER_TESTER_LIMIT": "3",
    "DEMO_MODEL_SMOKE_GLOBAL_LIMIT": "20",
}


def _environment(path: Path) -> dict[str, str]:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    return document["services"]["api"]["environment"]


@pytest.mark.parametrize("path", COMPOSE_FILES)
def test_both_deployments_pass_every_provider_setting(path):
    environment = _environment(path)

    for name, default in PROVIDER_DEFAULTS.items():
        assert environment[name] == f"${{{name}:-{default}}}"


@pytest.mark.parametrize("path", COMPOSE_FILES)
def test_both_deployments_pass_demo_model_smoke_settings(path):
    environment = _environment(path)

    for name, default in DEMO_SMOKE_DEFAULTS.items():
        assert environment[name] == f"${{{name}:-{default}}}"


@pytest.mark.parametrize("path", COMPOSE_FILES)
def test_both_deployments_keep_required_settings_and_secret_defaults(path):
    environment = _environment(path)

    assert "${DATABASE_URL:?" in environment["DATABASE_URL"]
    assert "${API_KEY:?" in environment["API_KEY"]
    for name in PROVIDER_SECRETS:
        assert environment[name] == f"${{{name}:-}}"
        assert ":?" not in environment[name]


@pytest.mark.parametrize("path", COMPOSE_FILES)
def test_the_compose_defaults_keep_both_providers_disabled(path, monkeypatch):
    environment = _environment(path)
    for name, default in PROVIDER_DEFAULTS.items():
        assert environment[name] == f"${{{name}:-{default}}}"
        monkeypatch.setenv(name, default)

    settings = Settings()

    assert settings.llm_enabled is False
    assert settings.llm_api_key.get_secret_value() == ""
    assert settings.tmdb_enabled is False
    assert settings.tmdb_read_access_token.get_secret_value() == ""


def test_an_enabled_llm_without_its_key_is_rejected():
    with pytest.raises(ValidationError) as error:
        Settings(llm_enabled=True)

    assert "LLM_API_KEY" in str(error.value)


def test_an_enabled_tmdb_without_its_token_is_rejected():
    with pytest.raises(ValidationError) as error:
        Settings(tmdb_enabled=True)

    assert "TMDB_READ_ACCESS_TOKEN" in str(error.value)


def test_the_application_starts_with_every_provider_disabled():
    application = create_app()

    with TestClient(application) as client:
        response = client.get("/health")

    assert Settings().llm_enabled is False
    assert Settings().tmdb_enabled is False
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("path", COMPOSE_FILES)
def test_both_deployments_allow_an_in_flight_movie_query_to_finish(path):
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert document["services"]["api"]["stop_grace_period"] == "60s"


def test_proxy_keeps_a_longer_finite_deadline_only_for_movie_query():
    config = (ROOT / "ops/nginx/ai-researcher.conf").read_text(encoding="utf-8")
    query = re.search(r"location = /api/v1/movie-research/query \{([^}]*)\}", config)
    fallback = re.search(r"location / \{([^}]*)\}", config)

    assert query is not None
    assert fallback is not None
    assert "proxy_read_timeout 90s;" in query.group(1)
    assert "proxy_read_timeout 30s;" in fallback.group(1)
    assert "proxy_connect_timeout 5s;" in query.group(1)
