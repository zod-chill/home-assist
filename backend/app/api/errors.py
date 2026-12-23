"""Exception handlers that produce the standard ``{code, message, details}`` error body.

Every error returned by the API is serialized as an :class:`ErrorModel`,
never as FastAPI's default ``{"detail": ...}`` shape.
"""

import json
import logging
from typing import Any

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.common import ErrorModel

logger = logging.getLogger(__name__)

_STATUS_CODES: dict[int, str] = {
    400: "bad-request",
    401: "unauthorized",
    403: "forbidden",
    404: "not-found",
    405: "method-not-allowed",
    409: "conflict",
    422: "validation-error",
    429: "too-many-requests",
}
DEFAULT_ERROR_CODE = "http-error"


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    """Build a JSON response using the standard error body.

    Args:
        status_code: HTTP status code to return.
        code: Stable machine-readable error code.
        message: Human-readable explanation.
        details: Optional structured error context.

    Returns:
        A JSON response carrying the standard error body.
    """
    body = ErrorModel(code=code, message=message, details=details).model_dump()
    return JSONResponse(status_code=status_code, content=body)


def internal_error_response(exc: Exception) -> JSONResponse:
    """Build the standard 500 error body for an unexpected exception.

    Args:
        exc: The unhandled exception.

    Returns:
        A 500 JSON response carrying the standard error body.
    """
    return error_response(
        500,
        "internal-error",
        "An unexpected error occurred.",
        details={"exception": type(exc).__name__},
    )


def http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Serialize Starlette HTTP exceptions (404, 405, ...) into the standard error body.

    Registered for ``StarletteHTTPException``; anything else is surfaced as a 500.

    Args:
        request: The in-flight request.
        exc: The exception raised by the framework or a route.

    Returns:
        A JSON response carrying the standard error body.
    """
    if not isinstance(exc, StarletteHTTPException):
        return internal_error_response(exc)
    detail = exc.detail
    message = detail if isinstance(detail, str) else json.dumps(jsonable_encoder(detail))
    return error_response(
        exc.status_code,
        _STATUS_CODES.get(exc.status_code, DEFAULT_ERROR_CODE),
        message,
        details={"path": request.url.path},
    )


def validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Serialize FastAPI request validation errors into the standard error body.

    Registered for ``RequestValidationError``; anything else is surfaced as a 500.

    Args:
        request: The in-flight request.
        exc: The validation error raised by FastAPI.

    Returns:
        A 422 JSON response carrying the standard error body.
    """
    if not isinstance(exc, RequestValidationError):
        return internal_error_response(exc)
    return error_response(
        422,
        "validation-error",
        "Request validation failed.",
        details={"errors": jsonable_encoder(exc.errors())},
    )


def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Serialize unexpected exceptions into the standard 500 error body.

    Args:
        request: The in-flight request.
        exc: The unhandled exception.

    Returns:
        A 500 JSON response carrying the standard error body.
    """
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return internal_error_response(exc)
