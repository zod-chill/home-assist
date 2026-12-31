/**
 * Component tests for the toast system: pushToast queues a toast that
 * ToastHost renders, the close button dismisses it immediately, and the
 * auto-dismiss timer removes it after its lifetime (fake timers). The toast
 * store is module-level, so every pushed id is tracked and drained between
 * tests to keep the store empty regardless of hook/cleanup ordering. All
 * store mutations and timer advances are wrapped in act() so React flushes
 * under the faked scheduler.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { ToastHost } from './Toast';
import { dismissToast, pushToast } from './toastStore';

let pushed: number[] = [];

function push(message: string, kind: 'success' | 'error' = 'success'): number {
  let id = 0;
  act(() => {
    id = pushToast(message, kind);
  });
  pushed.push(id);
  return id;
}

describe('ToastHost', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    pushed = [];
  });

  afterEach(() => {
    act(() => {
      for (const id of pushed) dismissToast(id);
      vi.runAllTimers();
    });
    vi.useRealTimers();
    pushed = [];
  });

  it('renders nothing when there are no toasts', () => {
    render(<ToastHost />);
    expect(screen.queryByRole('region', { name: 'Notifications' })).toBeNull();
  });

  it('renders a pushed toast with its message and kind', () => {
    render(<ToastHost />);
    push('Saved the recipe.', 'success');
    expect(screen.getByRole('region', { name: 'Notifications' })).toBeTruthy();
    expect(screen.getByText('Saved the recipe.')).toBeTruthy();
    expect(screen.getByRole('status').className).toContain('toast-success');
  });

  it('renders error toasts with the error variant', () => {
    render(<ToastHost />);
    push('Could not save.', 'error');
    expect(screen.getByText('Could not save.')).toBeTruthy();
    expect(screen.getByRole('status').className).toContain('toast-error');
  });

  it('dismisses a toast immediately via its close button', () => {
    render(<ToastHost />);
    push('Delete it.');
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss notification' }));
    // exit animation window, then removal
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(screen.queryByText('Delete it.')).toBeNull();
    expect(screen.queryByRole('region', { name: 'Notifications' })).toBeNull();
  });

  it('auto-dismisses after the toast lifetime', () => {
    render(<ToastHost />);
    push('Temporary.');
    expect(screen.getByText('Temporary.')).toBeTruthy();
    act(() => {
      vi.advanceTimersByTime(3200 + 250);
    });
    expect(screen.queryByText('Temporary.')).toBeNull();
  });

  it('dismissToast removes a toast by id even before its lifetime', () => {
    render(<ToastHost />);
    const id = push('Bye.');
    act(() => {
      dismissToast(id);
      vi.advanceTimersByTime(300);
    });
    expect(screen.queryByText('Bye.')).toBeNull();
  });

  it('stacks multiple toasts in order', () => {
    render(<ToastHost />);
    push('First.');
    push('Second.', 'error');
    const messages = screen.getAllByRole('status').map((el) => el.textContent);
    expect(messages[0]).toContain('First.');
    expect(messages[1]).toContain('Second.');
  });
});
