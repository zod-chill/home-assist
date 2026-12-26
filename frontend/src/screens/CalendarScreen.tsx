/**
 * Calendar view — full month grid fed by `GET /api/v1/calendar`.
 *
 * The visible month is fetched as an inclusive local `YYYY-MM-DD` range
 * (see src/lib/calendar.ts). Cells outside the month render dimmed with no
 * chips, so events can never leak across month boundaries. Notification
 * events are visually distinct from personal events: the chip variant is
 * resolved by the creator's accent color against `GET /people`.
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { ApiError, endpoints } from '../lib/api';
import { eventsByDay, formatChipTime, monthCells, monthRange, MONTHS, WEEKDAYS } from '../lib/calendar';
import { subscribeRefresh } from '../lib/refresh';
import type { CalendarEventRead, PersonRead } from '../lib/types';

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

export function CalendarScreen() {
  const [view, setView] = useState(() => {
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() };
  });
  const [events, setEvents] = useState<CalendarEventRead[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [people, setPeople] = useState<PersonRead[]>([]);

  const range = useMemo(
    () => monthRange(view.year, view.month),
    [view.year, view.month],
  );
  const byDay = useMemo(
    () => (events ? eventsByDay(events) : new Map<string, CalendarEventRead[]>()),
    [events],
  );
  const cells = useMemo(() => monthCells(view.year, view.month), [view.year, view.month]);

  const load = useCallback(async () => {
    setError(null);
    try {
      setEvents(await endpoints.calendar(range.start, range.end));
    } catch (e) {
      setEvents([]);
      setError(
        e instanceof ApiError ? e.message : 'Could not load the calendar.',
      );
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

  return (
    <section className="section">
      <div className="section-head">
        <div>
          <div className="section-kicker">Schedule</div>
          <h1 className="section-title">Calendar</h1>
        </div>
        <p className="section-sub">The month, as the API sees it.</p>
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
          {events === null ? (
            <p className="empty-note">Loading the month…</p>
          ) : (
            <div className="cal">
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
                  >
                    <span className="cal-date">
                      {cell.isToday ? `${cell.day} · today` : cell.day}
                    </span>
                    {cell.inMonth &&
                      (dayEvents.length === 0 ? (
                        <span className="cal-empty">— quiet —</span>
                      ) : (
                        dayEvents.map((event) => (
                          <span
                            key={event.id}
                            className={`cal-chip ${chipVariant(event, people)}`}
                          >
                            <span className="t">{formatChipTime(event.starts_at)}</span>
                            {event.title}
                          </span>
                        ))
                      ))}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
