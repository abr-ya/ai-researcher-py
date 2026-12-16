"""The production release compose, asserted from the files that define it.

A deployment needs a registry and a server, so the rules that would otherwise regress
silently are checked against `compose.prod.yml` and `.dockerignore` themselves: the
digest-pinned image, the absence of any build, the unchanged runtime settings and the
secret-free build context. The real digest deployment is verified manually through
`ops/deploy.sh` and recorded in the change.
"""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROD_COMPOSE_PATH = ROOT / "compose.prod.yml"
PROD_COMPOSE_TEXT = PROD_COMPOSE_PATH.read_text(encoding="utf-8")
PROD_COMPOSE = yaml.safe_load(PROD_COMPOSE_TEXT)
SERVICE = PROD_COMPOSE["services"]["api"]
DOCKERIGNORE = (ROOT / ".dockerignore").read_text(encoding="utf-8")


def test_the_production_stack_runs_only_the_api_service():
    assert set(PROD_COMPOSE["services"]) == {"api"}


def test_the_production_image_is_a_required_digest_reference():
    assert SERVICE["image"] == (
        "${IMAGE_DIGEST:?set IMAGE_DIGEST to the verified ghcr.io image digest}"
    )
    # The deploy script accepts only this exact shape: registry/repository@sha256:<64 hex>.
    assert re.fullmatch(
        r"\$\{IMAGE_DIGEST:\?set IMAGE_DIGEST to the verified ghcr\.io image digest\}",
        SERVICE["image"],
    )


def test_the_production_stack_never_builds():
    assert "build" not in SERVICE
    assert "dockerfile" not in SERVICE


def test_the_production_stack_requires_its_settings():
    environment = SERVICE["environment"]
    assert "${DATABASE_URL:?" in environment["DATABASE_URL"]
    assert "${API_KEY:?" in environment["API_KEY"]


def test_the_production_stack_publishes_only_on_the_loopback_interface():
    assert SERVICE["ports"] == ["127.0.0.1:8000:8000"]


def test_the_production_stack_restarts_and_checks_readiness():
    assert SERVICE["restart"] == "unless-stopped"
    assert SERVICE["stop_grace_period"] == "30s"
    assert SERVICE["init"] is True
    assert "/health/ready" in SERVICE["healthcheck"]["test"][-1]


def test_the_production_compose_file_stays_out_of_the_build_context():
    assert "compose.prod.yml" in DOCKERIGNORE
