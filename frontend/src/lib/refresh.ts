/**
 * Tiny cross-view refresh bus.
 *
 * The notifications list and the month grid both read from the backend, and
 * creating or deleting a notification changes what the calendar shows.
 * Rather than wiring navigation state between screens, each screen
 * subscribes here and refetches when anything calls {@link notifyRefresh}.
 */
type Listener = () => void;

const listeners = new Set<Listener>();

/** Tell every subscribed screen to refetch. */
export function notifyRefresh(): void {
  for (const listener of listeners) listener();
}

/** Subscribe a screen; returns an unsubscribe function. */
export function subscribeRefresh(listener: Listener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
