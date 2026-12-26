import { describe, expect, it } from 'vitest';
import { eventsByDay, formatChipTime, localDayKey, monthCells, monthRange } from './calendar';
import type { CalendarEventRead } from './types';

function event(id: string, startsAt: Date): CalendarEventRead {
  return {
    id,
    kind: 'notification',
    title: id,
    description: null,
    starts_at: startsAt.toISOString(),
    ends_at: null,
    notification_id: null,
    status: 'pending',
    sent_at: null,
    error: null,
    color: null,
  };
}

function keyDate(key: string): Date {
  const [y, m, d] = key.split('-').map(Number);
  return new Date(y, m - 1, d);
}

describe('localDayKey', () => {
  it('formats a local date as YYYY-MM-DD', () => {
    expect(localDayKey(new Date(2026, 0, 5))).toBe('2026-01-05');
    expect(localDayKey(new Date(2026, 11, 31))).toBe('2026-12-31');
  });
});

describe('monthRange', () => {
  it('covers the visible month inclusively', () => {
    expect(monthRange(2026, 11)).toEqual({ start: '2026-12-01', end: '2026-12-31' });
    expect(monthRange(2026, 0)).toEqual({ start: '2026-01-01', end: '2026-01-31' });
    expect(monthRange(2026, 1)).toEqual({ start: '2026-02-01', end: '2026-02-28' });
  });
});

describe('monthCells', () => {
  it('renders a 42-cell Sunday-start grid with correct month boundaries', () => {
    const cells = monthCells(2026, 11); // December 2026; the 1st is a Tuesday
    expect(cells).toHaveLength(42);
    // Grid starts on the Sunday on or before the 1st.
    expect(keyDate(cells[0]!.key).getDay()).toBe(0);
    expect(cells[0]!.key).toBe('2026-11-29');
    expect(cells[0]!.inMonth).toBe(false);
    expect(cells[1]!.key).toBe('2026-11-30');
    expect(cells[1]!.inMonth).toBe(false);
    expect(cells[2]!.key).toBe('2026-12-01');
    expect(cells[2]!.inMonth).toBe(true);
    expect(cells.at(-1)?.key).toBe('2027-01-09');
    expect(cells.filter((c) => c.inMonth)).toHaveLength(31);
  });

  it('steps exactly one day per cell', () => {
    const cells = monthCells(2026, 11);
    for (let i = 1; i < cells.length; i++) {
      const prev = keyDate(cells[i - 1]!.key);
      const next = new Date(prev.getFullYear(), prev.getMonth(), prev.getDate() + 1);
      expect(cells[i]!.key).toBe(localDayKey(next));
    }
  });
});

describe('eventsByDay', () => {
  it('groups events by local day and sorts each day by time', () => {
    const morning = new Date(2026, 11, 22, 9, 0);
    const evening = new Date(2026, 11, 22, 18, 30);
    const otherDay = new Date(2026, 11, 23, 12, 0);
    const map = eventsByDay([
      event('a', evening),
      event('b', morning),
      event('c', otherDay),
    ]);
    expect(map.get('2026-12-22')?.map((e) => e.id)).toEqual(['b', 'a']);
    expect([...map.keys()].sort()).toEqual(['2026-12-22', '2026-12-23']);
  });
});

describe('formatChipTime', () => {
  it('formats mockup-style chip times', () => {
    const at = (h: number, m = 0) => new Date(2026, 11, 22, h, m).toISOString();
    expect(formatChipTime(at(10))).toBe('10a');
    expect(formatChipTime(at(6, 30))).toBe('6:30a');
    expect(formatChipTime(at(19))).toBe('7p');
    expect(formatChipTime(at(0))).toBe('12a');
    expect(formatChipTime(at(12))).toBe('12p');
  });
});
