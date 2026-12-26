/**
 * TypeScript mirrors of the backend API schemas
 * (backend/app/schemas/notifications.py, backend/app/schemas/common.py).
 *
 * UUIDs and datetimes are the JSON wire format: strings.
 */

export type Recurrence = 'none' | 'daily' | 'weekly' | 'monthly';

export type CalendarEventKind = 'notification' | 'personal';

export type CalendarEventStatus = 'pending' | 'sent' | 'failed';

/** Filter accepted by `GET /api/v1/notifications?status=...`. */
export type NotificationStatus = 'upcoming' | 'past';

export interface PersonRead {
  id: string;
  name: string;
  /** Hex accent color from the Timber theme (e.g. the --jared token). */
  color: string;
  is_active: boolean;
}

export interface NotificationRead {
  id: string;
  title: string;
  description: string;
  /** ISO 8601 UTC datetime. */
  scheduled_at: string;
  recurrence: Recurrence;
  /** ISO 8601 date; null for one-off notifications. */
  end_date: string | null;
  created_by: string | null;
  created_at: string;
  /** E.164 phone numbers. */
  recipients: string[];
  /** Up to five pending occurrence times, ascending. */
  next_occurrences: string[];
}

export interface NotificationCreated extends NotificationRead {
  /** Number of pending events created by the schedule expansion. */
  occurrence_count: number;
}

/** Request body for `POST /api/v1/notifications`. */
export interface NotificationCreate {
  title: string;
  description: string;
  scheduled_at: string;
  recurrence?: Recurrence;
  end_date?: string | null;
  recipients: string[];
}

/** Request body for `PATCH /api/v1/notifications/{id}`. */
export interface NotificationUpdate {
  title?: string;
  description?: string;
  scheduled_at?: string;
  recurrence?: Recurrence;
  end_date?: string | null;
  recipients?: string[];
}

export interface CalendarEventRead {
  id: string;
  kind: CalendarEventKind;
  title: string;
  description: string | null;
  starts_at: string;
  ends_at: string | null;
  notification_id: string | null;
  status: CalendarEventStatus;
  sent_at: string | null;
  error: string | null;
  /** Accent color of the creator; null for personal events. */
  color: string | null;
}

/** Standard error body returned by every API error. */
export interface ErrorModel {
  code: string;
  message: string;
  details: Record<string, unknown> | null;
}
