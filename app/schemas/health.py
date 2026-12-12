"""Wire format of the health endpoints."""

from typing import Literal

from pydantic import BaseModel


class HealthStatus(BaseModel):
    """Answer of the liveness endpoint."""

    status: Literal["ok"] = "ok"


class ReadinessStatus(BaseModel):
    """Answer of the readiness endpoint.

    The readiness endpoint is a status check, not an error answer: its ``503`` keeps this
    body instead of the error envelope, because a load balancer parses it.
    """

    status: Literal["ready", "not_ready"]
    database: Literal["connected", "unavailable", "not_configured"]
