/**
 * Pure calendar helpers for the month grid.
 *
 * All dates are handled as *local wall-clock* dates: the backend stores UTC,
 * but the calendar is a local-time view, so everything here formats/parses
 * in the browser's local timezone. The grid is always 42 cells (6 weeks)
 * starting on Sunday; cells outside the visible month render dimmed and
 * carry no events, which guarantees no event leaks across month boundaries.
 */
import type { CalendarEventRead } from './types';

export const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] as const;

export const MONTHS = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
] as const;

/** One cell of the 42-cell month grid. */
export interface DayCell {
  /** Local day key, `YYYY-MM-DD`. */
  key: string;
  year: number;
  /** 0-based month. */
  month: number;
  /** 1-based day of month. */
  day: number;
  inMonth: boolean;
  isToday: boolean;
}

/** Local `YYYY-MM-DD` key for a Date, e.g. `2026-12-22`. */
export function localDayKey(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

/**
 * The 42 cells of the month grid for `year`/`month` (0-based), starting on
 * the Sunday on or before the 1st.
 */
export function monthCells(year: number, month: number): DayCell[] {
  const first = new Date(year, month, 1);
  const start = new Date(year, month, 1 - first.getDay());
  const todayKey = localDayKey(new Date());
  const cells: DayCell[] = [];
  for (let i = 0; i < 42; i++) {
    const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
    cells.push({
      key: localDayKey(d),
      year: d.getFullYear(),
      month: d.getMonth(),
      day: d.getDate(),
      inMonth: d.getFullYear() === year && d.getMonth() === month,
      isToday: localDayKey(d) === todayKey,
    });
  }
  return cells;
}

/**
 * The inclusive `YYYY-MM-DD` range to fetch for a visible month
 * (backend `GET /calendar?start&end` takes inclusive local dates).
 */
export function monthRange(year: number, month: number): { start: string; end: string } {
  const last = new Date(year, month + 1, 0);
  return { start: localDayKey(new Date(year, month, 1)), end: localDayKey(last) };
}

/** Group calendar events by the local day of `starts_at`, ascending. */
export function eventsByDay(events: CalendarEventRead[]): Map<string, CalendarEventRead[]> {
  const map = new Map<string, CalendarEventRead[]>();
  for (const ev of events) {
    const key = localDayKey(new Date(ev.starts_at));
    const list = map.get(key) ?? [];
    list.push(ev);
    map.set(key, list);
  }
  for (const list of map.values()) {
    list.sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime());
  }
  return map;
}

/**
 * Mockup-style chip time: `10a`, `6:30a`, `7pm`, `12a`, `12p`.
 * Minutes are omitted when zero.
 */
export function formatChipTime(iso: string): string {
  const h = new Date(iso).getHours();
  const m = new Date(iso).getMinutes();
  const period = h < 12 ? 'a' : 'p';
  const hour = h % 12 === 0 ? 12 : h % 12;
  return m === 0 ? `${hour}${period}` : `${hour}:${String(m).padStart(2, '0')}${period}`;
}

/** Full local label, e.g. `Tue, Dec 24 · 7:00pm`. */
export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  const time = formatChipTime(iso);
  return `${WEEKDAYS[d.getDay()]}, ${MONTHS[d.getMonth()].slice(0, 3)} ${d.getDate()} · ${time}`;
}
