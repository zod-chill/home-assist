/**
 * TypeScript mirrors of the backend API schemas
 * (backend/app/schemas/notifications.py, backend/app/schemas/common.py).
 *
 * UUIDs and datetimes are the JSON wire format: strings.
 */

export type Recurrence = 'none' | 'daily' | 'weekly' | 'monthly';

export type CalendarEventKind = 'notification' | 'personal';

export type CalendarEventStatus = 'pending' | 'sent' | 'failed';

/** Filter accepted by `GET /api/v1/notifications?status=...`. */
export type NotificationStatus = 'upcoming' | 'past';

export interface PersonRead {
  id: string;
  name: string;
  /** Hex accent color used to tint this person's calendar chips (e.g. --person-a). */
  color: string;
  is_active: boolean;
}

export interface NotificationRead {
  id: string;
  title: string;
  description: string;
  /** ISO 8601 UTC datetime. */
  scheduled_at: string;
  recurrence: Recurrence;
  /** ISO 8601 date; null for one-off notifications. */
  end_date: string | null;
  created_by: string | null;
  created_at: string;
  /** E.164 phone numbers. */
  recipients: string[];
  /** Up to five pending occurrence times, ascending. */
  next_occurrences: string[];
}

export interface NotificationCreated extends NotificationRead {
  /** Number of pending events created by the schedule expansion. */
  occurrence_count: number;
}

/** Request body for `POST /api/v1/notifications`. */
export interface NotificationCreate {
  title: string;
  description: string;
  scheduled_at: string;
  recurrence?: Recurrence;
  end_date?: string | null;
  recipients: string[];
}

/** Request body for `PATCH /api/v1/notifications/{id}`. */
export interface NotificationUpdate {
  title?: string;
  description?: string;
  scheduled_at?: string;
  recurrence?: Recurrence;
  end_date?: string | null;
  recipients?: string[];
}

export interface CalendarEventRead {
  id: string;
  kind: CalendarEventKind;
  title: string;
  description: string | null;
  starts_at: string;
  ends_at: string | null;
  notification_id: string | null;
  status: CalendarEventStatus;
  sent_at: string | null;
  error: string | null;
  /** Accent color of the creator; null for personal events. */
  color: string | null;
}

export interface RecipeIngredientRead {
  id: string;
  name: string;
  quantity: number | null;
  unit: string | null;
}

/** One ingredient row in a recipe write payload (PATCH replaces the whole set). */
export interface RecipeIngredientWrite {
  name: string;
  quantity?: number | null;
  unit?: string | null;
}

export interface RecipeRead {
  id: string;
  title: string;
  source_url: string | null;
  directions: string;
  servings: number;
  /** True when the recipe has stored image bytes (served by `GET /recipes/{id}/image`). */
  has_image: boolean;
  ingredients: RecipeIngredientRead[];
  /** ISO 8601 UTC datetime. */
  created_at: string;
  updated_at: string;
}

/** Request body for `POST /api/v1/recipes/from-url`. */
export interface RecipeCreate {
  url: string;
}

/** Request body for `PATCH /api/v1/recipes/{id}`; `ingredients` replaces the whole set. */
export interface RecipeUpdate {
  title?: string;
  servings?: number;
  ingredients?: RecipeIngredientWrite[];
}

export interface ShoppingListItemRead {
  id: string;
  name: string;
  quantity: number | null;
  unit: string | null;
  done: boolean;
  /** ISO 8601 UTC datetime. */
  created_at: string;
}

export interface ShoppingListSmsResult {
  sent: boolean;
  recipient: string;
  body: string;
  error: string | null;
}

/** Request body for `POST /api/v1/shopping-list/items`. */
export interface ShoppingItemCreate {
  name: string;
  quantity?: number | null;
  unit?: string | null;
}

/** Request body for `PATCH /api/v1/shopping-list/items/{id}`. */
export interface ShoppingItemUpdate {
  name?: string;
  quantity?: number | null;
  unit?: string | null;
  done?: boolean;
}

/** Request body for `DELETE /api/v1/shopping-list/items`. */
export interface ShoppingItemsDelete {
  ids: string[];
}

/** Request body for `POST /api/v1/shopping-list/add-recipe-ingredients`. */
export interface AddRecipeIngredients {
  recipe_id: string;
  servings: number;
}

/** Request body for `POST /api/v1/shopping-list/sms`. */
export interface SmsRequest {
  phone: string;
}

/** Noise-tolerance profile for a topic (backend/app/models/topic.py). */
export type TopicTolerance = 'low' | 'moderate' | 'high';

/** A topic as returned by the API. */
export interface TopicRead {
  id: string;
  name: string;
  query: string;
  tolerance: TopicTolerance;
  interval_hours: number;
  enabled: boolean;
  next_run_at: string | null;
  last_run_at: string | null;
  created_at: string;
  updated_at: string;
}

/** Request body for `POST /topics`. */
export interface TopicCreate {
  name: string;
  query: string;
  tolerance?: TopicTolerance;
  interval_hours?: number;
  enabled?: boolean;
}

/** Request body for `PATCH /topics/{id}`; only present fields change. */
export interface TopicUpdate {
  name?: string;
  query?: string;
  tolerance?: TopicTolerance;
  interval_hours?: number;
  enabled?: boolean;
}

/** One stored topic summary as returned by the API. */
export interface TopicSummaryRead {
  id: string;
  topic_id: string;
  title: string;
  summary: string;
  source: string;
  link: string;
  relevance: number;
  created_at: string;
}

/** Outcome of one topic run (scheduled or manual). */
export interface TopicRunResult {
  topic_id: string;
  searched: number;
  stored: number;
  duplicates: number;
  filtered: number;
}

/** Standard error body returned by every API error. */
export interface ErrorModel {
  code: string;
  message: string;
  details: Record<string, unknown> | null;
}
