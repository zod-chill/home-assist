"""API tests for the notification, calendar, and people endpoints.

The ``client`` fixture in ``conftest.py`` is not bound to the database, so
these tests override ``get_db`` to hand out the per-test rolled-back
``db_session``.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.calendar_event import (
    CalendarEvent,
    CalendarEventKind,
    CalendarEventStatus,
)
from app.models.notification import Notification, Recurrence
from app.models.person import Person


@pytest.fixture()
def api_client(app, db_session):
    """Provide a TestClient whose ``get_db`` dependency is ``db_session``."""

    def _override_get_db() -> Session:
        return db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


def _create_notification(api_client, **overrides):
    """Create a notification via the API and return the parsed response body."""
    payload = {
        "title": "Water the plants",
        "description": "Water the plants in the living room.",
        "scheduled_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        "recurrence": "none",
        "end_date": None,
        "recipients": ["+12015550123"],
    }
    payload.update(overrides)
    response = api_client.post("/api/v1/notifications", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _calendar_events_in_range(api_client, start, end):
    """Return the parsed ``GET /calendar`` body for the given day range."""
    response = api_client.get(
        "/api/v1/calendar", params={"start": start.isoformat(), "end": end.isoformat()}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_create_notification_returns_201_with_occurrence_count(api_client):
    body = _create_notification(api_client)
    assert body["occurrence_count"] == 1
    assert body["recipients"] == ["+12015550123"]
    assert len(body["next_occurrences"]) == 1


def test_create_notification_queues_event_visible_in_calendar(api_client):
    scheduled_at = datetime.now(UTC) + timedelta(days=1)
    body = _create_notification(api_client, scheduled_at=scheduled_at.isoformat())
    events = _calendar_events_in_range(api_client, scheduled_at.date(), scheduled_at.date())
    assert len(events) == 1
    assert events[0]["notification_id"] == body["id"]
    assert events[0]["title"] == "Water the plants"
    assert events[0]["status"] == "pending"
    assert events[0]["kind"] == "notification"


def test_create_recurring_notification_expands_into_calendar_range(api_client):
    scheduled_at = datetime.now(UTC) + timedelta(days=1)
    _create_notification(
        api_client,
        scheduled_at=scheduled_at.isoformat(),
        recurrence="daily",
        end_date=(scheduled_at + timedelta(days=4)).date().isoformat(),
    )
    events = _calendar_events_in_range(
        api_client, scheduled_at.date(), (scheduled_at + timedelta(days=4)).date()
    )
    assert len(events) == 5
    assert [e["starts_at"] for e in events] == sorted(e["starts_at"] for e in events)


def test_create_notification_requires_future_scheduled_at(api_client):
    response = api_client.post(
        "/api/v1/notifications",
        json={
            "title": "Late",
            "description": "Already happened.",
            "scheduled_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
            "recurrence": "none",
            "end_date": None,
            "recipients": ["+12015550123"],
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "validation-error"
    assert any("scheduled_at" in err for err in body["details"]["errors"])


def test_create_recurring_notification_requires_end_date(api_client):
    response = api_client.post(
        "/api/v1/notifications",
        json={
            "title": "No end",
            "description": "Recurring without an end date.",
            "scheduled_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "recurrence": "weekly",
            "end_date": None,
            "recipients": ["+12015550123"],
        },
    )
    assert response.status_code == 422
    assert any("end_date" in str(err) for err in response.json()["details"]["errors"])


def test_create_notification_rejects_end_date_before_scheduled_at(api_client):
    response = api_client.post(
        "/api/v1/notifications",
        json={
            "title": "Backwards",
            "description": "End before start.",
            "scheduled_at": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
            "recurrence": "daily",
            "end_date": (datetime.now(UTC) + timedelta(days=1)).date().isoformat(),
            "recipients": ["+12015550123"],
        },
    )
    assert response.status_code == 422
    assert any("end_date" in str(err) for err in response.json()["details"]["errors"])


def test_create_notification_rejects_empty_recipients(api_client):
    response = api_client.post(
        "/api/v1/notifications",
        json={
            "title": "Nobody",
            "description": "No recipients.",
            "scheduled_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "recurrence": "none",
            "end_date": None,
            "recipients": [],
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation-error"


def test_create_notification_rejects_invalid_phone_number(api_client):
    response = api_client.post(
        "/api/v1/notifications",
        json={
            "title": "Bad phone",
            "description": "Recipients do not parse.",
            "scheduled_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "recurrence": "none",
            "end_date": None,
            "recipients": ["not-a-phone"],
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation-error"


def test_get_notification_returns_404_for_unknown_id(api_client):
    response = api_client.get(f"/api/v1/notifications/{uuid.uuid4()}")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "not-found"


def test_list_notifications_upcoming_default_includes_new_notification(api_client):
    body = _create_notification(api_client)
    response = api_client.get("/api/v1/notifications")
    assert response.status_code == 200
    listed = response.json()
    assert any(item["id"] == body["id"] for item in listed)


def test_list_notifications_past_excludes_upcoming(api_client):
    body = _create_notification(api_client)
    response = api_client.get("/api/v1/notifications", params={"status": "past"})
    assert response.status_code == 200
    listed = response.json()
    assert all(item["id"] != body["id"] for item in listed)


def test_patch_reschedule_regenerates_future_pending_events(api_client):
    scheduled_at = datetime.now(UTC) + timedelta(days=1)
    body = _create_notification(
        api_client,
        scheduled_at=scheduled_at.isoformat(),
        recurrence="daily",
        end_date=(scheduled_at + timedelta(days=4)).date().isoformat(),
    )
    assert body["occurrence_count"] == 5

    new_scheduled_at = datetime.now(UTC) + timedelta(days=10)
    response = api_client.patch(
        f"/api/v1/notifications/{body['id']}",
        json={
            "scheduled_at": new_scheduled_at.isoformat(),
            "recurrence": "weekly",
            "end_date": (new_scheduled_at + timedelta(weeks=2)).date().isoformat(),
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["recurrence"] == "weekly"

    # Cover both the old and the new window: the reschedule must delete the
    # old pending events and leave only the re-expanded weekly ones.
    events = _calendar_events_in_range(
        api_client, scheduled_at.date(), (new_scheduled_at + timedelta(weeks=2)).date()
    )
    assert len(events) == 3  # weeks 0, 1, 2 of the new schedule only
    assert all(e["notification_id"] == body["id"] for e in events)


def test_patch_title_only_does_not_regenerate_events(api_client):
    scheduled_at = datetime.now(UTC) + timedelta(days=1)
    body = _create_notification(
        api_client,
        scheduled_at=scheduled_at.isoformat(),
        recurrence="daily",
        end_date=(scheduled_at + timedelta(days=2)).date().isoformat(),
    )
    response = api_client.patch(
        f"/api/v1/notifications/{body['id']}", json={"title": "Water the ferns"}
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Water the ferns"
    events = _calendar_events_in_range(
        api_client, scheduled_at.date(), (scheduled_at + timedelta(days=2)).date()
    )
    assert len(events) == 3


def test_delete_notification_keeps_sent_events(api_client, db_session):
    scheduled_at = datetime.now(UTC) + timedelta(days=1)
    body = _create_notification(
        api_client,
        scheduled_at=scheduled_at.isoformat(),
        recurrence="daily",
        end_date=(scheduled_at + timedelta(days=2)).date().isoformat(),
    )
    # Simulate the worker having delivered the first occurrence.
    event = (
        db_session.execute(
            select(CalendarEvent)
            .where(CalendarEvent.notification_id == body["id"])
            .order_by(CalendarEvent.starts_at)
        )
        .scalars()
        .first()
    )
    assert event is not None
    event.status = CalendarEventStatus.SENT
    event.sent_at = datetime.now(UTC)
    db_session.commit()

    response = api_client.delete(f"/api/v1/notifications/{body['id']}")
    assert response.status_code == 204

    remaining = (
        db_session.execute(select(CalendarEvent).where(CalendarEvent.notification_id == body["id"]))
        .scalars()
        .all()
    )
    assert remaining == []  # future pending events were deleted
    sent = (
        db_session.execute(
            select(CalendarEvent).where(CalendarEvent.status == CalendarEventStatus.SENT)
        )
        .scalars()
        .all()
    )
    assert len(sent) == 1
    assert sent[0].notification_id is None  # kept as history, FK detached


def test_calendar_includes_personal_events_and_resolves_person_color(api_client, db_session):
    jared = Person(name="Jared", color="#9c6b15", is_active=True)
    db_session.add(jared)
    db_session.commit()

    scheduled_at = datetime.now(UTC) + timedelta(days=1)
    notification = Notification(
        title="Pick up milk",
        description="Pick up milk after work.",
        scheduled_at=scheduled_at,
        recurrence=Recurrence.NONE,
        created_by=jared.id,
    )
    db_session.add(notification)
    db_session.commit()
    db_session.add(
        CalendarEvent(
            kind=CalendarEventKind.NOTIFICATION,
            title="Pick up milk",
            description="Pick up milk after work.",
            starts_at=scheduled_at,
            notification_id=notification.id,
            status=CalendarEventStatus.PENDING,
        )
    )
    db_session.add(
        CalendarEvent(
            kind=CalendarEventKind.PERSONAL,
            title="Dentist",
            description=None,
            starts_at=scheduled_at + timedelta(hours=2),
            status=CalendarEventStatus.PENDING,
        )
    )
    db_session.commit()

    # The personal event is +2h, which can roll into the next day near
    # midnight, so widen the range by one day.
    events = _calendar_events_in_range(
        api_client, scheduled_at.date(), (scheduled_at + timedelta(days=1)).date()
    )
    by_title = {e["title"]: e for e in events}
    assert set(by_title) == {"Pick up milk", "Dentist"}
    assert by_title["Pick up milk"]["color"] == "#9c6b15"
    assert by_title["Dentist"]["color"] is None


def test_calendar_rejects_start_after_end(api_client):
    response = api_client.get(
        "/api/v1/calendar",
        params={"start": "2026-12-31", "end": "2026-12-25"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation-error"
    assert any("start" in err for err in body["details"]["errors"])


def test_people_returns_household_people(api_client, db_session):
    db_session.add(Person(name="Jared", color="#9c6b15", is_active=True))
    db_session.add(Person(name="Jordan", color="#2f6f68", is_active=True))
    db_session.commit()

    response = api_client.get("/api/v1/people")
    assert response.status_code == 200
    names = [person["name"] for person in response.json()]
    assert names == ["Jared", "Jordan"]
