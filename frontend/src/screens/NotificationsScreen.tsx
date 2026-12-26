/**
 * Notifications view — upcoming/past lists plus the create form, backed by
 * `GET|POST|DELETE /api/v1/notifications`.
 *
 * Validation is a pre-flight (the backend re-checks everything): required
 * fields, client-side E.164 phone checks with inline errors, and the
 * recurrence-conditional end date. API errors are surfaced as the standard
 * `{message, details}` shape. Successful creates/deletes call
 * {@link notifyRefresh} so the calendar grid refetches too.
 */
import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError, endpoints } from '../lib/api';
import { formatDateTime } from '../lib/calendar';
import { notifyRefresh, subscribeRefresh } from '../lib/refresh';
import { isValidE164 } from '../lib/phone';
import type { NotificationRead, Recurrence } from '../lib/types';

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

export function NotificationsScreen() {
  const [upcoming, setUpcoming] = useState<NotificationRead[] | null>(null);
  const [past, setPast] = useState<NotificationRead[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);

  // form state
  const [title, setTitle] = useState('');
  const [scheduledAt, setScheduledAt] = useState('');
  const [recurrence, setRecurrence] = useState<Recurrence>('none');
  const [endDate, setEndDate] = useState('');
  const [description, setDescription] = useState('');
  const [phones, setPhones] = useState<string[]>(['']);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [apiError, setApiError] = useState<{ message: string; lines: string[] } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setListError(null);
    try {
      const [up, pa] = await Promise.all([
        endpoints.notifications('upcoming'),
        endpoints.notifications('past'),
      ]);
      setUpcoming(up);
      setPast(pa);
    } catch (e) {
      setListError(e instanceof ApiError ? e.message : 'Could not load notifications.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => subscribeRefresh(() => void load()), [load]);

  async function handleDelete(id: string) {
    setConfirmDelete(null);
    try {
      await endpoints.deleteNotification(id);
      notifyRefresh();
    } catch (e) {
      setListError(e instanceof ApiError ? e.message : 'Could not delete the notification.');
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!title.trim()) errs.title = 'Give it a short title.';
    if (!scheduledAt) {
      errs.scheduledAt = 'Pick a date and time.';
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
    if (isRecurring) {
      if (!endDate) {
        errs.endDate = 'Recurring notifications need an end date.';
      } else if (scheduledAt && endDate < scheduledAt.slice(0, 10)) {
        errs.endDate = 'The end date must be on or after the scheduled date.';
      }
    }
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setSubmitting(true);
    setApiError(null);
    try {
      await endpoints.createNotification({
        title: title.trim(),
        description: description.trim(),
        scheduled_at: new Date(scheduledAt).toISOString(),
        recurrence,
        end_date: isRecurring ? endDate : null,
        recipients: cleanPhones.filter((p) => p !== ''),
      });
      setTitle('');
      setScheduledAt('');
      setRecurrence('none');
      setEndDate('');
      setDescription('');
      setPhones(['']);
      setFieldErrors({});
      notifyRefresh();
    } catch (err) {
      setApiError(describeError(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="section">
      <div className="section-head">
        <div>
          <div className="section-kicker">Push</div>
          <h1 className="section-title">Notifications</h1>
        </div>
        <p className="section-sub">What each of you gets, and where.</p>
      </div>
      <div className="section-body">
        <div className="grid-2">
          <div className="stack">
            <div className="card">
              <div className="notif-group-title">Up next</div>
              {listError && (
                <div className="form-error" role="alert">
                  {listError}
                </div>
              )}
              {upcoming === null ? (
                <p className="empty-note">Loading…</p>
              ) : upcoming.length === 0 ? (
                <p className="empty-note">Nothing scheduled — create one on the right.</p>
              ) : (
                upcoming.map((n) => (
                  <div key={n.id}>
                    <div className="notif-row">
                      <div className="notif-info">
                        <div className="notif-label">{n.title}</div>
                        <div className="notif-meta">
                          <span>{formatDateTime(n.scheduled_at)}</span>
                          {n.recurrence !== 'none' && n.end_date && (
                            <span className="tag">
                              {n.recurrence} · until {n.end_date}
                            </span>
                          )}
                          {n.recipients.map((r) => (
                            <span key={r} className="chip plain">
                              {r}
                            </span>
                          ))}
                        </div>
                        {n.description ? <p className="notif-desc">{n.description}</p> : null}
                      </div>
                      <button
                        className="btn btn-ghost btn-sm"
                        onClick={() => setConfirmDelete(n.id)}
                      >
                        Delete
                      </button>
                    </div>
                    {confirmDelete === n.id && (
                      <div className="form-error confirm" role="alertdialog" aria-label={`Delete ${n.title}?`}>
                        <span>Delete “{n.title}”? Future occurrences will be removed.</span>
                        <button
                          className="btn btn-ghost btn-sm"
                          onClick={() => setConfirmDelete(null)}
                        >
                          Cancel
                        </button>
                        <button
                          className="btn btn-accent btn-sm"
                          onClick={() => void handleDelete(n.id)}
                        >
                          Delete
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
            <div className="card">
              <div className="notif-group-title">Past</div>
              {past === null ? (
                <p className="empty-note">Loading…</p>
              ) : past.length === 0 ? (
                <p className="empty-note">Nothing has fired yet.</p>
              ) : (
                past.map((n) => (
                  <div className="notif-row" key={n.id}>
                    <div className="notif-info">
                      <div className="notif-label">{n.title}</div>
                      <div className="notif-meta">
                        <span>{formatDateTime(n.scheduled_at)}</span>
                        {n.recurrence !== 'none' && n.end_date && (
                          <span className="tag">
                            {n.recurrence} · until {n.end_date}
                          </span>
                        )}
                        {n.recipients.map((r) => (
                          <span key={r} className="chip plain">
                            {r}
                          </span>
                        ))}
                      </div>
                      {n.description ? <p className="notif-desc">{n.description}</p> : null}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="card">
            <form onSubmit={handleSubmit} noValidate>
              <div className="notif-group-title">Create a notification</div>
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
              <div className="stack">
                <div className="field">
                  <label className="field-label" htmlFor="notif-title">
                    Title
                  </label>
                  <input
                    id="notif-title"
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. Water the plants"
                    maxLength={200}
                  />
                  {fieldErrors.title && (
                    <span className="field-error">{fieldErrors.title}</span>
                  )}
                </div>
                <div className="field">
                  <label className="field-label" htmlFor="notif-when">
                    Scheduled time
                  </label>
                  <input
                    id="notif-when"
                    type="datetime-local"
                    value={scheduledAt}
                    onChange={(e) => setScheduledAt(e.target.value)}
                  />
                  {fieldErrors.scheduledAt && (
                    <span className="field-error">{fieldErrors.scheduledAt}</span>
                  )}
                </div>
                <div className="field">
                  <label className="field-label" htmlFor="notif-recurrence">
                    Repeats
                  </label>
                  <select
                    id="notif-recurrence"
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
                    <label className="field-label" htmlFor="notif-end">
                      Ends on
                    </label>
                    <input
                      id="notif-end"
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
                  <label className="field-label" htmlFor="notif-desc">
                    Message
                  </label>
                  <textarea
                    id="notif-desc"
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
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => setPhones((prev) => [...prev, ''])}>
                    + Add number
                  </button>
                </div>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {submitting ? 'Creating…' : 'Create notification'}
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </section>
  );
}
