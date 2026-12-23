"""Schemas for the health probe endpoint."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response body for ``GET /health``.

    Attributes:
        status: Liveness status. Always ``"ok"`` when the process is up.
        version: Application version the process is running.
    """

    status: str = Field(description="Liveness status", examples=["ok"])
    version: str = Field(description="Running application version", examples=["0.1.0"])
