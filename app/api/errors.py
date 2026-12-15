"""Error answers of the service.

Every failure of the application is shaped here, so that a client parses one envelope and
never sees a stack trace, an exception message or a database detail. The contract is
published in `docs/api-contract.md` and specified by the `error-contract` capability.
"""

import logging
from collections.abc import Mapping, Sequence
from http import HTTPStatus

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as SQLAlchemyTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.error import ErrorBody, ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)

STATUS_CODES: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "bad_request",
    status.HTTP_401_UNAUTHORIZED: "unauthorized",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "validation_error",
    status.HTTP_500_INTERNAL_SERVER_ERROR: "internal_error",
    status.HTTP_503_SERVICE_UNAVAILABLE: "service_unavailable",
}

FALLBACK_CODE = "http_error"
VALIDATION_MESSAGE = "Request validation failed"
MALFORMED_BODY_MESSAGE = "Malformed request body"
INTERNAL_MESSAGE = "Internal server error"
DATABASE_UNAVAILABLE_MESSAGE = "Service temporarily unavailable"
INVALID_UUID_MESSAGE = "Input should be a valid UUID"

_LOCATION_PREFIXES = frozenset({"body", "path", "query", "header", "cookie"})
_VALUE_ERROR_PREFIX = "Value error, "


def register_error_handlers(application: FastAPI) -> None:
    """Install the handlers that shape every failed answer of the application."""
    application.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    application.add_exception_handler(RequestValidationError, _validation_error_handler)
    application.add_exception_handler(OperationalError, _database_error_handler)
    application.add_exception_handler(SQLAlchemyTimeoutError, _database_error_handler)
    application.add_exception_handler(Exception, _unexpected_error_handler)


def _http_exception_handler(
    request: Request, exception: StarletteHTTPException
) -> JSONResponse:
    """Answer an intentional failure with the sentence the route chose."""
    message = (
        exception.detail
        if isinstance(exception.detail, str)
        else _default_message(exception.status_code)
    )
    return _error_response(exception.status_code, message, headers=exception.headers)


def _validation_error_handler(
    request: Request, exception: RequestValidationError
) -> JSONResponse:
    """Answer an invalid request, splitting a non-JSON body from a schema violation."""
    errors = exception.errors()

    if any(error.get("type") == "json_invalid" for error in errors):
        return _error_response(
            status.HTTP_400_BAD_REQUEST, MALFORMED_BODY_MESSAGE
        )

    details = [
        ErrorDetail(
            field=_field_path(error.get("loc", ())),
            message=_detail_message(error),
        )
        for error in errors
    ]
    return _error_response(
        status.HTTP_422_UNPROCESSABLE_CONTENT, VALIDATION_MESSAGE, details=details
    )


def _database_error_handler(
    request: Request, exception: OperationalError | SQLAlchemyTimeoutError
) -> JSONResponse:
    """Answer a database that cannot be reached or does not answer in time without exposing
    the driver."""
    logger.warning(
        "The database is unavailable while serving %s %s",
        request.method,
        request.url.path,
        exc_info=exception,
    )
    return _error_response(
        status.HTTP_503_SERVICE_UNAVAILABLE, DATABASE_UNAVAILABLE_MESSAGE
    )


def _unexpected_error_handler(request: Request, exception: Exception) -> JSONResponse:
    """Log an unexpected failure on the server and answer a fixed sentence."""
    logger.error(
        "Unhandled error while serving %s %s",
        request.method,
        request.url.path,
        exc_info=exception,
    )
    return _error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR, INTERNAL_MESSAGE
    )


def _error_response(
    status_code: int,
    message: str,
    *,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build the envelope of one failure."""
    body = ErrorResponse(
        error=ErrorBody(
            code=STATUS_CODES.get(status_code, FALLBACK_CODE),
            message=message,
            details=details,
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(exclude_none=True),
        headers=headers,
    )


def _field_path(loc: Sequence[object]) -> str:
    """Return the path of an invalid value without the request-location prefix."""
    parts = [str(part) for part in loc]
    if parts and parts[0] in _LOCATION_PREFIXES:
        parts = parts[1:]
    return ".".join(parts) or "request"


def _detail_message(error: Mapping[str, object]) -> str:
    """Return the message of one validation error without any fragment of the input.

    Pydantic quotes the offending character of a malformed UUID, so that one message is
    replaced with a fixed sentence.
    """
    if error.get("type") in {"uuid_parsing", "uuid_type"}:
        return INVALID_UUID_MESSAGE
    return _clean_message(error.get("msg", "Invalid value"))


def _clean_message(message: object) -> str:
    """Drop the prefix Pydantic adds to a message raised by a custom validator."""
    text = str(message)
    if text.startswith(_VALUE_ERROR_PREFIX):
        return text[len(_VALUE_ERROR_PREFIX) :]
    return text


def _default_message(status_code: int) -> str:
    """Return the standard phrase of a status without a usable detail."""
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Request failed"
