/**
 * Component tests for the notifications view: the recurrence-conditional end
 * date, client-side phone validation, and the post-create list refresh.
 *
 * The API layer is mocked at the module boundary (`../lib/api`); the refresh
 * bus is left real so the cross-view refresh path is exercised too.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { NotificationsScreen } from './NotificationsScreen';
import type {
  NotificationCreate,
  NotificationRead,
  NotificationStatus,
} from '../lib/types';

const { mockNotifications, mockCreateNotification, mockDeleteNotification } = vi.hoisted(() => ({
  mockNotifications: vi.fn(),
  mockCreateNotification: vi.fn(),
  mockDeleteNotification: vi.fn(),
}));

vi.mock('../lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api')>();
  return {
    ...actual,
    endpoints: {
      ...actual.endpoints,
      notifications: mockNotifications,
      createNotification: mockCreateNotification,
      deleteNotification: mockDeleteNotification,
    },
  };
});

let upcoming: NotificationRead[] = [];
let past: NotificationRead[] = [];

function notification(over: Partial<NotificationRead> = {}): NotificationRead {
  return {
    id: 'n-1',
    title: 'Water the plants',
    description: 'The monstera needs water.',
    scheduled_at: new Date(2026, 11, 25, 9, 0).toISOString(),
    recurrence: 'none',
    end_date: null,
    created_by: null,
    created_at: new Date(2026, 11, 22, 12, 0).toISOString(),
    recipients: ['+12015550123'],
    next_occurrences: [],
    ...over,
  };
}

function fillForm() {
  fireEvent.change(screen.getByLabelText('Title'), {
    target: { value: 'Water the plants' },
  });
  fireEvent.change(screen.getByLabelText('Scheduled time'), {
    target: { value: '2026-12-25T09:00' },
  });
  fireEvent.change(screen.getByLabelText('Message'), {
    target: { value: 'The monstera needs water.' },
  });
  fireEvent.change(screen.getByLabelText('Recipient 1'), {
    target: { value: '+12015550123' },
  });
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 22, 12, 0));
  upcoming = [];
  past = [];
  mockNotifications.mockReset();
  mockCreateNotification.mockReset();
  mockDeleteNotification.mockReset();
  mockNotifications.mockImplementation(
    (status: NotificationStatus = 'upcoming') =>
      Promise.resolve(status === 'past' ? [...past] : [...upcoming]),
  );
  mockCreateNotification.mockImplementation((payload: NotificationCreate) => {
    const created = notification({
      id: 'n-new',
      title: payload.title,
      description: payload.description,
      scheduled_at: payload.scheduled_at,
      recurrence: payload.recurrence ?? 'none',
      end_date: payload.end_date ?? null,
      recipients: [...payload.recipients],
    });
    upcoming.push(created);
    return Promise.resolve({ ...created, occurrence_count: 1 });
  });
  mockDeleteNotification.mockImplementation((id: string) => {
    upcoming = upcoming.filter((n) => n.id !== id);
    past = past.filter((n) => n.id !== id);
    return Promise.resolve(undefined);
  });
});

afterEach(() => {
  vi.useRealTimers();
});

describe('NotificationsScreen', () => {
  it('shows the end date field only when a recurrence is set', () => {
    render(<NotificationsScreen />);
    expect(screen.queryByLabelText('Ends on')).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Repeats'), {
      target: { value: 'daily' },
    });
    expect(screen.getByLabelText('Ends on')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Repeats'), {
      target: { value: 'none' },
    });
    expect(screen.queryByLabelText('Ends on')).not.toBeInTheDocument();
  });

  it('blocks an invalid phone number with an inline error and no POST', () => {
    render(<NotificationsScreen />);
    fillForm();
    fireEvent.change(screen.getByLabelText('Recipient 1'), {
      target: { value: '12015550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create notification' }));
    expect(
      screen.getByText('Use E.164 format, e.g. +12015550123.'),
    ).toBeInTheDocument();
    expect(mockCreateNotification).not.toHaveBeenCalled();
  });

  it('requires an end date for recurring notifications', () => {
    render(<NotificationsScreen />);
    fillForm();
    fireEvent.change(screen.getByLabelText('Repeats'), {
      target: { value: 'weekly' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create notification' }));
    expect(
      screen.getByText('Recurring notifications need an end date.'),
    ).toBeInTheDocument();
    expect(mockCreateNotification).not.toHaveBeenCalled();
  });

  it('refreshes the list after a successful create', async () => {
    render(<NotificationsScreen />);
    await vi.waitFor(() => {
      expect(mockNotifications).toHaveBeenCalledTimes(2);
    });
    fillForm();
    fireEvent.click(screen.getByRole('button', { name: 'Create notification' }));
    await vi.waitFor(() => {
      expect(mockCreateNotification).toHaveBeenCalledTimes(1);
    });
    expect(mockCreateNotification).toHaveBeenCalledWith({
      title: 'Water the plants',
      description: 'The monstera needs water.',
      scheduled_at: new Date(2026, 11, 25, 9, 0).toISOString(),
      recurrence: 'none',
      end_date: null,
      recipients: ['+12015550123'],
    });
    await vi.waitFor(() => {
      expect(screen.getByText('Water the plants')).toBeInTheDocument();
    });
    // The create also pings the refresh bus, so the list refetches.
    await vi.waitFor(() => {
      expect(mockNotifications).toHaveBeenCalledTimes(4);
    });
  });
});
