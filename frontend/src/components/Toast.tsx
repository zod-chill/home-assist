import { X } from 'lucide-react';
import { dismissToast, useToastList } from './toastStore';

/**
 * The single stacked toast host — mount once (App.tsx). Every toast animates
 * in with toast-in and out with toast-out; both are suppressed under the
 * motion.css reduced-motion override. The store (pushToast/dismissToast/
 * useToastList) lives in ./toastStore so this file only exports components
 * (react/only-export-components fast-refresh rule).
 */
export function ToastHost() {
  const toasts = useToastList();
  if (toasts.length === 0) return null;
  return (
    <div className="toast-stack" role="region" aria-label="Notifications">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`toast toast-${toast.kind}${toast.leaving ? ' is-leaving' : ''}`}
          role="status"
        >
          <span className="toast-message">{toast.message}</span>
          <button
            type="button"
            className="toast-close"
            aria-label="Dismiss notification"
            onClick={() => dismissToast(toast.id)}
          >
            <X size={14} aria-hidden="true" />
          </button>
        </div>
      ))}
    </div>
  );
}
