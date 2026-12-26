"""Tests of the application factory."""

import logging

from fastapi import FastAPI

from app.main import create_app


def test_the_factory_builds_an_application():
    assert isinstance(create_app(), FastAPI)


def test_the_application_title_comes_from_the_settings(monkeypatch):
    monkeypatch.setenv("APP_NAME", "Researcher")

    assert create_app().title == "Researcher"


def test_the_application_serves_the_openapi_document(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "openapi" in response.json()


def test_the_log_level_of_the_settings_is_applied(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    create_app()

    assert logging.getLogger().level == logging.DEBUG


def test_an_unknown_log_level_falls_back_to_info(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "verbose")

    create_app()

    assert logging.getLogger().level == logging.INFO


def test_an_application_installs_a_root_log_handler_when_none_exists():
    root = logging.getLogger()
    previous_handlers = root.handlers[:]
    previous_level = root.level
    root.handlers[:] = []
    try:
        create_app()
        assert any(
            isinstance(handler, logging.StreamHandler) for handler in root.handlers
        )
    finally:
        root.handlers[:] = previous_handlers
        root.setLevel(previous_level)
