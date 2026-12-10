"""Wire format of the health endpoints."""

from typing import Literal

from pydantic import BaseModel


class HealthStatus(BaseModel):
    """Answer of the liveness endpoint."""

    status: Literal["ok"] = "ok"


class ReadinessStatus(BaseModel):
    """Answer of the readiness endpoint.

    The body of the failed readiness answer is provisional: the structured error
    contract of the error change may restate it.
    """

    status: Literal["ready", "not_ready"]
    database: Literal["connected", "unavailable", "not_configured"]
