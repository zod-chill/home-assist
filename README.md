# Home Assist — style directions

Design exploration for **home-assist**, the shared household app for Jared & Jordan:
shared calendar, grocery list, recipe storage (including the future
"paste a link → summarize → save → add ingredients to the list" flow), and
push-notification settings.

## Preview the mockups

No build step — open the HTML files directly in a browser:

- `designs/conservatory.html`
- `designs/kiln.html`
- `designs/timber.html`

Each page renders the real screens (this week + agenda, groceries, recipes,
notifications) in one of the three themes. The **Daylight / Lamplight** button
in the top bar toggles dark mode (persisted in `localStorage` under
`ha-<theme>-mode`). Dark mode is warm brown in all three themes — never black.

The demo data is set in Christmas week, Dec 20–26 2026 (today = Tue Dec 22),
so the calendar, grocery notes, and recipes all tell the same story.

## The three directions

| | **Conservatory** | **Kiln** | **Timber** |
|---|---|---|---|
| Mood | botanical, quiet, grown | handmade, tactile, a little loud | woodshop after sunset |
| Jewel tones | emerald `#1f7a55` + topaz `#d99a26` | ruby `#ac2f2c` + emerald `#2c7a5b` | topaz `#a5731c` + jade `#2f6f68` |
| Type | Fraunces / Work Sans | Bricolage Grotesque / Figtree | Bitter / Spline Sans |
| Signature | thin rules, soft shadows, warm paper | 2px ink borders, hard offset shadows | amber "lantern" glow in dark mode |
| Light / dark | paper `#F5F0E2` / espresso `#2A211A` | linen `#F6EFE6` / cocoa `#2C211C` | parchment `#F4EBD9` / roasted `#261C12` |

Person colors follow each theme's jewels (Jared = primary jewel, Jordan =
secondary) so both people stay legible in every direction.

## How this plugs into React

Each mockup's theme file in `themes/` is the **single source of truth** for
that preview. `designs/demo.css` holds only the preview layout geometry
(sidebar, grids, calendar) and is not shipped with the app. The root
`themes/*.css` files are unreferenced by the app — they exist for the
mockups only.

`frontend/` is the Vite + React 18 + TypeScript app. **Timber** is the
active theme: `frontend/src/styles/themes/timber.css` holds every design
token and component class and is imported first in `src/main.tsx`, followed
by `src/styles/motion.css` (the `--motion-*` timing tokens and keyframes),
`src/styles/app.css` (app-shell geometry ported from `designs/demo.css`),
and `src/styles/tailwind.css` (the Tailwind entry, imported last so its
utilities never reset the theme — preflight is off in
`frontend/tailwind.config.js`). `app.css` stays geometry-only — color,
radius, shadow and font come from the theme — with two token-referencing
exceptions: the `.avatar` background fallback and the small-screen `.cal-day`
radius. Components use the shared class names the theme defines (`.card`,
`.btn`, `.cal-day`, `.cal-chip`, `.shop-item`, `.recipe-grid` /
`.recipe-cell`, `.toast`, `.notif-label`, …).

Timber's palette is topaz & walnut on parchment: light mode is a sunlit
workshop (`--bg #f4ebd9`, warm surfaces, topaz `--primary #a5731c`,
terracotta seal `--accent #b25b4e`, flat — no gradients, `--glow: none`);
dark mode is lantern glow over roasted walnut (`--bg #261c12`, surfaces
`#322718`, lantern amber `--primary #e3b14c`, `--accent #d98d6a`) with an
amber halo. Type is Bitter for display and Spline Sans for body, linked from
`frontend/index.html`. The unused `themes/atelier.css` alternative stays in
the tree for CSS-import swaps; the root-level `themes/*.css` files are the
mockup sources and are never imported.

Dark mode: `document.documentElement.dataset.mode = "light" | "dark"` — the
theme file carries a `[data-mode="dark"]` token block, so the whole page
re-colors from one attribute. `frontend/index.html` applies the saved mode
(`ha-homeassist-mode` in `localStorage`) before first paint.

The theme is the single source of truth for tokens (`--bg`, `--surface`,
`--ink`, `--primary`, `--accent`, `--jared`, `--jordan`, `--radius-card`,
`--font-display`, `--font-body`, …); the motion tokens live in `motion.css`;
geometry stays in `app.css`.

## The app

The frontend ships the three real screens, switched from the sidebar
(Calendar is the default view; no routing library):

- **Calendar** — a month grid (prev/next navigation, today highlighted)
  fed by `GET /api/v1/calendar?start&end` for the visible month, and the
  single home for notifications: clicking a day opens a create modal
  locked to that day with a time-only picker; clicking a notification
  chip opens an edit modal with a combined date+time control (the day can
  change) plus delete behind a confirmation. Pre-flight validation: title
  required, scheduled time in the future, description required, at least
  one E.164 recipient, and an end date required when recurring.
  Notification events are visually distinct from personal events; empty
  days render the mockup's `.cal-empty` treatment, and out-of-month cells
  carry no chips, so events never leak across month boundaries.
- **Recipes** — a full-width grid of square recipe cards (three across,
  two below 940px, one below 720px). Each card shows the thumbnail (or a
  dashed initial chip when `has_image` is false) and carries a quick
  add-to-list corner action that adds the recipe at the default 1
  serving. The toolbar's "Add recipe" action opens the add-from-link form
  in a portal modal: paste a URL and the backend fetches the page,
  extracts the recipe with the LLM, and saves it
  (`POST /api/v1/recipes/from-url`); nothing is persisted when the fetch
  or extraction fails. When the source page has one, ingestion also
  captures the page's `og:image` best-effort (image failures never fail
  the save) and the recipe gets a thumbnail: cards and the detail modal
  render the stored bytes served by `GET /api/v1/recipes/{id}/image`.
  Clicking a card opens a detail portal modal with inline editing (title,
  servings, directions, and the ingredient set — the PATCH payload always
  carries the whole ingredient set because the backend replaces it
  wholesale), delete with confirmation, a servings count for "Add to
  shopping list", and a directions slideshow with Prev/Next and a
  "Step N of M" indicator — stored order kept, blank lines dropped.
  "Add to shopping list" scales the ingredients by the chosen servings
  count, confirms with the returned list length, and pings the refresh
  bus so the shopping screen refetches.
- **Shopping list** — the flat shared item list, rendered in API order
  (oldest first) with quantity and unit exactly as returned (either may be
  null), an add-item form, done toggles, inline edits, single deletes with
  confirmation, bulk delete via per-row checkboxes with a header
  select-all and a "Delete selected (n)" button, and an "SMS my list"
  sender: the phone goes through an E.164 pre-flight before any request is
  made, and the backend decides what the SMS contains (unchecked items
  only), so the client never filters. Quantity inputs step by 0.01 and are
  rounded to 2 decimals before submit; displayed quantities never exceed
  2 decimals.

The views stay in sync through a refresh bus
(`frontend/src/lib/refresh.ts`): each screen subscribes, and successful
creates/deletes notify the other to refetch. Shopping list uses the
`.grid-2.split` two-column layout (1.35fr content / 1fr form), which
collapses to a single column below 720px; recipes use the full-width
card grid described above. All three screens show skeleton placeholders
during their first fetch and raise toasts on successful and failed
mutations (`frontend/src/components/Toast.tsx` + `toastStore.ts`,
`Skeleton.tsx`). The standalone Notifications view is gone — its sidebar
item and route were removed and the calendar is now the only place
notifications are created, edited, or deleted. Frontend details live in
[frontend/README.md](./frontend/README.md).

## Development

Prerequisites:

- [Docker](https://docs.docker.com/get-docker/) (with the compose plugin)
- [uv](https://docs.astral.sh/uv/) for Python environment management
- Node.js for the frontend (`frontend/`). If node is not on your `PATH`:
  `export PATH="$HOME/.local/nodejs/bin:$PATH"`.

Quick start:

```bash
make install       # uv sync in backend/
make db-up         # Postgres 16 in Docker (healthchecked)
make dev           # FastAPI with reload on http://localhost:8000
make frontend-dev  # Vite dev server on http://localhost:5173
```

The Vite dev server proxies `/api` to `http://localhost:8000`
(`frontend/vite.config.ts`), so run `make dev` alongside it. The frontend
degrades gracefully when the API is down (the sidebar falls back to static
people).

Other targets: `make worker`, `make mcp`, `make test`, `make lint`,
`make typecheck`, `make db-down`.
Copy `backend/.env.example` to `backend/.env` and adjust as needed. For SMS,
that means `SMS_PROVIDER`, `SMS_FROM`, `TWILIO_ACCOUNT_SID`, and
`TWILIO_AUTH_TOKEN` — the zero-to-credentials walkthrough is in
[docs/01-sms-provider-setup.md](./docs/01-sms-provider-setup.md). Recipe
extraction talks to an OpenAI-compatible LLM endpoint configured with
`LLM_URL` (default `http://192.168.86.78:8080/v1`) and `LLM_MODEL`
(default `claude-local`).

The API does not create tables at startup — the schema is applied by Alembic
migrations. After `make db-up`, run from `backend/`:

```bash
uv run alembic upgrade head   # apply pending migrations
```

Once the server is up, `GET /health` reports liveness and the running
version, and the interactive API docs are at `http://localhost:8000/docs`.

Conventions for repo layout, code style, API shape, and quality gates live in
[CONTRIBUTING.md](./CONTRIBUTING.md) — every change must conform to it.

## API

Local base URL: `http://localhost:8000`.

- `GET /health` — unversioned liveness probe (`{"status": "ok", "version": "0.1.0"}`);
  no authentication or database access.
- Domain endpoints live under `/api/v1`:
  - `POST /api/v1/notifications` — create a notification with its recipients.
    The `201` response includes `occurrence_count`, how many pending events
    the schedule expansion queued.
  - `GET /api/v1/notifications?status=upcoming|past` — list notifications.
    `upcoming` (default) has at least one pending event in the future;
    `past` is everything else.
  - `GET /api/v1/notifications/{id}` — one notification, with its recipients
    and next pending occurrences.
  - `PATCH /api/v1/notifications/{id}` — partial update. Changing
    `scheduled_at`, `recurrence`, `end_date`, or `recipients` regenerates the
    future pending events; sent and failed events are kept.
  - `DELETE /api/v1/notifications/{id}` — delete a notification and its
    future pending events (`204`); sent and failed events are kept as
    calendar history.
  - `GET /api/v1/calendar?start&end` — events starting within the inclusive
    `[start, end]` day range (ISO dates, `YYYY-MM-DD`). Notification events
    carry the accent color of the person who created their source
    notification.
  - `GET /api/v1/people` — household people with their accent colors,
    ordered by name.
  - `POST /api/v1/recipes/from-url` — fetch the page, extract the recipe
    with the LLM, and persist it (`201`). Nothing is persisted when the
    fetch or the LLM call fails (`502` with `details.stage` of `fetch` or
    `llm`).
  - `GET /api/v1/recipes` — list all recipes, newest first.
  - `GET /api/v1/recipes/{id}` — one recipe with its ingredients.
  - `GET /api/v1/recipes/{id}/image` — the recipe's stored thumbnail
    bytes with the Content-Type captured at ingestion
    (`application/octet-stream` when none was captured); `404` with
    `not-found` when the recipe is unknown, `image-not-found` when it
    has no stored image.
  - `PATCH /api/v1/recipes/{id}` — partial update; `ingredients`, when
    present, replaces the whole ingredient set.
  - `DELETE /api/v1/recipes/{id}` — delete a recipe (`204`); its
    ingredients are deleted with it.
  - `GET /api/v1/shopping-list` — the whole shared shopping list, oldest
    first.
  - `POST /api/v1/shopping-list/items` — add one item (`201`). Quantities
    are rounded to 2 decimals; negative quantities are rejected (`422`).
  - `PATCH /api/v1/shopping-list/items/{id}` — partial update; quantities
    get the same 2-decimal rounding and negative rejection as create.
  - `DELETE /api/v1/shopping-list/items` — bulk delete: body
    `{"ids": [uuid, ...]}` returns `200 {"deleted": n}`; unknown ids are
    ignored, and an empty `ids` array fails validation (`422`, the standard
    error shape).
  - `DELETE /api/v1/shopping-list/items/{id}` — delete one item (`204`).
  - `POST /api/v1/shopping-list/items/{id}/done` — flip the item's `done`
    flag.
  - `POST /api/v1/shopping-list/add-recipe-ingredients` — scale a recipe's
    ingredients to `servings` and merge them into the shared list; returns
    the full updated list.
  - `POST /api/v1/shopping-list/sms` — SMS the unchecked items to an E.164
    phone, one line per item; returns the send outcome.
- Swagger UI: `/docs`. OpenAPI spec: `/openapi.json` — the contract the
  frontend and MCP server are built against.
- Errors are always serialized as `{"code": "...", "message": "...", "details": ...}`
  with kebab-case `code` values (404, 422, 502, and 500 are handled today).

### Notifications & calendar

All business logic lives in `backend/app/services/notifications.py`; the
routes in `backend/app/api/v1/notifications.py` are thin (request/response
validation, status codes, OpenAPI examples) so the MCP server can reuse the
service unchanged. SMS sending is separate: `get_sms_sender()` in
`backend/app/services/sms.py` returns the sender selected by `SMS_PROVIDER`
— Twilio, or a `fake` in-memory sender for tests.

Schedule validation (on create and update):

- `description` is required and becomes the SMS body.
- `recipients` must be non-empty; each number is validated with
  `phonenumbers` and canonicalized to E.164.
- `scheduled_at` must be in the future on create.
- `end_date` is required when `recurrence` is not `none`, and must be on or
  after the `scheduled_at` date.

Occurrence expansion (`expand_occurrences`): `none` yields a single
occurrence at `scheduled_at`; recurring schedules expand daily, weekly, or
monthly until `end_date` (inclusive) or 90 days past `scheduled_at`,
whichever comes sooner. Monthly recurrences keep the anchor's time of day
and clamp to the last day of shorter months (Jan 31 → Feb 28/29). Expansion
runs at create/update time, and the pending events are stored in
`calendar_event` — the worker's delivery queue.

### Recipes & shopping list

Business logic lives in `backend/app/services/recipe_service.py` and
`backend/app/services/shopping_list_service.py`; the routes in
`backend/app/api/v1/recipes.py` and `.../shopping_list.py` are thin. Both
services raise typed errors from a `*ServiceError` base class
(`RecipeServiceError`, `ShoppingListServiceError`) serialized into the
standard error body.

Recipe extraction (`POST /recipes/from-url`): the page is fetched with
httpx (redirects followed, 15-second timeout, `script`/`style`/`noscript`
and all tags stripped, whitespace collapsed), then sent to the LLM at
`{LLM_URL}/chat/completions` (temperature 0; code fences stripped; the
reply validated against the `LlmRecipe` contract). The LLM call retries
once on malformed JSON. The recipe and its ingredients persist in one
transaction — nothing is saved when either stage fails (`502
upstream-error` with `details.stage` of `fetch` or `llm`). On the same
pass the page's `og:image` is resolved from the raw HTML, resolved
against the page URL, and fetched best-effort (httpx, redirects
followed, 15-second timeout, 5 MiB cap `IMAGE_MAX_BYTES`); image
failures are non-fatal and the recipe still saves without a thumbnail.
The stored bytes are served by `GET /recipes/{id}/image` with the
captured Content-Type.

Ingredient merging is a pure engine,
`backend/app/services/ingredient_merge.py` — no DB or app needed to test
it. It normalizes names and units, matches lines on (normalized name,
unit class), and sums in canonical units (oz/g/kg → the lb family;
tsp/tbs/floz → the cup family); free-form lines ("a pinch of salt") never
merge with numeric ones. Adding a recipe's ingredients scales each line
by `servings / recipe.servings` (factor 1.0 when the recipe has no
servings) and merges over the existing list, updating matched rows in
place. Display formatting rounds to 2 decimals.

SMS of the shopping list sends only the unchecked items, one line per
item and no header, through `get_sms_sender()` — the same provider
selection as notifications.

### Worker

Delivery is a separate background process, not the API. The worker
(`backend/app/worker.py`) polls `calendar_event` every
`WORKER_POLL_SECONDS` (default 30, from `backend/.env`) and claims due
`pending` events in batches of 50 via a conditional update, so two workers
can never double-send the same event. Each claimed event is delivered by
SMS to its recipients and then finalized: all deliveries succeed →
`sent` with `sent_at`; any failure → `failed` with a per-recipient error
summary. Events whose notification was deleted still deliver, from the
event's own text. The worker shuts down gracefully on SIGTERM/SIGINT,
finishing the in-flight batch first.

Run it in the foreground for development:

```bash
make worker
```

Or as a compose service (waits for the DB to be healthy, restarts unless
stopped). The compose service ships with `SMS_PROVIDER=fake` — override the
SMS env vars to send for real:

```bash
docker compose up worker
```

### MCP server

The service layer is also exposed to MCP clients (OpenCode, Claude
Desktop, …) over stdio: `backend/app/mcp_server.py` is a thin FastMCP
wrapper (official `mcp` Python SDK) over the same services, so behavior,
validation, and errors match the HTTP API exactly. The tools are
`list_people`, `list_notifications`, `create_notification`,
`update_notification`, `delete_notification`, `list_calendar_events`, and
`send_test_sms`.

Run it in the foreground for development:

```bash
make mcp
```

Client registration (OpenCode / Claude Desktop config, env vars, and a
manual verification checklist) is in
[docs/02-mcp-setup.md](./docs/02-mcp-setup.md).

## Database

Postgres 16 runs in Docker via `docker-compose.yml` (`make db-up` /
`make db-down`): database `home_assist`, user `home_assist`, port 5432. The
same file defines the `worker` service (see [Worker](#worker)). The
connection string comes from `DATABASE_URL` in `backend/.env`.

### Migrations

Schema changes ship as Alembic migrations in `backend/alembic/versions/`
(baseline: `8710fa1be010`; the recipe and shopping-list tables ship in
`b3f7c2a9d410`; the recipe image columns ship in `c9f2a4d8e1b7`). Run
them from `backend/`:

```bash
uv run alembic upgrade head        # apply pending migrations
uv run alembic downgrade -1        # step one revision back
uv run alembic revision --autogenerate -m "..."   # draft from model changes
```

Alembic is wired to the application declarative metadata (`Base.metadata`)
and `Settings.database_url`, so migrations always target the same database
the API uses.

### Seed data

`backend/scripts/seed_people.py` upserts the two household people — Jared
(`#9c6b15`) and Jordan (`#2f6f68`), the active Timber theme's light-mode
`--jared` / `--jordan` person colors. It is idempotent (matched by name, never
duplicates) and applies pending migrations first. From `backend/`:

```bash
uv run python scripts/seed_people.py
```

### Schema

- **person** — a household member. `id` UUID PK · `name` (unique) · `color`
  (theme hex) · `is_active` bool · `created_at`.
- **notification** — a scheduled household reminder. `id` UUID PK · `title`
  · `description` (feeds the SMS body) · `scheduled_at` · `recurrence`
  enum `none|daily|weekly|monthly` (default `none`) · `end_date`
  (inclusive bound for recurring ones) · `created_by` → person · `created_at`.
- **notification_recipient** — one recipient phone number per notification.
  `id` UUID PK · `notification_id` → notification (deleted with it, cascade)
  · `phone_e164`. Unique on (`notification_id`, `phone_e164`) — the same
  number never receives the same notification twice.
- **calendar_event** — one row per scheduled occurrence, the worker's
  delivery queue. `id` UUID PK · `kind` enum `notification|personal` ·
  `title` · `description` · `starts_at` · `ends_at` · `notification_id` →
  notification (deleted with it, cascade; nullable for personal events) ·
  `status` enum `pending|sent|failed` (default `pending`) · `sent_at` ·
  `error`. Indexed on (`status`, `starts_at`) — the worker's poll path.
- **recipe** — an extracted recipe. `id` UUID PK · `title` · `source_url`
  (nullable — hand-added recipes have none) · `directions` text ·
  `servings` integer (nullable) · `image` bytea (nullable — the captured
  thumbnail bytes, NULL when the source page had no image or the fetch
  failed) · `image_content_type` (nullable — the Content-Type captured
  with the bytes) · `created_at` · `updated_at` (both
  default `now()`, `updated_at` bumped on change).
- **recipe_ingredient** — one ingredient line of a recipe. `id` UUID PK ·
  `recipe_id` → recipe (deleted with it, cascade) · `name` · `quantity`
  float (nullable) · `unit` (nullable). Indexed on `recipe_id`.
- **shopping_list_item** — one row of the single shared grocery list.
  `id` UUID PK · `name` · `quantity` float (nullable) · `unit` (nullable)
  · `done` bool (default `false`) · `created_at` (default `now()`, defines
  the list order). Indexed on `created_at`.

### Tests

`make test` runs the backend suite against a dedicated `test_home_assist`
database: the fixtures create it for the session, apply all pending
migrations to it, and roll back each test's transaction, so tests never see
each other's data. This needs a running Postgres (`make db-up`) but not the
application database.

## Notes

- The three mockup directions are all warm — no pure black or pure white
  anywhere. The shipped Timber theme follows suit: parchment and warm
  surfaces in light mode, roasted walnut (never black) in dark mode.
- Fonts: the frontend loads Bitter (display) + Spline Sans (body) from
  Google Fonts via a `<link>` in `frontend/index.html` — not bundled
  locally.
- The mode-toggle button, brand mark, and spec footer at the bottom of each
  mockup page are demo chrome — the footer's swatch values are read from the
  same tokens the app would use, so they stay honest.
