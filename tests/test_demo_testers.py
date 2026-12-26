"""Tests of the temporary demo tester storage, operator commands and wrapper."""

import base64
import json
import os
import re
import stat
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import CheckConstraint, DateTime, String, UniqueConstraint, Uuid
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.schema import CreateTable

from app.cli.demo_testers import main as cli_main
from app.models.base import Base
from app.models.demo_model_interaction import DemoModelInteraction
from app.models.demo_tester import DemoTester
from app.repositories.demo_testers import DemoTesterRepository
from app.services.demo_testers import (
    AUTH_EXPIRED,
    AUTH_OK,
    AUTH_REFUSED,
    DEFAULT_ACCESS_DAYS,
    HASH_ITERATIONS,
    THROTTLE_BLOCK_SECONDS,
    THROTTLE_FAILURE_LIMIT,
    DemoTesterError,
    DemoTesterService,
    SignInThrottle,
    generate_secret,
    hash_secret,
    normalize_username,
    verify_secret,
)
from app.services.demo_testers import (
    tester_status as status_of,
)

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "ops" / "demo-testers.sh"
FIXED_NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
DIGEST_REF = "ghcr.io/abr-ya/ai-researcher-py@sha256:" + "a" * 64
SECRET_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8}$")


@pytest.fixture
def session(test_engine) -> Iterator[Session]:
    factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    with factory() as session:
        yield session


@pytest.fixture
def service(session: Session) -> DemoTesterService:
    return DemoTesterService(DemoTesterRepository(session))


@pytest.fixture
def cli_session_factory(test_engine, monkeypatch: pytest.MonkeyPatch):
    factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr("app.cli.demo_testers.get_session_factory", lambda: factory)
    return factory


def test_the_demo_tester_table_is_declared_once():
    assert DemoTester.__tablename__ == "demo_testers"
    assert DemoModelInteraction.__tablename__ == "demo_model_interactions"
    assert set(Base.metadata.tables) == {"research", "demo_testers", "demo_model_interactions"}


def test_the_demo_tester_columns_match_the_contract():
    columns = DemoTester.__table__.columns

    assert [column.name for column in columns] == [
        "id",
        "username",
        "secret",
        "expires_at",
        "revoked_at",
        "suspended_at",
        "created_at",
        "updated_at",
    ]
    assert isinstance(columns["id"].type, Uuid)
    assert columns["id"].primary_key is True
    assert columns["id"].default is not None
    assert isinstance(columns["username"].type, String)
    assert columns["username"].type.length == 64
    assert columns["username"].unique is True
    assert columns["username"].nullable is False
    assert isinstance(columns["secret"].type, String)
    # wide enough for the plaintext key and the pbkdf2 hash of the rehash path
    assert columns["secret"].type.length == 255
    assert columns["secret"].nullable is False
    assert isinstance(columns["expires_at"].type, DateTime)
    assert columns["expires_at"].type.timezone is True
    assert columns["expires_at"].nullable is False
    for name in ("revoked_at", "suspended_at"):
        assert isinstance(columns[name].type, DateTime)
        assert columns[name].type.timezone is True
        assert columns[name].nullable is True
    for name in ("created_at", "updated_at"):
        assert isinstance(columns[name].type, DateTime)
        assert columns[name].type.timezone is True
        assert columns[name].nullable is False


def test_the_demo_tester_table_has_the_named_constraints():
    constraints = DemoTester.__table__.constraints
    checks = {
        str(constraint.sqltext)
        for constraint in constraints
        if isinstance(constraint, CheckConstraint)
    }
    unique = [
        constraint
        for constraint in constraints
        if isinstance(constraint, UniqueConstraint)
    ]

    assert checks == {
        "length(btrim(username)) > 0",
        "length(btrim(secret)) > 0",
    }
    assert len(unique) == 1
    assert [column.name for column in unique[0].columns] == ["username"]


def test_the_demo_tester_table_compiles_for_postgresql():
    ddl = str(CreateTable(DemoTester.__table__).compile(dialect=postgresql.dialect()))

    assert "CREATE TABLE demo_testers" in ddl
    assert "id UUID NOT NULL" in ddl
    assert "username VARCHAR(64) NOT NULL" in ddl
    assert "secret VARCHAR(255) NOT NULL" in ddl
    assert "expires_at TIMESTAMP WITH TIME ZONE NOT NULL" in ddl
    assert "created_at TIMESTAMP WITH TIME ZONE NOT NULL" in ddl
    assert "CONSTRAINT pk_demo_testers PRIMARY KEY (id)" in ddl
    assert "CONSTRAINT uq_demo_testers_username UNIQUE (username)" in ddl
    assert (
        "CONSTRAINT ck_demo_testers_username_not_blank CHECK (length(btrim(username)) > 0)"
    ) in ddl
    assert (
        "CONSTRAINT ck_demo_testers_secret_not_blank "
        "CHECK (length(btrim(secret)) > 0)" in ddl
    )


@pytest.mark.parametrize(
    ("expires_at", "suspended_at", "revoked_at", "expected"),
    [
        pytest.param(
            FIXED_NOW + timedelta(days=1), None, None, "active", id="active"
        ),
        pytest.param(FIXED_NOW, None, None, "expired", id="expiry-at-now"),
        pytest.param(FIXED_NOW - timedelta(seconds=1), None, None, "expired", id="expired"),
        pytest.param(
            FIXED_NOW + timedelta(days=1), FIXED_NOW, None, "suspended", id="suspended"
        ),
        pytest.param(
            FIXED_NOW - timedelta(seconds=1), FIXED_NOW, None, "expired", id="expired-wins"
        ),
        pytest.param(
            FIXED_NOW + timedelta(days=1), FIXED_NOW, FIXED_NOW, "revoked", id="revoked-wins"
        ),
    ],
)
def test_the_tester_status_has_the_documented_precedence(
    expires_at, suspended_at, revoked_at, expected
):
    tester = DemoTester(
        username="alice",
        secret="key12345",
        expires_at=expires_at,
        suspended_at=suspended_at,
        revoked_at=revoked_at,
    )

    assert status_of(tester, now=FIXED_NOW) == expected


def test_a_username_is_normalized():
    assert normalize_username("  Alice.1  ") == "alice.1"


@pytest.mark.parametrize(
    "username",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="blank"),
        pytest.param("bad name", id="space"),
        pytest.param("a" * 65, id="too-long"),
        pytest.param("a/b", id="slash"),
        pytest.param("a@b", id="at"),
        pytest.param(None, id="none"),
        pytest.param(42, id="not-a-string"),
    ],
)
def test_an_invalid_username_is_rejected(username):
    with pytest.raises(DemoTesterError):
        normalize_username(username)


def test_a_generated_secret_is_the_documented_short_key():
    secret = generate_secret()

    assert len(secret) == 8
    assert SECRET_PATTERN.fullmatch(secret)


def test_a_hash_stays_verifiable_through_the_rehash_branch():
    stored = hash_secret("tester-secret")

    algorithm, iterations, salt_text, digest_text = stored.split("$")
    assert algorithm == "pbkdf2_sha256"
    assert iterations == str(HASH_ITERATIONS) == "600000"
    assert len(base64.b64decode(salt_text, validate=True)) == 16
    assert len(base64.b64decode(digest_text, validate=True)) == 32
    assert "tester-secret" not in stored
    assert verify_secret("tester-secret", stored) is True
    assert verify_secret("wrong-secret", stored) is False


def test_two_hashes_of_the_same_secret_differ():
    first = hash_secret("same-secret")
    second = hash_secret("same-secret")

    assert first != second
    assert verify_secret("same-secret", first) is True
    assert verify_secret("same-secret", second) is True


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param("", id="empty"),
        pytest.param("pbkdf2_sha256$0$AA==$AA==", id="zero-iterations"),
        pytest.param("other$1000$AA==$AA==", id="unknown-algorithm"),
        pytest.param("pbkdf2_sha256$1000$!!!$AA==", id="bad-base64"),
        pytest.param("pbkdf2_sha256$1000$AA==$", id="empty-digest"),
        pytest.param("pbkdf2_sha256$1000$AA==$AA==$extra", id="too-many-parts"),
    ],
)
def test_verify_secret_rejects_malformed_hashes(stored):
    assert verify_secret("secret", stored) is False


def test_the_stored_form_is_self_describing():
    # plaintext storage is the default, the pbkdf2 branch coexists in the column
    assert verify_secret("key12345", "key12345") is True
    assert verify_secret("key12345", "other-key") is False
    assert verify_secret("key12345", hash_secret("key12345")) is True


def test_a_tester_is_added_with_a_generated_key_and_the_default_period(
    service, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr("app.services.demo_testers.utc_now", lambda: FIXED_NOW)

    tester, secret = service.add("  Alice  ")

    assert tester.username == "alice"
    assert tester.expires_at == FIXED_NOW + timedelta(days=DEFAULT_ACCESS_DAYS)
    assert tester.revoked_at is None
    assert tester.suspended_at is None
    assert tester.secret == secret
    assert len(secret) == 8
    assert status_of(tester, now=FIXED_NOW) == "active"

    with pytest.raises(DemoTesterError, match="username already exists"):
        service.add("alice")


def test_adding_with_days_sets_the_expiry(service, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.services.demo_testers.utc_now", lambda: FIXED_NOW)

    tester, _ = service.add("bob", days=7)

    assert tester.expires_at == FIXED_NOW + timedelta(days=7)
    assert status_of(tester, now=FIXED_NOW) == "active"
    assert status_of(tester, now=FIXED_NOW + timedelta(days=7)) == "expired"


@pytest.mark.parametrize("days", [0, -1, True, 1.5, "7"])
def test_invalid_lifetimes_are_rejected(service, days):
    with pytest.raises(DemoTesterError, match="days must be a positive integer"):
        service.add("bob", days=days)

    assert service.list() == []


def test_show_returns_the_stored_key(service):
    tester, secret = service.add("alice")

    shown = service.show("ALICE")

    assert shown.username == "alice"
    assert shown.secret == secret
    with pytest.raises(DemoTesterError, match="unknown tester"):
        service.show("nobody")


def test_reissue_replaces_the_key_and_renews_the_period(
    service, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr("app.services.demo_testers.utc_now", lambda: FIXED_NOW)

    tester, first = service.add("alice", days=1)
    assert tester.expires_at == FIXED_NOW + timedelta(days=1)

    reissued, second = service.reissue("alice", days=7)

    assert second != first
    assert reissued.secret == second
    assert reissued.expires_at == FIXED_NOW + timedelta(days=7)
    assert service.verify_credentials("alice", first) == (AUTH_REFUSED, None)
    assert service.verify_credentials("alice", second)[0] == AUTH_OK


def test_reissue_defaults_to_the_14_day_period(service, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.services.demo_testers.utc_now", lambda: FIXED_NOW)

    tester, _ = service.add("alice", days=1)
    reissued, _ = service.reissue("alice")

    assert reissued.expires_at == FIXED_NOW + timedelta(days=DEFAULT_ACCESS_DAYS)


def test_reissue_refuses_a_revoked_tester_and_keeps_suspension(
    service, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr("app.services.demo_testers.utc_now", lambda: FIXED_NOW)

    service.add("alice")
    service.suspend("alice")
    reissued, _ = service.reissue("alice")

    assert reissued.suspended_at is not None
    assert status_of(reissued) == "suspended"

    service.revoke("alice")
    with pytest.raises(DemoTesterError, match="tester is revoked"):
        service.reissue("alice")

    with pytest.raises(DemoTesterError, match="unknown tester"):
        service.reissue("nobody")


def test_verify_credentials_classifies_the_documented_outcomes(
    service, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr("app.services.demo_testers.utc_now", lambda: FIXED_NOW)

    _, alice_key = service.add("alice")
    _, bob_key = service.add("bob", days=1)
    service.revoke("bob")

    outcome, tester = service.verify_credentials("alice", alice_key)
    assert outcome == AUTH_OK
    assert tester is not None and tester.username == "alice"
    assert service.verify_credentials("nobody", alice_key) == (AUTH_REFUSED, None)
    assert service.verify_credentials("alice", "wrong-key") == (AUTH_REFUSED, None)
    assert service.verify_credentials("bob", bob_key) == (AUTH_REFUSED, None)

    _, carol_key = service.add("carol", days=1)
    expired = service._repository.get_by_username("carol")
    expired.expires_at = FIXED_NOW - timedelta(seconds=1)
    service._repository.save(expired)
    outcome, tester = service.verify_credentials("carol", carol_key)
    assert outcome == AUTH_EXPIRED
    assert tester is not None and tester.username == "carol"
    assert service.verify_credentials("carol", "wrong-key") == (AUTH_REFUSED, None)


def test_verify_credentials_accepts_the_hash_form_of_the_stored_key(service):
    # the rehash escalation stays a data-only rewrite: a hashed row still signs in
    _, key = service.add("alice")
    stored_hash = hash_secret(key)
    tester = service._repository.get_by_username("alice")
    tester.secret = stored_hash
    service._repository.save(tester)

    outcome, verified = service.verify_credentials("alice", key)
    assert outcome == AUTH_OK
    assert verified is not None and verified.secret == stored_hash
    assert service.verify_credentials("alice", "wrong-key") == (AUTH_REFUSED, None)


def test_suspend_activate_and_revoke_change_the_tester_state(service):
    service.add("alice")

    suspended = service.suspend("ALICE")
    assert suspended.suspended_at is not None
    assert status_of(suspended) == "suspended"
    assert service.suspend("alice").suspended_at == suspended.suspended_at

    activated = service.activate("alice")
    assert activated.suspended_at is None
    assert status_of(activated) == "active"
    assert service.activate("alice").suspended_at is None

    revoked = service.revoke("alice")
    assert revoked.revoked_at is not None
    assert status_of(revoked) == "revoked"
    assert service.revoke("alice").revoked_at == revoked.revoked_at

    with pytest.raises(DemoTesterError, match="tester is revoked"):
        service.suspend("alice")
    with pytest.raises(DemoTesterError, match="tester is revoked"):
        service.activate("alice")


@pytest.mark.parametrize("action", ["suspend", "activate", "revoke"])
def test_an_unknown_tester_is_rejected(service, action):
    with pytest.raises(DemoTesterError, match="unknown tester"):
        getattr(service, action)("nobody")


def test_testers_are_listed_by_username(service):
    for username in ("carol", "alice", "bob"):
        service.add(username)

    assert [tester.username for tester in service.list()] == ["alice", "bob", "carol"]


def test_the_cli_prints_the_generated_key_once_and_stores_it_plaintext(
    cli_session_factory, capsys
):
    code = cli_main(["add", " Alice ", "--days", "7"])
    captured = capsys.readouterr()

    assert code == 0
    lines = dict(line.split(": ", 1) for line in captured.out.splitlines())
    secret = lines["secret"]
    assert lines["username"] == "alice"
    assert len(secret) == 8
    assert SECRET_PATTERN.fullmatch(secret)
    assert secret not in captured.err

    with cli_session_factory() as session:
        tester = DemoTesterRepository(session).get_by_username("alice")
        assert tester is not None
        assert tester.secret == secret


def test_the_cli_show_and_reissue_commands_manage_the_key(
    cli_session_factory, capsys, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr("app.services.demo_testers.utc_now", lambda: FIXED_NOW)

    assert cli_main(["add", "alice", "--days", "1"]) == 0
    first = dict(
        line.split(": ", 1) for line in capsys.readouterr().out.splitlines()
    )["secret"]

    assert cli_main(["show", "ALICE"]) == 0
    shown = dict(
        line.split(": ", 1) for line in capsys.readouterr().out.splitlines()
    )
    assert shown["username"] == "alice"
    assert shown["secret"] == first
    assert shown["expires_at"] == (FIXED_NOW + timedelta(days=1)).isoformat()

    assert cli_main(["reissue", "alice", "--days", "7"]) == 0
    reissued = dict(
        line.split(": ", 1) for line in capsys.readouterr().out.splitlines()
    )
    assert reissued["secret"] != first
    assert reissued["expires_at"] == (FIXED_NOW + timedelta(days=7)).isoformat()

    with cli_session_factory() as session:
        tester = DemoTesterRepository(session).get_by_username("alice")
        assert tester is not None
        assert tester.secret == reissued["secret"]

    assert cli_main(["reissue", "alice"]) == 0
    redefaulted = dict(
        line.split(": ", 1) for line in capsys.readouterr().out.splitlines()
    )
    assert redefaulted["expires_at"] == (
        FIXED_NOW + timedelta(days=DEFAULT_ACCESS_DAYS)
    ).isoformat()


def test_the_cli_reissue_refuses_a_revoked_tester(cli_session_factory, capsys):
    assert cli_main(["add", "alice"]) == 0
    capsys.readouterr()
    assert cli_main(["revoke", "alice"]) == 0
    capsys.readouterr()

    assert cli_main(["reissue", "alice"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip() == "error: tester is revoked"

    assert cli_main(["show", "nobody"]) == 2
    assert capsys.readouterr().err.strip() == "error: unknown tester"


def test_the_cli_lists_and_changes_tester_states(cli_session_factory, capsys):
    assert cli_main(["add", "alice"]) == 0
    capsys.readouterr()
    assert cli_main(["add", "bob"]) == 0
    capsys.readouterr()

    assert cli_main(["suspend", "bob"]) == 0
    assert "status: suspended" in capsys.readouterr().out

    assert cli_main(["list"]) == 0
    listed = capsys.readouterr().out
    assert "username\tstatus\texpires_at" in listed
    assert "alice\tactive\t" in listed
    assert "\t-\n" not in listed
    assert "bob\tsuspended\t" in listed

    assert cli_main(["activate", "bob"]) == 0
    assert "status: active" in capsys.readouterr().out
    assert cli_main(["revoke", "alice"]) == 0
    assert "status: revoked" in capsys.readouterr().out

    assert cli_main(["list"]) == 0
    listed = capsys.readouterr().out
    assert "alice\trevoked\t" in listed
    # the stored key never appears in list output
    with cli_session_factory() as session:
        tester = DemoTesterRepository(session).get_by_username("alice")
        assert tester is not None
        assert tester.secret not in listed


def test_the_cli_reports_safe_errors_without_tracebacks(cli_session_factory, capsys):
    assert cli_main(["revoke", "nobody"]) == 2
    error = capsys.readouterr().err
    assert error.strip() == "error: unknown tester"
    assert "Traceback" not in error

    assert cli_main(["add", "alice"]) == 0
    capsys.readouterr()
    assert cli_main(["add", "alice"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip() == "error: username already exists"

    assert cli_main(["add", "bob", "--days", "0"]) == 2
    assert "days must be a positive integer" in capsys.readouterr().err

    assert cli_main(["add", "Bad Name"]) == 2
    assert "username must be" in capsys.readouterr().err


def test_the_cli_hides_a_database_failure(monkeypatch, capsys):
    def broken_factory():
        raise SQLAlchemyError("postgresql://user:secret@host/db is unavailable")

    monkeypatch.setattr("app.cli.demo_testers.get_session_factory", broken_factory)

    assert cli_main(["list"]) == 1
    captured = capsys.readouterr()
    assert captured.err.strip() == "error: the demo tester store is unavailable"
    assert "secret" not in captured.err
    assert "postgresql" not in captured.err


def test_the_wrapper_is_executable_and_parses():
    assert WRAPPER.stat().st_mode & stat.S_IXUSR

    result = subprocess.run(["bash", "-n", str(WRAPPER)], capture_output=True, text=True)

    assert result.returncode == 0, result.stderr


def _run_wrapper(tmp_path: Path, state: dict | None, arguments: list[str]):
    root = tmp_path / "root"
    (root / ".deploy").mkdir(parents=True)
    if state is not None:
        (root / ".deploy" / "release-state.json").write_text(
            json.dumps(state), encoding="utf-8"
        )
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_prefix = tmp_path / "docker-call"
    docker = bin_dir / "docker"
    docker.write_text(
        "#!/usr/bin/env bash\n"
        'printf \'%s\\n\' "$IMAGE_DIGEST" > "$WRAPPER_LOG.digest"\n'
        'printf \'%s\\n\' "$@" > "$WRAPPER_LOG.args"\n',
        encoding="utf-8",
    )
    docker.chmod(0o755)
    environment = {
        **os.environ,
        "ROOT": str(root),
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "WRAPPER_LOG": str(log_prefix),
    }
    result = subprocess.run(
        ["bash", str(WRAPPER), *arguments],
        capture_output=True,
        text=True,
        env=environment,
    )
    return result, log_prefix


def test_the_wrapper_runs_the_cli_in_a_one_off_container_from_the_recorded_digest(tmp_path):
    state = {
        "in_progress": None,
        "current": {"kind": "digest", "ref": DIGEST_REF, "image_id": "sha256:" + "a" * 64},
    }

    result, log = _run_wrapper(tmp_path, state, ["add", "alice", "--days", "7"])

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "docker-call.digest").read_text().strip() == DIGEST_REF
    arguments = (tmp_path / "docker-call.args").read_text().splitlines()
    assert arguments == [
        "compose",
        "-p",
        "ai-researcher",
        "-f",
        "compose.prod.yml",
        "run",
        "--rm",
        "--no-deps",
        "api",
        "python",
        "-m",
        "app.cli.demo_testers",
        "add",
        "alice",
        "--days",
        "7",
    ]


@pytest.mark.parametrize(
    ("state", "message"),
    [
        pytest.param(None, "release state is unavailable", id="missing-state"),
        pytest.param(
            {"in_progress": "release", "current": {"kind": "digest", "ref": DIGEST_REF}},
            "release is in progress",
            id="release-in-progress",
        ),
        pytest.param(
            {"in_progress": None, "current": {"kind": "source", "ref": "ai-researcher:0.1.0"}},
            "no verified digest",
            id="no-digest",
        ),
    ],
)
def test_the_wrapper_refuses_an_unsafe_release_state(tmp_path, state, message):
    result, _ = _run_wrapper(tmp_path, state, ["list"])

    assert result.returncode != 0
    assert message in result.stderr
    assert not (tmp_path / "docker-call.args").exists()


def test_the_fifth_consecutive_failure_blocks_the_username():
    clock = {"now": 0.0}
    throttle = SignInThrottle(clock=lambda: clock["now"])

    for _ in range(THROTTLE_FAILURE_LIMIT):
        assert throttle.check("alice") is True
        throttle.record_failure("alice")
    assert throttle.check("alice") is False

    # inside the block, further attempts are refused without extending it
    clock["now"] = THROTTLE_BLOCK_SECONDS - 1
    assert throttle.check("alice") is False
    assert throttle._entries["alice"][1] == THROTTLE_BLOCK_SECONDS

    # the block ends 15 minutes after the fifth failure
    clock["now"] = THROTTLE_BLOCK_SECONDS
    assert throttle.check("alice") is True
    assert "alice" not in throttle._entries


def test_a_blocked_username_is_reset_by_the_block_end_and_success():
    clock = {"now": 0.0}
    throttle = SignInThrottle(clock=lambda: clock["now"])

    for _ in range(THROTTLE_FAILURE_LIMIT):
        throttle.check("alice")
        throttle.record_failure("alice")
    assert throttle.check("alice") is False

    # the end of the block resets the counting: five new failures are needed
    clock["now"] = THROTTLE_BLOCK_SECONDS
    assert throttle.check("alice") is True
    throttle.record_failure("alice")
    assert throttle.check("alice") is True

    # a success resets the counting mid-way
    throttle.record_success("alice")
    assert "alice" not in throttle._entries
    for _ in range(THROTTLE_FAILURE_LIMIT - 1):
        throttle.check("alice")
        throttle.record_failure("alice")
    assert throttle.check("alice") is True


def test_the_throttle_uses_the_same_normalization_as_the_lookup():
    # the route feeds the throttle through normalize_username, as for the lookup
    throttle = SignInThrottle()

    for _ in range(THROTTLE_FAILURE_LIMIT):
        username = normalize_username("  Alice ")
        assert throttle.check(username) is True
        throttle.record_failure(username)

    assert throttle.check(normalize_username("ALICE")) is False


def test_the_throttle_stays_bounded():
    clock = {"now": 0.0}
    throttle = SignInThrottle(max_entries=8, clock=lambda: clock["now"])

    # block user0 first: it stays blocked for 900 seconds unless evicted
    for _ in range(THROTTLE_FAILURE_LIMIT):
        throttle.check("user0")
        throttle.record_failure("user0")
        clock["now"] += 1
    assert throttle.check("user0") is False

    for index in range(1, 21):
        throttle.check(f"user{index}")
        throttle.record_failure(f"user{index}")
        clock["now"] += 1

    assert len(throttle._entries) <= 8
    # user0 was the least recently used entry and was evicted despite its block
    assert throttle.check("user0") is True
    assert "user0" not in throttle._entries
