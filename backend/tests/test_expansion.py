"""Tests for the pure ``expand_occurrences`` schedule expansion function.

No database or application needed: the function is deterministic given its
inputs, so the matrix is exercised directly.
"""

from datetime import UTC, date, datetime, timedelta, timezone

from app.models.notification import Recurrence
from app.services.notifications import expand_occurrences

SCHEDULED_AT = datetime(2026, 12, 25, 9, 0, tzinfo=UTC)


def test_expand_none_returns_single_occurrence_at_scheduled_at():
    assert expand_occurrences(SCHEDULED_AT, Recurrence.NONE) == [SCHEDULED_AT]


def test_expand_none_ignores_end_date():
    result = expand_occurrences(SCHEDULED_AT, Recurrence.NONE, end_date=date(2026, 12, 25))
    assert result == [SCHEDULED_AT]


def test_expand_daily_repeats_until_end_date_inclusive():
    result = expand_occurrences(SCHEDULED_AT, Recurrence.DAILY, end_date=date(2026, 12, 27))
    assert result == [
        SCHEDULED_AT,
        SCHEDULED_AT + timedelta(days=1),
        SCHEDULED_AT + timedelta(days=2),
    ]


def test_expand_daily_end_date_equal_to_anchor_yields_single_occurrence():
    result = expand_occurrences(SCHEDULED_AT, Recurrence.DAILY, end_date=date(2026, 12, 25))
    assert result == [SCHEDULED_AT]


def test_expand_daily_without_end_date_stops_at_horizon():
    # The horizon is inclusive: occurrences run through scheduled_at + 90 days.
    result = expand_occurrences(SCHEDULED_AT, Recurrence.DAILY)
    assert len(result) == 91
    assert result[0] == SCHEDULED_AT
    assert result[-1] == SCHEDULED_AT + timedelta(days=90)


def test_expand_daily_end_date_before_horizon_wins():
    result = expand_occurrences(SCHEDULED_AT, Recurrence.DAILY, end_date=date(2026, 12, 30))
    assert len(result) == 6
    assert result[-1] == SCHEDULED_AT + timedelta(days=5)


def test_expand_weekly_repeats_until_end_date_inclusive():
    result = expand_occurrences(SCHEDULED_AT, Recurrence.WEEKLY, end_date=date(2027, 1, 8))
    assert result == [
        SCHEDULED_AT,
        SCHEDULED_AT + timedelta(weeks=1),
        SCHEDULED_AT + timedelta(weeks=2),
    ]


def test_expand_weekly_without_end_date_stops_at_horizon():
    # Weeks 0..12 fit within 90 days (84 days); week 13 (91 days) does not.
    result = expand_occurrences(SCHEDULED_AT, Recurrence.WEEKLY)
    assert len(result) == 13
    assert result[-1] == SCHEDULED_AT + timedelta(weeks=12)


def test_expand_monthly_repeats_until_end_date_inclusive():
    result = expand_occurrences(
        datetime(2026, 12, 25, 9, 0, tzinfo=UTC),
        Recurrence.MONTHLY,
        end_date=date(2027, 2, 28),
    )
    assert result == [
        datetime(2026, 12, 25, 9, 0, tzinfo=UTC),
        datetime(2027, 1, 25, 9, 0, tzinfo=UTC),
        datetime(2027, 2, 25, 9, 0, tzinfo=UTC),
    ]


def test_expand_monthly_clamps_to_month_last_day():
    scheduled_at = datetime(2026, 1, 31, 9, 0, tzinfo=UTC)
    result = expand_occurrences(scheduled_at, Recurrence.MONTHLY, end_date=date(2026, 4, 30))
    assert result == [
        datetime(2026, 1, 31, 9, 0, tzinfo=UTC),
        datetime(2026, 2, 28, 9, 0, tzinfo=UTC),
        datetime(2026, 3, 31, 9, 0, tzinfo=UTC),
        datetime(2026, 4, 30, 9, 0, tzinfo=UTC),
    ]


def test_expand_monthly_clamps_to_leap_day_in_leap_year():
    scheduled_at = datetime(2028, 1, 31, 9, 0, tzinfo=UTC)
    result = expand_occurrences(scheduled_at, Recurrence.MONTHLY, end_date=date(2028, 3, 31))
    assert result[1] == datetime(2028, 2, 29, 9, 0, tzinfo=UTC)


def test_expand_monthly_recomputes_from_anchor_without_drift():
    scheduled_at = datetime(2026, 1, 31, 9, 0, tzinfo=UTC)
    result = expand_occurrences(scheduled_at, Recurrence.MONTHLY, end_date=date(2026, 3, 31))
    # March still lands on the 31st even though February clamped to the 28th.
    assert result == [
        datetime(2026, 1, 31, 9, 0, tzinfo=UTC),
        datetime(2026, 2, 28, 9, 0, tzinfo=UTC),
        datetime(2026, 3, 31, 9, 0, tzinfo=UTC),
    ]


def test_expand_keeps_anchor_time_of_day():
    scheduled_at = datetime(2026, 12, 25, 21, 30, tzinfo=UTC)
    result = expand_occurrences(scheduled_at, Recurrence.DAILY, end_date=date(2026, 12, 26))
    assert all(dt.time() == scheduled_at.time() for dt in result)


def test_expand_returns_empty_when_end_date_before_anchor():
    result = expand_occurrences(SCHEDULED_AT, Recurrence.DAILY, end_date=date(2026, 12, 24))
    assert result == []


def test_expand_with_zero_horizon_yields_anchor_only():
    result = expand_occurrences(SCHEDULED_AT, Recurrence.WEEKLY, horizon_days=0)
    assert result == [SCHEDULED_AT]


def test_expand_preserves_timezone_awareness():
    tz = timezone(timedelta(hours=-5))
    scheduled_at = datetime(2026, 12, 25, 9, 0, tzinfo=tz)
    result = expand_occurrences(scheduled_at, Recurrence.DAILY, end_date=date(2026, 12, 26))
    assert all(dt.tzinfo == tz for dt in result)
    assert all(dt.utcoffset() == timedelta(hours=-5) for dt in result)


def test_expand_occurrences_are_ascending():
    for recurrence in (Recurrence.DAILY, Recurrence.WEEKLY, Recurrence.MONTHLY):
        result = expand_occurrences(SCHEDULED_AT, recurrence, end_date=date(2027, 3, 31))
        assert result == sorted(result)
        assert len(set(result)) == len(result)
