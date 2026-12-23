"""Health probe endpoint.

The health route lives in this module (not in ``app.main``) and is mounted
at the root ``/health`` path by ``create_app()``. It is an unversioned
liveness probe, so it is intentionally not part of ``api_router``.
"""

from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.health import HealthResponse

health_router = APIRouter(tags=["meta"])


@health_router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health",
    description="Liveness probe. No authentication or database access required.",
    responses={
        200: {
            "description": "Service is healthy.",
            "content": {"application/json": {"example": {"status": "ok", "version": "0.1.0"}}},
        }
    },
)
def health() -> HealthResponse:
    """Return service liveness and the running application version."""
    return HealthResponse(status="ok", version=get_settings().app_version)
