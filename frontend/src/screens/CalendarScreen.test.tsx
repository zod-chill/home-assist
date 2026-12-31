/**
 * Component tests for the calendar view: month-range fetching, the today
 * highlight, chip variants and times, the quiet treatment, and prev/next
 * month navigation — plus the calendar-driven notification UX: clicking a
 * day opens a create modal pre-set to that day, clicking a chip opens the
 * edit modal, and delete removes the chip after a confirmation.
 *
 * The API layer is mocked at the module boundary (`../lib/api`).
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { CalendarScreen } from './CalendarScreen';
import type {
  CalendarEventRead,
  NotificationRead,
  PersonRead,
} from '../lib/types';

const { mockCalendar, mockPeople, mockCreate, mockUpdate, mockDelete, mockNotification } =
  vi.hoisted(() => ({
    mockCalendar: vi.fn(),
    mockPeople: vi.fn(),
    mockCreate: vi.fn(),
    mockUpdate: vi.fn(),
    mockDelete: vi.fn(),
    mockNotification: vi.fn(),
  }));

vi.mock('../lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api')>();
  return {
    ...actual,
    endpoints: {
      ...actual.endpoints,
      calendar: mockCalendar,
      people: mockPeople,
      createNotification: mockCreate,
      updateNotification: mockUpdate,
      deleteNotification: mockDelete,
      notification: mockNotification,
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
    notification_id: 'n-1',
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

const notificationRead: NotificationRead = {
  id: 'n-1',
  title: 'Water the plants',
  description: 'Water everything on the balcony.',
  scheduled_at: new Date(2026, 11, 22, 18, 30).toISOString(),
  recurrence: 'weekly',
  end_date: '2027-01-31',
  created_by: null,
  created_at: new Date(2026, 11, 20, 9, 0).toISOString(),
  recipients: ['+12015550123'],
  next_occurrences: [],
};

/** Flipped by the delete test so the refetch drops the chip. */
let deleted = false;

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 22, 12, 0));
  vi.clearAllMocks();
  deleted = false;
  mockCalendar.mockImplementation((start: string) =>
    Promise.resolve(
      start === '2026-12-01'
        ? deleted
          ? decemberEvents.filter((e) => e.id !== 'e-1')
          : decemberEvents
        : januaryEvents,
    ),
  );
  mockPeople.mockResolvedValue(people);
  mockNotification.mockResolvedValue(notificationRead);
  mockCreate.mockResolvedValue({ ...notificationRead, occurrence_count: 1 });
  mockUpdate.mockResolvedValue(notificationRead);
  mockDelete.mockImplementation(async () => {
    deleted = true;
  });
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
      expect(chip.className).toContain('person-a');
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

describe('CalendarScreen notification modals', () => {
  it('day click opens a create modal pre-set to that day', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    fireEvent.click(
      screen.getByRole('button', { name: 'Schedule a notification on 2026-12-25' }),
    );
    const dialog = screen.getByRole('dialog', {
      name: 'New notification on 2026-12-25',
    });
    expect(dialog).toBeInTheDocument();
    // The day is locked and shown; only the time is picked.
    expect(screen.getByText('Fri, Dec 25')).toBeInTheDocument();
    expect(
      screen.getByLabelText('Time').getAttribute('type'),
    ).toBe('time');
    expect(screen.queryByLabelText('Date and time')).not.toBeInTheDocument();
  });

  it('submitting the create modal creates the notification on that day at the chosen time', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    fireEvent.click(
      screen.getByRole('button', { name: 'Schedule a notification on 2026-12-25' }),
    );
    fireEvent.change(screen.getByLabelText('Title'), {
      target: { value: 'Water the plants' },
    });
    fireEvent.change(screen.getByLabelText('Time'), {
      target: { value: '19:45' },
    });
    fireEvent.change(screen.getByLabelText('Message'), {
      target: { value: 'Water everything.' },
    });
    fireEvent.change(screen.getByLabelText('Recipient 1'), {
      target: { value: '+12015550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create notification' }));
    await vi.waitFor(() => {
      expect(mockCreate).toHaveBeenCalledTimes(1);
    });
    expect(mockCreate).toHaveBeenCalledWith({
      title: 'Water the plants',
      description: 'Water everything.',
      scheduled_at: new Date(2026, 11, 25, 19, 45).toISOString(),
      recurrence: 'none',
      end_date: null,
      recipients: ['+12015550123'],
    });
  });

  it('round-trips the picked time through the create form', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    fireEvent.click(
      screen.getByRole('button', { name: 'Schedule a notification on 2026-12-24' }),
    );
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Mop' } });
    const timeInput = screen.getByLabelText('Time') as HTMLInputElement;
    fireEvent.change(timeInput, { target: { value: '07:15' } });
    expect(timeInput.value).toBe('07:15');
    fireEvent.change(screen.getByLabelText('Message'), {
      target: { value: 'Mop the kitchen.' },
    });
    fireEvent.change(screen.getByLabelText('Recipient 1'), {
      target: { value: '+447700900123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create notification' }));
    await vi.waitFor(() => {
      expect(mockCreate).toHaveBeenCalledTimes(1);
    });
    const payload = mockCreate.mock.calls[0][0];
    const scheduled = new Date(payload.scheduled_at);
    expect(scheduled.getFullYear()).toBe(2026);
    expect(scheduled.getMonth()).toBe(11);
    expect(scheduled.getDate()).toBe(24);
    expect(scheduled.getHours()).toBe(7);
    expect(scheduled.getMinutes()).toBe(15);
  });

  it('chip click opens the edit modal with a combined date+time control', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Edit Water the plants' }));
    const dialog = screen.getByRole('dialog', { name: 'Edit notification' });
    expect(dialog).toBeInTheDocument();
    const when = screen.getByLabelText('Date and time') as HTMLInputElement;
    expect(when.getAttribute('type')).toBe('datetime-local');
    expect(when.value).toBe('2026-12-22T18:30');
    // The full notification is fetched so recurrence/recipients prefill.
    await vi.waitFor(() => {
      expect((screen.getByLabelText('Repeats') as HTMLSelectElement).value).toBe(
        'weekly',
      );
    });
    expect(
      (screen.getByLabelText('Recipient 1') as HTMLInputElement).value,
    ).toBe('+12015550123');
    expect(
      (screen.getByLabelText('Ends on') as HTMLInputElement).value,
    ).toBe('2027-01-31');
  });

  it('editing date, time, recurrence and recipients updates the notification', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Edit Water the plants' }));
    await vi.waitFor(() => {
      expect(mockNotification).toHaveBeenCalledWith('n-1');
    });
    fireEvent.change(screen.getByLabelText('Date and time'), {
      target: { value: '2026-12-26T08:45' },
    });
    fireEvent.change(screen.getByLabelText('Repeats'), {
      target: { value: 'daily' },
    });
    fireEvent.change(screen.getByLabelText('Ends on'), {
      target: { value: '2027-01-15' },
    });
    fireEvent.change(screen.getByLabelText('Recipient 1'), {
      target: { value: '+12015559999' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));
    await vi.waitFor(() => {
      expect(mockUpdate).toHaveBeenCalledTimes(1);
    });
    expect(mockUpdate).toHaveBeenCalledWith('n-1', {
      title: 'Water the plants',
      description: 'Water everything on the balcony.',
      scheduled_at: new Date(2026, 11, 26, 8, 45).toISOString(),
      recurrence: 'daily',
      end_date: '2027-01-15',
      recipients: ['+12015559999'],
    });
  });

  it('deleting from the edit modal removes the chip after confirmation', async () => {
    render(<CalendarScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Edit Water the plants' }));
    fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
    const confirm = screen.getByRole('alertdialog');
    expect(confirm).toBeInTheDocument();
    fireEvent.click(within(confirm).getByRole('button', { name: 'Delete' }));
    await vi.waitFor(() => {
      expect(mockDelete).toHaveBeenCalledWith('n-1');
    });
    // The refresh refetches the month; the chip is gone.
    await vi.waitFor(() => {
      expect(screen.queryByText('Water the plants')).not.toBeInTheDocument();
    });
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});