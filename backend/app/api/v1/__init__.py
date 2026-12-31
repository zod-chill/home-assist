"""Versioned API package.

``api_router`` aggregates every ``/api/v1`` router and is mounted under the
``/api/v1`` prefix by ``create_app()``. Domain routers (task 05) are
included here, e.g. ``api_router.include_router(users.router)``.

The health probe (``health_router``) is deliberately not included here: it
is an unversioned liveness probe mounted at the root ``/health`` path.
"""

from fastapi import APIRouter

from app.api.v1.notifications import calendar_router, notifications_router, people_router
from app.api.v1.recipes import recipes_router
from app.api.v1.shopping_list import shopping_list_router
from app.api.v1.topics import topics_router

api_router = APIRouter()
api_router.include_router(notifications_router)
api_router.include_router(calendar_router)
api_router.include_router(people_router)
api_router.include_router(recipes_router)
api_router.include_router(shopping_list_router)
api_router.include_router(topics_router)
