"""Application entry point.

Exposes the ``create_app()`` factory and a module-level ``app`` instance so
``uvicorn app.main:app`` works (see the ``make dev`` target).
"""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.errors import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.api.v1 import api_router
from app.api.v1.health import health_router
from app.core.config import get_settings
from app.core.logging import configure_logging

DESCRIPTION = (
    "Home Assist — household notification and reminder API. "
    "The OpenAPI spec served at `/openapi.json` is the contract for the "
    "frontend and the MCP server. Source repo: `home-assist` "
    "(see the `backend/` directory of the repository)."
)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Wires up OpenAPI metadata, the versioned API router, the unversioned
    health probe, the standard error handlers, and CORS.

    Returns:
        A fully configured ``FastAPI`` instance ready to serve requests.
    """
    settings = get_settings()
    configure_logging()

    app = FastAPI(
        title="Home Assist API",
        version=settings.app_version,
        description=DESCRIPTION,
    )

    app.include_router(health_router)
    app.include_router(api_router, prefix="/api/v1")

    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    return app


app = create_app()
