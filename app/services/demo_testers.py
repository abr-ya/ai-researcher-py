"""Business rules for temporary demo testers.

Keys are short generated values stored as plaintext and never written to any
log; the same column also holds the ``pbkdf2_sha256$...`` hash form, so the
rehash escalation stays a data-only rewrite with no code change. The operator
commands enforce the username shape, the terminal revocation rule, the
mandatory access period and the suspension toggle; session verification for
the demo routes builds on the same helpers.
"""

import base64
import binascii
import hashlib
import hmac
import json
import re
import secrets
import time
from collections import OrderedDict
from collections.abc import Callable
from datetime import datetime, timedelta

from app.models.demo_tester import DemoTester, utc_now
from app.repositories.demo_testers import DemoTesterRepository

USERNAME_PATTERN = re.compile(r"^[a-z0-9._-]{1,64}$")
HASH_ALGORITHM = "pbkdf2_sha256"
HASH_PREFIX = f"{HASH_ALGORITHM}$"
HASH_ITERATIONS = 600_000
SALT_BYTES = 16
DERIVED_KEY_BYTES = 32
SECRET_BYTES = 6
DEFAULT_ACCESS_DAYS = 14

STATUS_ACTIVE = "active"
STATUS_SUSPENDED = "suspended"
STATUS_EXPIRED = "expired"
STATUS_REVOKED = "revoked"

AUTH_OK = "ok"
AUTH_EXPIRED = "expired"
AUTH_REFUSED = "refused"

SESSION_COOKIE_NAME = "demo_session"
SESSION_TTL_SECONDS = 12 * 60 * 60

THROTTLE_FAILURE_LIMIT = 5
THROTTLE_BLOCK_SECONDS = 15 * 60
THROTTLE_MAX_ENTRIES = 1024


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
    """Generate the one-time tester key (8 URL-safe characters, ~48 bits)."""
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


def verify_secret(secret: str, stored: str) -> bool:
    """Check a tester key against its stored form in constant time.

    A stored value in the ``pbkdf2_sha256$...`` format is verified through the
    hash branch — kept for the data-only rehash escalation — anything else is a
    plaintext key compared directly.
    """
    if not isinstance(stored, str) or not stored:
        return False
    if not stored.startswith(HASH_PREFIX):
        return hmac.compare_digest(secret, stored)
    try:
        algorithm, iterations_text, salt_text, digest_text = stored.split("$")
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
        """Create one tester and return it with its one-time generated key."""
        normalized = normalize_username(username)
        lifetime = self._validated_days(days)
        if self._repository.get_by_username(normalized) is not None:
            raise DemoTesterError("username already exists")
        secret = generate_secret()
        expires_at = utc_now() + timedelta(days=lifetime)
        tester = self._repository.create(normalized, secret, expires_at)
        return tester, secret

    def show(self, username: str) -> DemoTester:
        """Return one tester so the operator can read its stored key."""
        return self._get(username)

    def reissue(self, username: str, days: int | None = None) -> tuple[DemoTester, str]:
        """Replace a tester's key and start a fresh access period."""
        tester = self._get(username)
        if tester.revoked_at is not None:
            raise DemoTesterError("tester is revoked")
        lifetime = self._validated_days(days)
        secret = generate_secret()
        tester.secret = secret
        tester.expires_at = utc_now() + timedelta(days=lifetime)
        self._repository.save(tester)
        return tester, secret

    @staticmethod
    def _validated_days(days: int | None) -> int:
        if days is None:
            return DEFAULT_ACCESS_DAYS
        if isinstance(days, bool) or not isinstance(days, int) or days <= 0:
            raise DemoTesterError("days must be a positive integer")
        return days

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

    def verify_credentials(self, username: str, secret: str) -> tuple[str, DemoTester | None]:
        """Verify credentials and classify the outcome for the session route.

        Returns ``(AUTH_OK, tester)`` for an active or suspended tester,
        ``(AUTH_EXPIRED, tester)`` when the key is correct but the access
        period has passed — so the route can answer distinguishably without
        leaking the username to a wrong key — and ``(AUTH_REFUSED, None)``
        for every other case.
        """
        tester = self.get_tester(username)
        if tester is None or not verify_secret(secret, tester.secret):
            return AUTH_REFUSED, None
        state = tester_status(tester)
        if state == STATUS_REVOKED:
            return AUTH_REFUSED, None
        if state == STATUS_EXPIRED:
            return AUTH_EXPIRED, tester
        return AUTH_OK, tester

    def _get(self, username: str) -> DemoTester:
        normalized = normalize_username(username)
        tester = self._repository.get_by_username(normalized)
        if tester is None:
            raise DemoTesterError("unknown tester")
        return tester


class SignInThrottle:
    """Bounded per-username counter of consecutive failed sign-ins.

    The fifth consecutive failure blocks the username for ``block_seconds``
    from that failure. Attempts inside the block are refused without a
    credential check and without extending the block; a successful sign-in and
    the end of the block reset the counting. Entries whose block has ended are
    dropped on every check and the least recently used entries are evicted at a
    fixed size cap, so the store stays bounded. The counter lives in the
    process only (the service runs a single uvicorn worker) and resets on
    restart.
    """

    def __init__(
        self,
        *,
        failure_limit: int = THROTTLE_FAILURE_LIMIT,
        block_seconds: int = THROTTLE_BLOCK_SECONDS,
        max_entries: int = THROTTLE_MAX_ENTRIES,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._failure_limit = failure_limit
        self._block_seconds = block_seconds
        self._max_entries = max_entries
        self._clock = clock
        # username -> (consecutive failures, blocked_until; 0.0 means not blocked)
        self._entries: OrderedDict[str, tuple[int, float]] = OrderedDict()

    def check(self, username: str, *, now: float | None = None) -> bool:
        """Return whether a sign-in attempt for the username may proceed."""
        moment = self._clock() if now is None else now
        self._drop_expired(moment)
        entry = self._entries.get(username)
        if entry is None:
            return True
        _, blocked_until = entry
        if blocked_until:
            if moment < blocked_until:
                self._entries.move_to_end(username)
                return False
            del self._entries[username]
            return True
        self._entries.move_to_end(username)
        return True

    def record_failure(self, username: str, *, now: float | None = None) -> None:
        """Count one failed attempt, blocking the username on the limit."""
        moment = self._clock() if now is None else now
        self._drop_expired(moment)
        entry = self._entries.get(username)
        if entry is not None and entry[1] and moment >= entry[1]:
            entry = None
        failures = (entry[0] + 1) if entry is not None else 1
        blocked_until = (
            moment + self._block_seconds if failures >= self._failure_limit else 0.0
        )
        self._entries[username] = (failures, blocked_until)
        self._entries.move_to_end(username)
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)

    def record_success(self, username: str) -> None:
        """Reset the counting for a username after a successful sign-in."""
        self._entries.pop(username, None)

    def _drop_expired(self, moment: float) -> None:
        for name, (_, blocked_until) in list(self._entries.items()):
            if blocked_until and moment >= blocked_until:
                del self._entries[name]
