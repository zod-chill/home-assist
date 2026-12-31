/**
 * Calendar view — full month grid fed by `GET /api/v1/calendar`, and the
 * single home for notifications: clicking a day opens a create modal
 * pre-set to that day, clicking a notification chip opens an edit modal
 * (date+time, recurrence, recipients) with delete behind a confirmation.
 *
 * The visible month is fetched as an inclusive local `YYYY-MM-DD` range
 * (see src/lib/calendar.ts). Cells outside the month render dimmed with no
 * chips, so events can never leak across month boundaries. Notification
 * events are visually distinct from personal events: the chip variant is
 * resolved by the creator's accent color against `GET /people`.
 *
 * Validation is a pre-flight (the backend re-checks everything): required
 * fields, client-side E.164 phone checks with inline errors, and the
 * recurrence-conditional end date. API errors are surfaced as the standard
 * `{message, details}` shape. Successful creates/updates/deletes call
 * {@link notifyRefresh} so the grid refetches.
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError, endpoints } from '../lib/api';
import {
  eventsByDay,
  formatChipTime,
  MONTHS,
  monthCells,
  monthRange,
  WEEKDAYS,
} from '../lib/calendar';
import { isValidE164 } from '../lib/phone';
import { notifyRefresh, subscribeRefresh } from '../lib/refresh';
import type { CalendarEventRead, PersonRead, Recurrence } from '../lib/types';
import { Skeleton } from '../components/Skeleton';
import { pushToast } from '../components/toastStore';

/** Map a calendar event to its chip variant class. */
function chipVariant(event: CalendarEventRead, people: PersonRead[]): string {
  if (event.kind === 'personal') return 'both';
  if (!event.color) return 'both';
  const person = people.find(
    (p) => p.color.toLowerCase() === event.color!.toLowerCase(),
  );
  if (!person) return 'both';
  const name = person.name.trim().toLowerCase();
  return name === 'jared' ? 'jared' : name === 'jordan' ? 'jordan' : 'both';
}

/** Flatten a thrown error into a headline plus optional detail lines. */
function describeError(err: unknown): { message: string; lines: string[] } {
  if (err instanceof ApiError) {
    const details = err.details;
    const lines =
      details && Array.isArray(details.errors)
        ? details.errors.filter((x): x is string => typeof x === 'string')
        : [];
    return { message: err.message, lines };
  }
  return { message: 'Something went wrong.', lines: [] };
}

/** ISO instant → local `YYYY-MM-DDTHH:MM` for a datetime-local input. */
function toLocalDateTime(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours(),
  )}:${pad(d.getMinutes())}`;
}

/** Local `YYYY-MM-DD` + `HH:MM` → a label like `Wed, Dec 23`. */
function dayLabel(dayKey: string): string {
  const [y, m, d] = dayKey.split('-').map(Number);
  const date = new Date(y, m - 1, d);
  return `${WEEKDAYS[date.getDay()]}, ${MONTHS[date.getMonth()].slice(0, 3)} ${date.getDate()}`;
}

export function CalendarScreen() {
  const [view, setView] = useState(() => {
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() };
  });
  const [events, setEvents] = useState<CalendarEventRead[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [people, setPeople] = useState<PersonRead[]>([]);

  // modal state: one create (day locked) or one edit (full notification)
  const [createDay, setCreateDay] = useState<string | null>(null);
  const [editEvent, setEditEvent] = useState<CalendarEventRead | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  // shared form state
  const [title, setTitle] = useState('');
  const [time, setTime] = useState(''); // create modal: time-only HH:MM
  const [when, setWhen] = useState(''); // edit modal: datetime-local value
  const [recurrence, setRecurrence] = useState<Recurrence>('none');
  const [endDate, setEndDate] = useState('');
  const [description, setDescription] = useState('');
  const [phones, setPhones] = useState<string[]>(['']);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [apiError, setApiError] = useState<{ message: string; lines: string[] } | null>(
    null,
  );
  const [submitting, setSubmitting] = useState(false);

  const range = useMemo(
    () => monthRange(view.year, view.month),
    [view.year, view.month],
  );
  const byDay = useMemo(
    () => (events ? eventsByDay(events) : new Map<string, CalendarEventRead[]>()),
    [events],
  );
  const cells = useMemo(() => monthCells(view.year, view.month), [view.year, view.month]);

  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setError(null);
    setLoading(true);
    try {
      setEvents(await endpoints.calendar(range.start, range.end));
    } catch (e) {
      setEvents([]);
      const message = e instanceof ApiError ? e.message : 'Could not load the calendar.';
      setError(message);
      pushToast(message, 'error');
    } finally {
      setLoading(false);
    }
  }, [range.start, range.end]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => subscribeRefresh(() => void load()), [load]);

  useEffect(() => {
    endpoints
      .people()
      .then(setPeople)
      .catch(() => setPeople([]));
  }, []);

  const shiftMonth = (delta: number) =>
    setView((v) => {
      const d = new Date(v.year, v.month + delta, 1);
      return { year: d.getFullYear(), month: d.getMonth() };
    });

  const closeModal = () => {
    setCreateDay(null);
    setEditEvent(null);
    setConfirmDelete(false);
    setFieldErrors({});
    setApiError(null);
    setSubmitting(false);
  };

  const openCreate = (dayKey: string) => {
    setEditEvent(null);
    setCreateDay(dayKey);
    setConfirmDelete(false);
    setTitle('');
    setTime('');
    setWhen('');
    setRecurrence('none');
    setEndDate('');
    setDescription('');
    setPhones(['']);
    setFieldErrors({});
    setApiError(null);
    setSubmitting(false);
  };

  const openEdit = (event: CalendarEventRead) => {
    setCreateDay(null);
    setEditEvent(event);
    setConfirmDelete(false);
    setTitle(event.title);
    setDescription(event.description ?? '');
    setWhen(toLocalDateTime(event.starts_at));
    setRecurrence('none');
    setEndDate('');
    setPhones(['']);
    setFieldErrors({});
    setApiError(null);
    setSubmitting(false);
    // The grid event carries no recurrence/recipients; pull the full
    // notification so the edit form starts complete.
    if (event.notification_id) {
      endpoints
        .notification(event.notification_id)
        .then((n) => {
          setDescription(n.description);
          setRecurrence(n.recurrence);
          setEndDate(n.end_date ?? '');
          setPhones(n.recipients.length > 0 ? n.recipients : ['']);
        })
        .catch(() => {
          // leave the defaults; the user can still edit date/time/title.
        });
    }
  };

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const isEdit = editEvent !== null;
    const scheduledAt = isEdit ? when : createDay ? `${createDay}T${time}` : '';

    const errs: Record<string, string> = {};
    if (!title.trim()) errs.title = 'Give it a short title.';
    if (!scheduledAt) {
      errs.scheduledAt = isEdit ? 'Pick a date and time.' : 'Pick a time.';
    } else if (new Date(scheduledAt).getTime() <= Date.now()) {
      errs.scheduledAt = 'The scheduled time must be in the future.';
    }
    const cleanPhones = phones.map((p) => p.trim());
    if (cleanPhones.every((p) => p === '')) {
      errs.recipients = 'Add at least one phone number.';
    }
    cleanPhones.forEach((p, i) => {
      if (p !== '' && !isValidE164(p)) {
        errs[`phone-${i}`] = 'Use E.164 format, e.g. +12015550123.';
      }
    });
    if (!description.trim()) errs.description = 'Required — this becomes the SMS text.';
    const isRecurring = recurrence !== 'none';
    const scheduledDay = scheduledAt.slice(0, 10);
    if (isRecurring) {
      if (!endDate) {
        errs.endDate = 'Recurring notifications need an end date.';
      } else if (scheduledDay && endDate < scheduledDay) {
        errs.endDate = 'The end date must be on or after the scheduled date.';
      }
    }
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setSubmitting(true);
    setApiError(null);
    try {
      if (isEdit && editEvent.notification_id) {
        await endpoints.updateNotification(editEvent.notification_id, {
          title: title.trim(),
          description: description.trim(),
          scheduled_at: new Date(scheduledAt).toISOString(),
          recurrence,
          end_date: isRecurring ? endDate : null,
          recipients: cleanPhones.filter((p) => p !== ''),
        });
      } else {
        await endpoints.createNotification({
          title: title.trim(),
          description: description.trim(),
          scheduled_at: new Date(scheduledAt).toISOString(),
          recurrence,
          end_date: isRecurring ? endDate : null,
          recipients: cleanPhones.filter((p) => p !== ''),
        });
      }
      closeModal();
      notifyRefresh();
      pushToast(isEdit ? `Saved “${title.trim()}”.` : `Scheduled “${title.trim()}”.`);
    } catch (err) {
      const described = describeError(err);
      setApiError(described);
      pushToast(described.message, 'error');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete() {
    if (!editEvent?.notification_id) return;
    const id = editEvent.notification_id;
    const titleText = editEvent.title;
    setConfirmDelete(false);
    closeModal();
    try {
      await endpoints.deleteNotification(id);
      notifyRefresh();
      pushToast(`Deleted “${titleText}”.`);
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not delete the notification.';
      setError(message);
      pushToast(message, 'error');
    }
  }

  const modalOpen = createDay !== null || editEvent !== null;

  return (
    <section className="section">
      <div className="section-head">
        <div>
          <div className="section-kicker">Schedule</div>
          <h1 className="section-title">Calendar</h1>
        </div>
        <p className="section-sub">Click a day to schedule, a chip to edit.</p>
      </div>
      <div className="section-body">
        <div className="card">
          <div className="cal-nav">
            <button
              className="btn btn-ghost btn-sm"
              onClick={() => shiftMonth(-1)}
              aria-label="Previous month"
            >
              ‹
            </button>
            <div className="cal-title">
              {MONTHS[view.month]} {view.year}
            </div>
            <button
              className="btn btn-ghost btn-sm"
              onClick={() => shiftMonth(1)}
              aria-label="Next month"
            >
              ›
            </button>
          </div>
          {error && (
            <div className="form-error" role="alert">
              {error}
            </div>
          )}
          {loading ? (
            <Skeleton rows={5} />
          ) : events === null ? (
            <p className="empty-note">Loading the month…</p>
          ) : (
            <div className="cal stagger">
              {WEEKDAYS.map((day) => (
                <div key={day} className="cal-head">
                  {day}
                </div>
              ))}
              {cells.map((cell) => {
                const dayEvents = cell.inMonth ? byDay.get(cell.key) ?? [] : [];
                return (
                  <div
                    key={cell.key}
                    className={`cal-day${cell.isToday ? ' is-today' : ''}${
                      cell.inMonth ? '' : ' out'
                    }`}
                    role={cell.inMonth ? 'button' : undefined}
                    tabIndex={cell.inMonth ? 0 : undefined}
                    aria-label={
                      cell.inMonth ? `Schedule a notification on ${cell.key}` : undefined
                    }
                    onClick={() => cell.inMonth && openCreate(cell.key)}
                    onKeyDown={(e) => {
                      if (cell.inMonth && (e.key === 'Enter' || e.key === ' ')) {
                        e.preventDefault();
                        openCreate(cell.key);
                      }
                    }}
                  >
                    <span className="cal-date">
                      {cell.isToday ? `${cell.day} · today` : cell.day}
                    </span>
                    {cell.inMonth &&
                      (dayEvents.length === 0 ? (
                        <span className="cal-empty">— quiet —</span>
                      ) : (
                        dayEvents.map((event) =>
                          event.kind === 'notification' ? (
                            <button
                              type="button"
                              key={event.id}
                              className={`cal-chip ${chipVariant(event, people)}`}
                              aria-label={`Edit ${event.title}`}
                              onClick={(e) => {
                                e.stopPropagation();
                                openEdit(event);
                              }}
                            >
                              <span className="t">{formatChipTime(event.starts_at)}</span>
                              {event.title}
                            </button>
                          ) : (
                            <span
                              key={event.id}
                              className={`cal-chip ${chipVariant(event, people)}`}
                            >
                              <span className="t">{formatChipTime(event.starts_at)}</span>
                              {event.title}
                            </span>
                          ),
                        )
                      ))}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {modalOpen && (
        <div
          className="overlay"
          onClick={(e) => {
            if (e.target === e.currentTarget) closeModal();
          }}
        >
          <div
            className="modal card"
            role="dialog"
            aria-modal="true"
            aria-label={createDay ? `New notification on ${createDay}` : 'Edit notification'}
          >
            <h2 className="modal-title">
              {createDay ? `New notification · ${dayLabel(createDay)}` : 'Edit notification'}
            </h2>
            {apiError && (
              <div className="form-error" role="alert">
                <strong>{apiError.message}</strong>
                {apiError.lines.length > 0 && (
                  <ul>
                    {apiError.lines.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            <form onSubmit={handleSubmit} noValidate className="stack">
              <div className="field">
                <label className="field-label" htmlFor="cal-title">
                  Title
                </label>
                <input
                  id="cal-title"
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Water the plants"
                  maxLength={200}
                  autoFocus
                />
                {fieldErrors.title && (
                  <span className="field-error">{fieldErrors.title}</span>
                )}
              </div>
              <div className="field">
                <span className="field-label">
                  {createDay ? 'Time' : 'Date and time'}
                </span>
                {createDay ? (
                  <div className="when-row">
                    <span className="when-day">{dayLabel(createDay)}</span>
                    <input
                      id="cal-time"
                      type="time"
                      value={time}
                      onChange={(e) => setTime(e.target.value)}
                      aria-label="Time"
                    />
                  </div>
                ) : (
                  <input
                    id="cal-when"
                    type="datetime-local"
                    value={when}
                    onChange={(e) => setWhen(e.target.value)}
                    aria-label="Date and time"
                  />
                )}
                {fieldErrors.scheduledAt && (
                  <span className="field-error">{fieldErrors.scheduledAt}</span>
                )}
              </div>
              <div className="field">
                <label className="field-label" htmlFor="cal-recurrence">
                  Repeats
                </label>
                <select
                  id="cal-recurrence"
                  value={recurrence}
                  onChange={(e) => setRecurrence(e.target.value as Recurrence)}
                >
                  <option value="none">Does not repeat</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
              {recurrence !== 'none' && (
                <div className="field">
                  <label className="field-label" htmlFor="cal-end">
                    Ends on
                  </label>
                  <input
                    id="cal-end"
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                  />
                  {fieldErrors.endDate && (
                    <span className="field-error">{fieldErrors.endDate}</span>
                  )}
                </div>
              )}
              <div className="field">
                <label className="field-label" htmlFor="cal-desc">
                  Message
                </label>
                <textarea
                  id="cal-desc"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="This becomes the SMS text."
                  maxLength={2000}
                />
                {fieldErrors.description && (
                  <span className="field-error">{fieldErrors.description}</span>
                )}
              </div>
              <div className="field">
                <span className="field-label">Recipients</span>
                {fieldErrors.recipients && (
                  <span className="field-error">{fieldErrors.recipients}</span>
                )}
                {phones.map((p, i) => (
                  <div key={i} className="field">
                    <div className="linkdrop">
                      <input
                        type="tel"
                        aria-label={`Recipient ${i + 1}`}
                        value={p}
                        onChange={(e) =>
                          setPhones((prev) =>
                            prev.map((x, j) => (j === i ? e.target.value : x)),
                          )
                        }
                        placeholder="+12015550123"
                      />
                      {phones.length > 1 && (
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          aria-label={`Remove recipient ${i + 1}`}
                          onClick={() =>
                            setPhones((prev) => prev.filter((_, j) => j !== i))
                          }
                        >
                          Remove
                        </button>
                      )}
                    </div>
                    {fieldErrors[`phone-${i}`] && (
                      <span className="field-error">{fieldErrors[`phone-${i}`]}</span>
                    )}
                  </div>
                ))}
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => setPhones((prev) => [...prev, ''])}
                >
                  + Add number
                </button>
              </div>
              <div className="modal-actions">
                {editEvent && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => setConfirmDelete(true)}
                  >
                    Delete
                  </button>
                )}
                <span className="modal-actions-spacer" />
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={closeModal}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {submitting
                    ? editEvent
                      ? 'Saving…'
                      : 'Creating…'
                    : editEvent
                      ? 'Save changes'
                      : 'Create notification'}
                </button>
              </div>
            </form>
            {confirmDelete && editEvent && (
              <div
                className="form-error confirm"
                role="alertdialog"
                aria-label={`Delete ${editEvent.title}?`}
              >
                <span>
                  Delete “{editEvent.title}”? Future occurrences will be removed.
                </span>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => setConfirmDelete(false)}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className="btn btn-accent btn-sm"
                  onClick={() => void handleDelete()}
                >
                  Delete
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}