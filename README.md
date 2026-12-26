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

The theme files in `themes/` are the **single source of truth**. `designs/demo.css`
holds only the preview layout geometry (sidebar, grids, calendar) and is not
shipped with the app.

`frontend/` is the Vite + React 18 + TypeScript app. Timber is the theme:
`themes/timber.css` is copied to `frontend/src/styles/themes/timber.css` and
imported in `src/main.tsx`, alongside `src/styles/app.css`, which holds the
app-shell geometry ported from `designs/demo.css`. Components use the shared
class names that every theme file defines (`.card`, `.btn`, `.chip`, `.cal-day`,
`.shop-item`, `.recipe-card`, `.notif-row`, …) — same markup, any theme, and
switching themes is a CSS import swap.

Dark mode: `document.documentElement.dataset.mode = "light" | "dark"` — each
theme file carries a `[data-mode="dark"]` token block, so the whole page
re-colors from one attribute.

Every theme file exposes the same tokens (`--bg`, `--surface`, `--ink`,
`--primary`, `--accent`, `--jared`, `--jordan`, `--radius-card`,
`--font-display`, `--font-body`, …) and the same component classes, so
switching themes is a CSS import swap.

## The app

The frontend ships the two real screens, switched from the sidebar
(Calendar is the default view; no routing library):

- **Calendar** — a month grid (prev/next navigation, today highlighted)
  fed by `GET /api/v1/calendar?start&end` for the visible month.
  Notification events are visually distinct from personal events; empty
  days render the mockup's `.cal-empty` treatment, and out-of-month cells
  carry no chips, so events never leak across month boundaries.
- **Notifications** — upcoming/past lists (title, scheduled time,
  recurrence badge, recipient chips, description) with delete + confirm on
  upcoming items, and a create form: title, scheduled time, recurrence
  (none/daily/weekly/monthly), end date (required only when recurring),
  description, and multiple E.164 phone recipients with inline errors.
  Submit posts to `/api/v1/notifications`; API errors surface the standard
  `message`/`details` body.

The views stay in sync through a refresh bus
(`frontend/src/lib/refresh.ts`): each screen subscribes, and successful
creates/deletes notify the other to refetch. Frontend details live in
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
[docs/01-sms-provider-setup.md](./docs/01-sms-provider-setup.md).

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
- Swagger UI: `/docs`. OpenAPI spec: `/openapi.json` — the contract the
  frontend and MCP server are built against.
- Errors are always serialized as `{"code": "...", "message": "...", "details": ...}`
  with kebab-case `code` values (404, 422, and 500 are handled today).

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
(baseline: `8710fa1be010`). Run them from `backend/`:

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
(`#9c6b15`) and Jordan (`#2f6f68`), the Timber theme person colors. It is
idempotent (matched by name, never duplicates) and applies pending
migrations first. From `backend/`:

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

### Tests

`make test` runs the backend suite against a dedicated `test_home_assist`
database: the fixtures create it for the session, apply the Alembic
baseline to it, and roll back each test's transaction, so tests never see
each other's data. This needs a running Postgres (`make db-up`) but not the
application database.

## Notes

- All colors are warm — no pure black or pure white anywhere.
- Fonts: the frontend loads Bitter (display) + Spline Sans (body) from Google Fonts via a `<link>` in `frontend/index.html` — not bundled locally.
- The mode-toggle button, brand mark, and spec footer at the bottom of each
  page are demo chrome — the footer's swatch values are read from the same
  tokens the app would use, so they stay honest.
