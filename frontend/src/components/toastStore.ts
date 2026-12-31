import { useSyncExternalStore } from 'react';

export type ToastKind = 'success' | 'error';

export interface ToastItem {
  id: number;
  message: string;
  kind: ToastKind;
  leaving: boolean;
}

/* lifetime before auto-dismiss, and the exit animation window (--motion-exit
   is 180ms; we give it a little slack so the exit fully plays out) */
const LIFETIME_MS = 3200;
const EXIT_MS = 220;

let nextId = 1;
let toasts: ToastItem[] = [];
const listeners = new Set<() => void>();

function emit(): void {
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function snapshot(): ToastItem[] {
  return toasts;
}

/** Queue a toast. Returns its id; it auto-dismisses after LIFETIME_MS. */
export function pushToast(message: string, kind: ToastKind = 'success'): number {
  const id = nextId++;
  toasts = [...toasts, { id, message, kind, leaving: false }];
  emit();
  window.setTimeout(() => dismissToast(id), LIFETIME_MS);
  return id;
}

/** Start the exit of a toast, then remove it once the exit animation ends. */
export function dismissToast(id: number): void {
  const target = toasts.find((t) => t.id === id);
  if (!target || target.leaving) return;
  toasts = toasts.map((t) => (t.id === id ? { ...t, leaving: true } : t));
  emit();
  window.setTimeout(() => {
    toasts = toasts.filter((t) => t.id !== id);
    emit();
  }, EXIT_MS);
}

export function useToastList(): ToastItem[] {
  return useSyncExternalStore(subscribe, snapshot);
}
