"""Tests of the database reachability probe."""

from app.core.database import check_database

UNREACHABLE_URL = "postgresql+psycopg://user:password@127.0.0.1:1/database"


def test_an_unconfigured_database_is_not_reachable():
    assert check_database("") is False


def test_an_unreachable_database_is_not_reachable():
    assert check_database(UNREACHABLE_URL) is False


def test_a_malformed_connection_string_is_not_reachable():
    assert check_database("not-a-connection-string") is False
