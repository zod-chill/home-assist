/**
 * Fetch client for the home-assist API.
 *
 * The dev server proxies `/api` to the backend (see vite.config.ts); the
 * backend mounts everything under `/api/v1`. Every error body is the
 * standard `{code, message, details}` shape (backend/app/api/errors.py),
 * surfaced here as an {@link ApiError}.
 */
import type {
  CalendarEventRead,
  ErrorModel,
  NotificationCreate,
  NotificationCreated,
  NotificationRead,
  NotificationStatus,
  NotificationUpdate,
  PersonRead,
} from './types';

const BASE_URL = '/api/v1';

/** An API error carrying the parsed standard error body. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown> | null;

  constructor(status: number, body: ErrorModel) {
    super(body.message);
    this.name = 'ApiError';
    this.status = status;
    this.code = body.code;
    this.details = body.details ?? null;
  }
}

function networkError(): ApiError {
  return new ApiError(0, {
    code: 'network-error',
    message: 'Could not reach the home-assist server.',
    details: null,
  });
}

async function request<T>(method: string, path: string, payload?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  let body: BodyInit | undefined;
  if (payload !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(payload);
  }

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, { method, headers, body });
  } catch {
    throw networkError();
  }

  if (!response.ok) {
    let errBody: ErrorModel;
    try {
      errBody = (await response.json()) as ErrorModel;
    } catch {
      errBody = {
        code: 'http-error',
        message: `Request failed with HTTP ${response.status}.`,
        details: null,
      };
    }
    throw new ApiError(response.status, errBody);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

/** Low-level JSON helpers. */
export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, payload: unknown) => request<T>('POST', path, payload),
  patch: <T>(path: string, payload: unknown) => request<T>('PATCH', path, payload),
  delete: <T>(path: string) => request<T>('DELETE', path),
};

/** Typed endpoints (mirrors backend/app/api/v1/notifications.py). */
export const endpoints = {
  people: () => api.get<PersonRead[]>('/people'),
  notifications: (status: NotificationStatus = 'upcoming') =>
    api.get<NotificationRead[]>(`/notifications?status=${status}`),
  notification: (id: string) => api.get<NotificationRead>(`/notifications/${id}`),
  createNotification: (payload: NotificationCreate) =>
    api.post<NotificationCreated>('/notifications', payload),
  updateNotification: (id: string, payload: NotificationUpdate) =>
    api.patch<NotificationRead>(`/notifications/${id}`, payload),
  deleteNotification: (id: string) => api.delete<void>(`/notifications/${id}`),
  calendar: (start: string, end: string) =>
    api.get<CalendarEventRead[]>(`/calendar?start=${start}&end=${end}`),
};
