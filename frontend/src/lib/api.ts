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
  RecipeRead,
  RecipeUpdate,
  ShoppingItemCreate,
  ShoppingListItemRead,
  ShoppingItemUpdate,
  ShoppingItemsDelete,
  ShoppingListSmsResult,
  SmsRequest,
  TopicCreate,
  TopicRead,
  TopicRunResult,
  TopicSummaryRead,
  TopicUpdate,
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
  delete: <T>(path: string, payload?: unknown) => request<T>('DELETE', path, payload),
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
  recipes: {
    fromUrl: (url: string) => api.post<RecipeRead>('/recipes/from-url', { url }),
    list: () => api.get<RecipeRead[]>('/recipes'),
    /** Direct URL of the stored image bytes — for `<img src>`, not the JSON client. */
    imageUrl: (id: string) => `${BASE_URL}/recipes/${id}/image`,
    get: (id: string) => api.get<RecipeRead>(`/recipes/${id}`),
    update: (id: string, payload: RecipeUpdate) =>
      api.patch<RecipeRead>(`/recipes/${id}`, payload),
    remove: (id: string) => api.delete<void>(`/recipes/${id}`),
  },
  shoppingList: {
    list: () => api.get<ShoppingListItemRead[]>('/shopping-list'),
    addItem: (payload: ShoppingItemCreate) =>
      api.post<ShoppingListItemRead>('/shopping-list/items', payload),
    updateItem: (id: string, payload: ShoppingItemUpdate) =>
      api.patch<ShoppingListItemRead>(`/shopping-list/items/${id}`, payload),
    removeItem: (id: string) => api.delete<void>(`/shopping-list/items/${id}`),
    removeItems: (ids: string[]) =>
      api.delete<void>('/shopping-list/items', { ids } satisfies ShoppingItemsDelete),
    toggleDone: (id: string) =>
      api.post<ShoppingListItemRead>(`/shopping-list/items/${id}/done`, undefined),
    addRecipeIngredients: (recipeId: string, servings: number) =>
      api.post<ShoppingListItemRead[]>('/shopping-list/add-recipe-ingredients', {
        recipe_id: recipeId,
        servings,
      }),
    sendSms: (phone: string) =>
      api.post<ShoppingListSmsResult>('/shopping-list/sms', { phone } satisfies SmsRequest),
  },
  topics: {
    list: () => api.get<TopicRead[]>('/topics'),
    get: (id: string) => api.get<TopicRead>(`/topics/${id}`),
    create: (payload: TopicCreate) => api.post<TopicRead>('/topics', payload),
    update: (id: string, payload: TopicUpdate) =>
      api.patch<TopicRead>(`/topics/${id}`, payload),
    remove: (id: string) => api.delete<void>(`/topics/${id}`),
    run: (id: string) => api.post<TopicRunResult>(`/topics/${id}/run`, undefined),
    summaries: (id: string, limit = 100) =>
      api.get<TopicSummaryRead[]>(`/topics/${id}/summaries?limit=${limit}`),
  },
};
