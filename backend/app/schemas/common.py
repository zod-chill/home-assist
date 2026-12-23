"""Shared schemas, including the standard error body."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorModel(BaseModel):
    """Standard error body returned by every API error.

    Attributes:
        code: Stable machine-readable error code (kebab-case).
        message: Human-readable explanation of what went wrong.
        details: Optional structured context, e.g. field-level validation
            errors or the request path.
    """

    code: str = Field(description="Machine-readable error code", examples=["not-found"])
    message: str = Field(description="Human-readable error message", examples=["Not Found"])
    details: dict[str, Any] | None = Field(
        default=None,
        description="Structured error context",
        examples=[{"path": "/api/v1/nope"}],
    )
