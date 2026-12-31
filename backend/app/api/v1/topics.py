"""Topic-search routes.

Thin HTTP layer over ``app.services.topic_service``: request/response
validation, status codes, and OpenAPI examples. All business logic lives in
the service; the worker's scheduler and the MCP tools share it.
"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.errors import error_response
from app.core.db import get_db
from app.schemas.topics import (
    TopicCreate,
    TopicRead,
    TopicRunResult,
    TopicSummaryRead,
    TopicUpdate,
)
from app.services.topic_service import (
    TopicServiceError,
    create_topic,
    delete_topic,
    get_topic,
    get_topic_orm,
    list_topic_summaries,
    list_topics,
    run_topic,
    update_topic,
)

topics_router = APIRouter(tags=["topics"])

Db = Annotated[Session, Depends(get_db)]

# --- OpenAPI examples (household data) -----------------------------------------

_EXAMPLE_TOPIC_ID = "6c3d9e2f-4a7b-4c8d-9e1f-2a5b8c0d3e4f"
_EXAMPLE_SUMMARY_ID = "1f4e7a2c-8b3d-4f6e-9a1c-5d8e2b7f4a3c"

_TOPIC_READ_EXAMPLE: dict[str, Any] = {
    "id": _EXAMPLE_TOPIC_ID,
    "name": "Local weather",
    "query": "weather alert San Mateo",
    "tolerance": "moderate",
    "interval_hours": 3,
    "enabled": True,
    "next_run_at": "2026-12-31T15:00:00+00:00",
    "last_run_at": "2026-12-31T12:00:00+00:00",
    "created_at": "2026-12-30T09:00:00+00:00",
    "updated_at": "2026-12-31T12:00:00+00:00",
}

_TOPIC_SUMMARY_EXAMPLE: dict[str, Any] = {
    "id": _EXAMPLE_SUMMARY_ID,
    "topic_id": _EXAMPLE_TOPIC_ID,
    "title": "Wind advisory issued for the peninsula until Friday",
    "summary": (
        "The National Weather Service expects gusts up to 40 mph; small craft may be affected."
    ),
    "source": "weather.gov",
    "link": "https://weather.gov/warning/wind-advisory",
    "relevance": 0.67,
    "created_at": "2026-12-31T12:00:05+00:00",
}

_RUN_RESULT_EXAMPLE: dict[str, Any] = {
    "topic_id": _EXAMPLE_TOPIC_ID,
    "searched": 8,
    "stored": 3,
    "duplicates": 4,
    "filtered": 1,
}

_VALIDATION_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "validation-error",
    "message": "Request validation failed.",
    "details": {"errors": ["body: name required"]},
}

_NOT_FOUND_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "not-found",
    "message": "Topic not found.",
    "details": {"topic_id": _EXAMPLE_TOPIC_ID},
}

_CONFLICT_ERROR_EXAMPLE: dict[str, Any] = {
    "code": "conflict",
    "message": "Topic name already taken.",
    "details": {"name": "Local weather"},
}


def _service_error_response(exc: TopicServiceError):
    """Serialize a service error into the standard error body.

    Args:
        exc: The service error raised by the topic service.

    Returns:
        A JSON response carrying the standard error body.
    """
    return error_response(exc.status_code, exc.code, exc.message, exc.details)


@topics_router.post(
    "/topics",
    status_code=status.HTTP_201_CREATED,
    response_model=TopicRead,
    summary="Create a topic",
    description=(
        "Create a user-defined search topic. An enabled topic is due "
        "immediately and the worker searches it on its ``interval_hours`` "
        "cadence; each run stores deduplicated, relevance-filtered "
        "summaries. ``tolerance`` picks the noise profile (``low`` strict, "
        "``moderate`` default, ``high`` permissive)."
    ),
    responses={
        201: {
            "description": "Topic created.",
            "content": {"application/json": {"example": _TOPIC_READ_EXAMPLE}},
        },
        409: {
            "description": "Another topic already uses this name.",
            "content": {"application/json": {"example": _CONFLICT_ERROR_EXAMPLE}},
        },
        422: {
            "description": "Invalid body.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "name": "Local weather",
                        "query": "weather alert San Mateo",
                        "tolerance": "moderate",
                        "interval_hours": 3,
                        "enabled": True,
                    }
                }
            }
        }
    },
)
def create_topic_endpoint(payload: TopicCreate, db: Db) -> TopicRead:
    """Create a topic and schedule its first run."""
    try:
        return create_topic(
            db,
            name=payload.name,
            query=payload.query,
            tolerance=payload.tolerance,
            interval_hours=payload.interval_hours,
            enabled=payload.enabled,
        )
    except TopicServiceError as exc:
        return _service_error_response(exc)


@topics_router.get(
    "/topics",
    response_model=list[TopicRead],
    summary="List topics",
    description="List all topics, newest first.",
    responses={
        200: {
            "description": "All topics.",
            "content": {"application/json": {"example": [_TOPIC_READ_EXAMPLE]}},
        }
    },
)
def list_topics_endpoint(db: Db) -> list[TopicRead]:
    """List all topics, newest first."""
    return list_topics(db)


@topics_router.get(
    "/topics/{topic_id}",
    response_model=TopicRead,
    summary="Get a topic",
    description="Fetch a single topic with its schedule state.",
    responses={
        200: {
            "description": "The topic.",
            "content": {"application/json": {"example": _TOPIC_READ_EXAMPLE}},
        },
        404: {
            "description": "Topic not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
)
def get_topic_endpoint(topic_id: UUID, db: Db) -> TopicRead:
    """Fetch a single topic."""
    try:
        return get_topic(db, str(topic_id))
    except TopicServiceError as exc:
        return _service_error_response(exc)


@topics_router.patch(
    "/topics/{topic_id}",
    response_model=TopicRead,
    summary="Update a topic",
    description=(
        "Partially update a topic; only the fields you send change. "
        "Enabling a topic makes it due immediately; disabling clears its "
        "schedule. Renaming onto an existing name is a 409."
    ),
    responses={
        200: {
            "description": "The updated topic.",
            "content": {"application/json": {"example": _TOPIC_READ_EXAMPLE}},
        },
        404: {
            "description": "Topic not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
        409: {
            "description": "Another topic already uses the new name.",
            "content": {"application/json": {"example": _CONFLICT_ERROR_EXAMPLE}},
        },
        422: {
            "description": "Invalid body.",
            "content": {"application/json": {"example": _VALIDATION_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "name": "Local weather",
                        "query": "weather alert San Mateo",
                        "tolerance": "high",
                        "interval_hours": 6,
                        "enabled": True,
                    }
                }
            }
        }
    },
)
def update_topic_endpoint(topic_id: UUID, payload: TopicUpdate, db: Db) -> TopicRead:
    """Partially update a topic."""
    try:
        return update_topic(db, str(topic_id), payload.model_dump(exclude_unset=True))
    except TopicServiceError as exc:
        return _service_error_response(exc)


@topics_router.delete(
    "/topics/{topic_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a topic",
    description="Delete a topic; its stored summaries cascade.",
    responses={
        204: {
            "description": "Topic deleted.",
            "content": {"application/json": {"example": {}}},
        },
        404: {
            "description": "Topic not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={"requestBody": {"content": {"application/json": {"example": {}}}}},
)
def delete_topic_endpoint(topic_id: UUID, db: Db) -> Response:
    """Delete a topic and its summaries."""
    try:
        delete_topic(db, str(topic_id))
    except TopicServiceError as exc:
        return _service_error_response(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@topics_router.get(
    "/topics/{topic_id}/summaries",
    response_model=list[TopicSummaryRead],
    summary="List a topic's summaries",
    description=(
        "List the topic's stored summaries, newest first. ``limit`` caps "
        "the page (default 100, max 500)."
    ),
    responses={
        200: {
            "description": "The topic's summaries.",
            "content": {"application/json": {"example": [_TOPIC_SUMMARY_EXAMPLE]}},
        },
        404: {
            "description": "Topic not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
)
def list_topic_summaries_endpoint(
    topic_id: UUID,
    db: Db,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[TopicSummaryRead]:
    """List a topic's summaries, newest first."""
    try:
        return list_topic_summaries(db, str(topic_id), limit)
    except TopicServiceError as exc:
        return _service_error_response(exc)


@topics_router.post(
    "/topics/{topic_id}/run",
    response_model=TopicRunResult,
    summary="Run a topic now",
    description=(
        "Run the topic immediately, outside its schedule: search, filter "
        "by relevance, summarize, dedup against stored summaries, and "
        "store. Returns the outcome counts. The topic's next scheduled "
        "run is pushed one interval out."
    ),
    responses={
        200: {
            "description": "Run outcome.",
            "content": {"application/json": {"example": _RUN_RESULT_EXAMPLE}},
        },
        404: {
            "description": "Topic not found.",
            "content": {"application/json": {"example": _NOT_FOUND_ERROR_EXAMPLE}},
        },
    },
    openapi_extra={"requestBody": {"content": {"application/json": {"example": {}}}}},
)
def run_topic_endpoint(topic_id: UUID, db: Db) -> TopicRunResult:
    """Run a topic now and report the outcome counts."""
    return _run_topic(db, topic_id)


def _run_topic(db: Db, topic_id: UUID) -> TopicRunResult:
    """Fetch the topic, run it, and serialize the outcome.

    Args:
        db: The database session.
        topic_id: The topic UUID.

    Returns:
        The run outcome, or the standard error body when the topic is
        unknown or the run failed.
    """
    try:
        topic = get_topic_orm(db, str(topic_id))
    except TopicServiceError as exc:
        return _service_error_response(exc)
    try:
        return run_topic(db, topic)
    except TopicServiceError as exc:
        return _service_error_response(exc)
