"""Wire format of a failed request."""

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """One field-level reason of a failed validation."""

    field: str
    message: str


class ErrorBody(BaseModel):
    """The machine-readable part of an error answer."""

    code: str
    message: str
    details: list[ErrorDetail] | None = None


class ErrorResponse(BaseModel):
    """The body of every failed answer, apart from the readiness status answer."""

    error: ErrorBody
