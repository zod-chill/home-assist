"""Notification, calendar, and people routes.

Thin HTTP layer over ``app.services.notifications``: request/response
validation, status codes, and OpenAPI examples. All business logic lives in
the service so the MCP server (task 11) can reuse it unchanged.
"""

from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.errors import error_response
from app.core.db import get_db
from app.schemas.notifications import (
    CalendarEventRead,
    NotificationCreate,
    NotificationCreated,
    NotificationRead,
    NotificationUpdate,
    PersonRead,
)
from app.services.notifications import (
    NotificationServiceError,
    create_notification,
    delete_notification,
    get_notification,
    list_calendar_events,
    list_notifications,
    list_people,
    update_notification,
)

notifications_router = APIRouter(tags=["notifications"])
calendar_router = APIRouter(tags=["calendar"])
people_router = APIRouter(tags=["people"])

Db = Annotated[Session, Depends(get_db)]

# --- OpenAPI examples (household data, mirroring the seed script) -----------

_EXAMPLE_ID = "0f8fad5b-d9e4-4d22-9f6c-2b3e4a5c6d7e"
_EXAMPLE_PERSON_ID = "7c9e6679-7425-40de-944b-e07fc8f10b28"

_NOTIFICATION_READ_EXAMPLE: dict[str, Any] = {
    "id": _EXAMPLE_ID,
    "title": "Water the plants",
    "description": "Water the plants in the living room.",
    "scheduled_at": "2026-12-25T09:00:00+00:00",
    "recurrence": "none",
    "end_date": None,
    "created_by": _EXAMPLE_PERSON_ID,
    "created_at": "2026-12-24T18:00:00+00:00",
    "recipients": ["+12015550123", "+12025550123"],
    "next_occurrences": ["2026-12-25T09:00:00+00:00"],
}

_NOTIFICATION_CREATED_EXAMPLE: dict[str, Any] = {
    **_NOTIFICATION_READ_EXAMPLE,
    "occurrence_count": 1,
}

_CALENDAR_EVENT_READ_EXAMPLE: dict[str, Any] = {
    "id": "1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
    "kind": "notification",
    "title": "Water the plants",
    "description": "Water the plants in the living room.",
    "starts_at": "2026-12-25T09:00:00+00:00",
    "ends_at": None,
    "notification_id": _EXAMPLE_ID,
    "status": "pending",
    "sent_at": None,
    "error": None,
    "color": "#9c6b15",
}

_PERSON_READ_EXAMPLE: dict[str, Any] = {
    "id": _EXAMPLE_PERSON_ID,
    "name": "Jared",
    "color": "#9c6b15",
    "is_active": True,
}

_VALIDATION_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "validation-error",
    "message": "Notification schedule is invalid.",
    "details": {"errors": ["scheduled_at must be in the future"]},
}

_NOT_FOUND_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "not-found",
    "message": "Notification not found.",
    "details": {"id": _EXAMPLE_ID},
}


def _service_error_response(exc: NotificationServiceError):
    """Serialize a service error into the standard error body.

    Args:
        exc: The service error raised by the notification service.

    Returns:
        A JSON response carrying the standard error body.
    """
    return error_response(exc.status_code, exc.code, exc.message, exc.details)


# --- Notifications ------------------------------------------------------------


@notifications_router.post(
    "/notifications",
    status_code=status.HTTP_201_CREATED,
    response_model=NotificationCreated,
    summary="Create a notification",
    description=(
        "Create a notification with its recipients. The schedule is expanded "
        "into pending calendar events immediately; ``occurrence_count`` reports "
        "how many were queued."
    ),
    responses={
        201: {
            "description": "Notification created.",
            "content": {"application/json": {"example": _NOTIFICATION_CREATED_EXAMPLE}},
        },
        422: {
            "description": "Invalid schedule or recipients.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "title": "Water the plants",
                        "description": "Water the plants in the living room.",
                        "scheduled_at": "2026-12-25T09:00:00Z",
                        "recurrence": "none",
                        "end_date": None,
                        "recipients": ["+12015550123", "+12025550123"],
                    }
                }
            }
        }
    },
)
def create_notification_endpoint(payload: NotificationCreate, db: Db) -> NotificationCreated:
    """Create a notification and queue its expanded pending events."""
    try:
        return create_notification(
            db,
            title=payload.title,
            description=payload.description,
            scheduled_at=payload.scheduled_at,
            recurrence=payload.recurrence,
            end_date=payload.end_date,
            recipients=payload.recipients,
        )
    except NotificationServiceError as exc:
        return _service_error_response(exc)


@notifications_router.get(
    "/notifications",
    response_model=list[NotificationRead],
    summary="List notifications",
    description=(
        "List notifications. ``status=upcoming`` (default) returns notifications "
        "with at least one pending event in the future; ``status=past`` returns "
        "the rest."
    ),
    responses={
        200: {
            "description": "Matching notifications.",
            "content": {"application/json": {"example": [_NOTIFICATION_READ_EXAMPLE]}},
        }
    },
)
def list_notifications_endpoint(
    db: Db,
    status_filter: Annotated[
        Literal["upcoming", "past"],
        Query(alias="status", description="Filter by delivery status."),
    ] = "upcoming",
) -> list[NotificationRead]:
    """List notifications, filtered by upcoming/past status."""
    return list_notifications(db, status_filter)


@notifications_router.get(
    "/notifications/{notification_id}",
    response_model=NotificationRead,
    summary="Get a notification",
    description="Fetch a single notification with its recipients and next occurrences.",
    responses={
        200: {
            "description": "The notification.",
            "content": {"application/json": {"example": _NOTIFICATION_READ_EXAMPLE}},
        },
        404: {
            "description": "Notification not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
)
def get_notification_endpoint(notification_id: UUID, db: Db) -> NotificationRead:
    """Fetch a single notification."""
    try:
        return get_notification(db, notification_id)
    except NotificationServiceError as exc:
        return _service_error_response(exc)


@notifications_router.patch(
    "/notifications/{notification_id}",
    response_model=NotificationRead,
    summary="Update a notification",
    description=(
        "Partially update a notification. Changing ``scheduled_at``, "
        "``recurrence``, ``end_date``, or ``recipients`` regenerates the "
        "notification's future pending events; sent and failed events are kept."
    ),
    responses={
        200: {
            "description": "The updated notification.",
            "content": {"application/json": {"example": _NOTIFICATION_READ_EXAMPLE}},
        },
        404: {
            "description": "Notification not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
        422: {
            "description": "Invalid schedule or recipients.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "scheduled_at": "2027-01-02T09:00:00Z",
                        "recurrence": "weekly",
                        "end_date": "2027-02-06",
                    }
                }
            }
        }
    },
)
def update_notification_endpoint(
    notification_id: UUID,
    changes: NotificationUpdate,
    db: Db,
) -> NotificationRead:
    """Apply a partial update to a notification."""
    try:
        return update_notification(db, notification_id, changes.model_dump(exclude_unset=True))
    except NotificationServiceError as exc:
        return _service_error_response(exc)


@notifications_router.delete(
    "/notifications/{notification_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a notification",
    description=(
        "Delete a notification, its recipients, and its future pending events. "
        "Sent and failed events are kept as calendar history."
    ),
    responses={
        204: {
            "description": "Notification deleted.",
            "content": {"application/json": {"example": {}}},
        },
        404: {
            "description": "Notification not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={"requestBody": {"content": {"application/json": {"example": {}}}}},
)
def delete_notification_endpoint(notification_id: UUID, db: Db) -> None:
    """Delete a notification, keeping its sent/failed calendar history."""
    try:
        delete_notification(db, notification_id)
    except NotificationServiceError as exc:
        return _service_error_response(exc)


# --- Calendar ------------------------------------------------------------------


@calendar_router.get(
    "/calendar",
    response_model=list[CalendarEventRead],
    summary="List calendar events",
    description=(
        "List calendar events starting within the inclusive ``[start, end]`` day "
        "range. Personal events are included; notification events carry the "
        "accent color of the person who created their source notification."
    ),
    responses={
        200: {
            "description": "Events in range.",
            "content": {"application/json": {"example": [_CALENDAR_EVENT_READ_EXAMPLE]}},
        },
        422: {
            "description": "Invalid range.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
    },
)
def list_calendar_events_endpoint(
    start: Annotated[date, Query(description="First calendar day (inclusive, UTC).")],
    end: Annotated[date, Query(description="Last calendar day (inclusive, UTC).")],
    db: Db,
) -> list[CalendarEventRead]:
    """List calendar events within the given inclusive day range."""
    try:
        return list_calendar_events(db, start, end)
    except NotificationServiceError as exc:
        return _service_error_response(exc)


# --- People --------------------------------------------------------------------


@people_router.get(
    "/people",
    response_model=list[PersonRead],
    summary="List household people",
    description="List household people with their Timber accent colors.",
    responses={
        200: {
            "description": "All people.",
            "content": {"application/json": {"example": [_PERSON_READ_EXAMPLE]}},
        }
    },
)
def list_people_endpoint(db: Db) -> list[PersonRead]:
    """List household people ordered by name."""
    return list_people(db)
