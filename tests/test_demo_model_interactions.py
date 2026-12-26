"""Disposable-PostgreSQL checks for durable demo model admission and ownership."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.orm import sessionmaker

from app.models.demo_model_interaction import DemoModelInteraction
from app.models.demo_tester import DemoTester
from app.repositories.demo_model_interactions import DemoModelInteractionRepository

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
QUESTION_ID = "equality-v1"


@pytest.fixture
def factory(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def _tester(factory, username):
    with factory() as session:
        tester = DemoTester(
            username=username,
            secret="test-key",
            expires_at=NOW + timedelta(days=1),
        )
        session.add(tester)
        session.commit()
        return tester.id


def _reserve(factory, tester_id, *, now=NOW, per_tester=3, global_limit=20):
    with factory() as session:
        return DemoModelInteractionRepository(session).reserve(
            tester_id=tester_id,
            question_id=QUESTION_ID,
            per_tester_limit=per_tester,
            global_limit=global_limit,
            now=now,
        )


def _finish(factory, interaction_id, **kwargs):
    with factory() as session:
        return DemoModelInteractionRepository(session).finish(
            interaction_id=interaction_id,
            now=NOW + timedelta(seconds=1),
            **kwargs,
        )


def test_migration_adds_only_safe_record_fields(test_engine):
    assert "demo_model_interactions" in inspect(test_engine).get_table_names()
    columns = {column["name"] for column in inspect(test_engine).get_columns(
        "demo_model_interactions"
    )}
    assert columns == {
        "id", "tester_id", "question_id", "outcome", "answer",
        "input_tokens", "output_tokens", "started_at", "completed_at", "duration_ms",
    }
    assert not columns & {"secret", "api_key", "prompt", "cookie", "provider_error"}


def test_reservation_and_finalization_are_durable(factory):
    tester_id = _tester(factory, "alice")
    admitted = _reserve(factory, tester_id)
    assert admitted.reason == "admitted"
    assert admitted.interaction.outcome == "reserved"

    completed = _finish(
        factory,
        admitted.interaction.id,
        outcome="succeeded",
        answer="Равенство двух выражений.",
        input_tokens=8,
        output_tokens=5,
    )
    assert completed.outcome == "succeeded"
    assert completed.duration_ms == 1000
    with factory() as session:
        record = session.get(DemoModelInteraction, admitted.interaction.id)
        assert record.answer == "Равенство двух выражений."
        assert record.tester_id == tester_id
        assert record.completed_at is not None


def test_concurrent_admission_allows_only_one_call(factory):
    tester_id = _tester(factory, "alice")
    with ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(
            lambda _: _reserve(factory, tester_id), range(5)
        ))
    assert [result.reason for result in results].count("admitted") == 1
    assert [result.reason for result in results].count("busy") == 4
    with factory() as session:
        assert len(list(session.scalars(select(DemoModelInteraction)))) == 1


def test_per_tester_and_global_lifetime_limits_include_failures(factory):
    alice = _tester(factory, "alice")
    bob = _tester(factory, "bob")
    first = _reserve(factory, alice, per_tester=2, global_limit=3)
    _finish(factory, first.interaction.id, outcome="failed")
    second = _reserve(factory, alice, per_tester=2, global_limit=3)
    _finish(factory, second.interaction.id, outcome="failed")
    assert _reserve(factory, alice, per_tester=2, global_limit=3).reason == "limit"
    third = _reserve(factory, bob, per_tester=2, global_limit=3)
    _finish(factory, third.interaction.id, outcome="failed")
    assert _reserve(factory, bob, per_tester=2, global_limit=3).reason == "limit"
    with factory() as session:
        assert len(list(session.scalars(select(DemoModelInteraction)))) == 3


def test_stale_reservation_reconciles_without_refunding_budget(factory):
    alice = _tester(factory, "alice")
    first = _reserve(factory, alice, per_tester=2)
    assert _reserve(factory, alice, now=NOW + timedelta(seconds=29)).reason == "busy"
    second = _reserve(factory, alice, now=NOW + timedelta(seconds=31), per_tester=2)
    assert second.reason == "admitted"
    with factory() as session:
        assert session.get(DemoModelInteraction, first.interaction.id).outcome == "failed"
    assert _reserve(factory, alice, now=NOW + timedelta(seconds=32), per_tester=2).reason == "limit"


def test_history_and_totals_are_tester_isolated(factory):
    alice = _tester(factory, "alice")
    bob = _tester(factory, "bob")
    alice_first = _reserve(factory, alice)
    _finish(
        factory, alice_first.interaction.id,
        outcome="succeeded", answer="First", input_tokens=4, output_tokens=2,
    )
    bob_first = _reserve(factory, bob)
    _finish(
        factory, bob_first.interaction.id,
        outcome="succeeded", answer="Private", input_tokens=99, output_tokens=99,
    )
    alice_second = _reserve(factory, alice, now=NOW + timedelta(seconds=2))
    _finish(
        factory, alice_second.interaction.id,
        outcome="succeeded", answer="Second",
    )
    with factory() as session:
        repository = DemoModelInteractionRepository(session)
        assert [item.id for item in repository.list_for_tester(alice, limit=3)] == [
            alice_second.interaction.id, alice_first.interaction.id,
        ]
        assert repository.totals_for_tester(alice).attempts == 2
        assert repository.totals_for_tester(alice).input_tokens == 4
        assert repository.totals_for_tester(alice).output_tokens == 2
        assert repository.totals_for_tester(alice).unknown_usage == 1
        assert repository.list_for_tester(bob, limit=3)[0].answer == "Private"
        assert repository.totals_for_tester(bob).attempts == 1


def test_empty_history_keeps_usage_unknown(factory):
    alice = _tester(factory, "alice")
    with factory() as session:
        repository = DemoModelInteractionRepository(session)
        assert repository.list_for_tester(alice, limit=3) == []
        assert repository.totals_for_tester(alice).attempts == 0
        assert repository.totals_for_tester(alice).unknown_usage == 0
        assert repository.totals_for_tester(alice).input_tokens is None
        assert repository.totals_for_tester(alice).output_tokens is None
