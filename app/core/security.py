"""Authorization of the versioned API.

The stage has one client and one key: the key configured as ``API_KEY`` and sent in the
``X-API-Key`` header. The check lives here as a dependency, so the router that owns every
versioned endpoint can mount it once; a route added to that router later is protected
without being touched.

The key never leaves the configuration: the rejection is fixed text, so neither the
configured value nor the received header can be read back from a response.
"""

from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

from app.core.config import Settings, get_settings

API_KEY_HEADER_NAME = "X-API-Key"
REJECTION_DETAIL = "Invalid or missing API key"

api_key_header = APIKeyHeader(name=API_KEY_HEADER_NAME, auto_error=False)


def require_api_key(
    api_key: Annotated[str | None, Depends(api_key_header)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Reject a request that does not carry the configured key.

    A missing header, a value that differs from the configured key and an empty
    configuration all end in the same rejection. The empty configuration is checked first, so
    an unconfigured service fails closed: an empty value is never treated as permission.
    """
    expected = settings.api_key.get_secret_value()

    if not expected or api_key is None:
        raise _rejection()

    if not compare_digest(api_key.encode("utf-8"), expected.encode("utf-8")):
        raise _rejection()


def _rejection() -> HTTPException:
    """Build the answer of a rejected request without echoing either value."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=REJECTION_DETAIL,
    )
