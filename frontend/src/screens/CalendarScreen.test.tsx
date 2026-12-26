/**
 * Component tests for the calendar view: month-range fetching, the today
 * highlight, chip variants and times, the quiet treatment, and prev/next
 * month navigation.
 *
 * The API layer is mocked at the module boundary (`../lib/api`).
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { CalendarScreen } from './CalendarScreen';
import type { CalendarEventRead, PersonRead } from '../lib/types';

const { mockCalendar, mockPeople } = vi.hoisted(() => ({
  mockCalendar: vi.fn(),
  mockPeople: vi.fn(),
}));

vi.mock('../lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api')>();
  return {
    ...actual,
    endpoints: {
      ...actual.endpoints,
      calendar: mockCalendar,
      people: mockPeople,
    },
  };
});

const people: PersonRead[] = [
  { id: 'p-1', name: 'Jared', color: '#9c6b15', is_active: true },
  { id: 'p-2', name: 'Jordan', color: '#2f6f68', is_active: true },
];

function event(over: Partial<CalendarEventRead> = {}): CalendarEventRead {
  return {
    id: 'e-1',
    kind: 'notification',
    title: 'Water the plants',
    description: null,
    starts_at: new Date(2026, 11, 22, 18, 30).toISOString(),
    ends_at: null,
    notification_id: null,
    status: 'pending',
    sent_at: null,
    error: null,
    color: '#9c6b15',
    ...over,
  };
}

const decemberEvents: CalendarEventRead[] = [
  event({
    id: 'e-1',
    title: 'Water the plants',
    starts_at: new Date(2026, 11, 22, 18, 30).toISOString(),
    color: '#9c6b15',
  }),
  event({
    id: 'e-2',
    kind: 'personal',
    title: 'Gym',
    starts_at: new Date(2026, 11, 22, 9, 0).toISOString(),
    color: null,
  }),
  // In the December response but outside the month: must not render.
  event({
    id: 'e-3',
    title: 'Should not leak',
    starts_at: new Date(2027, 0, 1, 8, 0).toISOString(),
    color: '#2f6f68',
  }),
];

const januaryEvents: CalendarEventRead[] = [
  event({
    id: 'e-4',
    kind: 'personal',
    title: 'New Year hike',
    starts_at: new Date(2027, 0, 15, 10, 0).toISOString(),
    color: null,
  }),
];

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 22, 12, 0));
  mockCalendar.mockImplementation((start: string) =>
    Promise.resolve(start === '2026-12-01' ? decemberEvents : januaryEvents),
  );
  mockPeople.mockResolvedValue(people);
});

afterEach(() => {
  vi.useRealTimers();
});

describe('CalendarScreen', () => {
  it('fetches the visible month as an inclusive local range', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(mockCalendar).toHaveBeenCalledWith('2026-12-01', '2026-12-31');
    });
  });

  it('highlights today and titles the month', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('22 · today')).toBeInTheDocument();
    });
    expect(document.querySelector('.cal-day.is-today')).not.toBeNull();
    expect(screen.getByText('December 2026')).toBeInTheDocument();
  });

  it('renders chips with creator variants and mockup times', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      const chip = screen.getByText('Water the plants').closest('.cal-chip')!;
      expect(chip.className).toContain('jared');
    });
    const chip = screen.getByText('Water the plants').closest('.cal-chip')!;
    expect(chip.querySelector('.t')?.textContent).toBe('6:30p');
    const gym = screen.getByText('Gym').closest('.cal-chip')!;
    expect(gym.className).toContain('both');
    expect(gym.querySelector('.t')?.textContent).toBe('9a');
  });

  it('does not leak events across month boundaries', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    expect(screen.queryByText('Should not leak')).not.toBeInTheDocument();
  });

  it('shows a quiet treatment for days without events', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    // 31 days in December, one of them has events.
    expect(screen.getAllByText('— quiet —')).toHaveLength(30);
  });

  it('refetches the new range when navigating to the next month', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Next month' }));
    await vi.waitFor(() => {
      expect(mockCalendar).toHaveBeenCalledWith('2027-01-01', '2027-01-31');
    });
    await vi.waitFor(() => {
      expect(screen.getByText('New Year hike')).toBeInTheDocument();
    });
    expect(screen.getByText('January 2027')).toBeInTheDocument();
  });
});
