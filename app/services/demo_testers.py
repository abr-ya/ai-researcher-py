"""Business rules for temporary demo testers.

Secrets are generated once, hashed with stdlib pbkdf2_hmac and never stored or
logged in plaintext. The operator commands enforce the username shape, the
terminal revocation rule and the suspension toggle; session verification for
the demo routes builds on the same hash helpers.
"""

import base64
import binascii
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta

from app.models.demo_tester import DemoTester, utc_now
from app.repositories.demo_testers import DemoTesterRepository

USERNAME_PATTERN = re.compile(r"^[a-z0-9._-]{1,64}$")
HASH_ALGORITHM = "pbkdf2_sha256"
HASH_ITERATIONS = 600_000
SALT_BYTES = 16
DERIVED_KEY_BYTES = 32
SECRET_BYTES = 32

STATUS_ACTIVE = "active"
STATUS_SUSPENDED = "suspended"
STATUS_EXPIRED = "expired"
STATUS_REVOKED = "revoked"


class DemoTesterError(Exception):
    """A safe operator-facing error with a fixed message."""


def normalize_username(username: object) -> str:
    """Return the canonical tester username or raise a safe error."""
    if not isinstance(username, str):
        raise DemoTesterError("username must be a string")
    cleaned = username.strip().lower()
    if not USERNAME_PATTERN.fullmatch(cleaned):
        raise DemoTesterError(
            "username must be 1-64 characters from a-z, 0-9, dot, underscore or hyphen"
        )
    return cleaned


def generate_secret() -> str:
    """Generate the one-time tester secret (256 bits, URL-safe)."""
    return secrets.token_urlsafe(SECRET_BYTES)


def hash_secret(secret: str) -> str:
    """Hash a tester secret with stdlib pbkdf2_hmac in the stored format."""
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        secret.encode("utf-8"),
        salt,
        HASH_ITERATIONS,
        dklen=DERIVED_KEY_BYTES,
    )
    salt_text = base64.b64encode(salt).decode("ascii")
    digest_text = base64.b64encode(digest).decode("ascii")
    return f"{HASH_ALGORITHM}${HASH_ITERATIONS}${salt_text}${digest_text}"


def verify_secret(secret: str, stored_hash: str) -> bool:
    """Check a tester secret against a stored pbkdf2 hash in constant time."""
    try:
        algorithm, iterations_text, salt_text, digest_text = stored_hash.split("$")
        if algorithm != HASH_ALGORITHM:
            return False
        iterations = int(iterations_text)
        if iterations <= 0:
            return False
        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(digest_text, validate=True)
    except (binascii.Error, TypeError, ValueError):
        return False
    if not salt or not expected:
        return False
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        secret.encode("utf-8"),
        salt,
        iterations,
        dklen=len(expected),
    )
    return hmac.compare_digest(derived, expected)


def tester_status(tester: DemoTester, now: datetime | None = None) -> str:
    """Return the effective status of one tester record."""
    current_time = now if now is not None else utc_now()
    if tester.revoked_at is not None:
        return STATUS_REVOKED
    if tester.expires_at is not None and tester.expires_at <= current_time:
        return STATUS_EXPIRED
    if tester.suspended_at is not None:
        return STATUS_SUSPENDED
    return STATUS_ACTIVE


class DemoTesterService:
    """Operator operations over the demo testers repository."""

    def __init__(self, repository: DemoTesterRepository) -> None:
        self._repository = repository

    def add(self, username: str, days: int | None = None) -> tuple[DemoTester, str]:
        """Create one tester and return it with its one-time generated secret."""
        normalized = normalize_username(username)
        if days is not None and (
            isinstance(days, bool) or not isinstance(days, int) or days <= 0
        ):
            raise DemoTesterError("days must be a positive integer")
        if self._repository.get_by_username(normalized) is not None:
            raise DemoTesterError("username already exists")
        secret = generate_secret()
        expires_at = utc_now() + timedelta(days=days) if days is not None else None
        tester = self._repository.create(normalized, hash_secret(secret), expires_at)
        return tester, secret

    def suspend(self, username: str) -> DemoTester:
        """Suspend one tester without revoking its account."""
        tester = self._get(username)
        if tester.revoked_at is not None:
            raise DemoTesterError("tester is revoked")
        if tester.suspended_at is None:
            tester.suspended_at = utc_now()
            self._repository.save(tester)
        return tester

    def activate(self, username: str) -> DemoTester:
        """Clear a tester's suspension; a revoked tester stays revoked."""
        tester = self._get(username)
        if tester.revoked_at is not None:
            raise DemoTesterError("tester is revoked")
        if tester.suspended_at is not None:
            tester.suspended_at = None
            self._repository.save(tester)
        return tester

    def revoke(self, username: str) -> DemoTester:
        """Revoke one tester permanently; repeating the command is a no-op."""
        tester = self._get(username)
        if tester.revoked_at is None:
            tester.revoked_at = utc_now()
            self._repository.save(tester)
        return tester

    def list(self) -> list[DemoTester]:
        """Return every tester ordered by username."""
        return self._repository.list()

    def _get(self, username: str) -> DemoTester:
        normalized = normalize_username(username)
        tester = self._repository.get_by_username(normalized)
        if tester is None:
            raise DemoTesterError("unknown tester")
        return tester
