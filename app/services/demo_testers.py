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
import json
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

SESSION_COOKIE_NAME = "demo_session"
SESSION_TTL_SECONDS = 12 * 60 * 60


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


def _base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _base64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode((value + padding).encode("ascii"))


def create_session_token(
    username: str,
    secret: str,
    *,
    lifetime_seconds: int = SESSION_TTL_SECONDS,
    now: datetime | None = None,
) -> str:
    """Create a signed stateless demo session token with username and expiry."""
    current_time = now if now is not None else utc_now()
    expires_at = int(current_time.timestamp()) + lifetime_seconds
    payload = json.dumps(
        {"u": username, "exp": expires_at},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    encoded_payload = _base64url_encode(payload)
    signature = hmac.new(
        secret.encode("utf-8"), encoded_payload.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{encoded_payload}.{_base64url_encode(signature)}"


def read_session_token(
    token: str,
    secret: str,
    *,
    now: datetime | None = None,
) -> str | None:
    """Verify a demo session token and return its username, or ``None``."""
    if not isinstance(token, str) or not token or not secret:
        return None
    parts = token.split(".")
    if len(parts) != 2:
        return None
    encoded_payload, signature = parts
    try:
        expected_signature = hmac.new(
            secret.encode("utf-8"), encoded_payload.encode("ascii"), hashlib.sha256
        ).digest()
        supplied_signature = _base64url_decode(signature)
    except (binascii.Error, UnicodeEncodeError, ValueError):
        return None
    if not hmac.compare_digest(supplied_signature, expected_signature):
        return None
    try:
        payload = json.loads(_base64url_decode(encoded_payload).decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, ValueError, TypeError):
        return None
    if not isinstance(payload, dict):
        return None
    username = payload.get("u")
    expires_at = payload.get("exp")
    if (
        not isinstance(username, str)
        or not username
        or isinstance(expires_at, bool)
        or not isinstance(expires_at, int)
    ):
        return None
    current_time = now if now is not None else utc_now()
    if expires_at <= int(current_time.timestamp()):
        return None
    return username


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

    def get_tester(self, username: str) -> DemoTester | None:
        """Return one tester by canonical username, or ``None``."""
        try:
            normalized = normalize_username(username)
        except DemoTesterError:
            return None
        return self._repository.get_by_username(normalized)

    def authenticate(self, username: str, secret: str) -> DemoTester | None:
        """Verify credentials and return the tester when active or suspended."""
        tester = self.get_tester(username)
        if tester is None:
            return None
        if not verify_secret(secret, tester.secret_hash):
            return None
        if tester_status(tester) not in (STATUS_ACTIVE, STATUS_SUSPENDED):
            return None
        return tester

    def _get(self, username: str) -> DemoTester:
        normalized = normalize_username(username)
        tester = self._repository.get_by_username(normalized)
        if tester is None:
            raise DemoTesterError("unknown tester")
        return tester
