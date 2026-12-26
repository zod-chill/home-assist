# Home Assist — frontend

Vite + React 18 + TypeScript app for home-assist: Timber theme,
Daylight/Lamplight mode toggle, and a typed fetch client for the `/api/v1`
API. Two views switch from the sidebar (no routing library; Calendar is
the default):

- **Calendar** — month grid (prev/next navigation, today highlighted),
  fetched from `GET /api/v1/calendar?start&end` for the visible month.
  Notification events are visually distinct from personal events; empty
  days render the mockup's `.cal-empty` treatment, and out-of-month cells
  carry no chips, so events never leak across month boundaries.
- **Notifications** — upcoming/past lists (title, scheduled time,
  recurrence badge, recipient chips, description) with delete + confirm on
  upcoming items, plus a create form: title, `datetime-local` scheduled
  time, recurrence (none/daily/weekly/monthly), end date (shown and
  required only when recurring), description, and multiple E.164 phone
  recipients with inline errors. Submit posts to `/api/v1/notifications`;
  API errors surface the standard `message`/`details` body.

The views stay in sync through a tiny refresh bus (`src/lib/refresh.ts`):
each screen subscribes with `subscribeRefresh`, and successful
creates/deletes call `notifyRefresh`, so both refetch.

See the [root README](../README.md) for the full project docs.

## Development

Requires Node.js (and the backend for real data — the sidebar falls back to
static people when the API is down).

```bash
npm install
npm run dev        # Vite dev server on http://localhost:5173
```

Or from the repo root: `make frontend-dev`. The dev server proxies `/api`
to `http://localhost:8000` (`vite.config.ts`), so run `make dev` alongside
it.

## Scripts

- `dev` — Vite dev server with HMR
- `build` — type-check (`tsc -b`), then build for production into `dist/`
- `typecheck` — `tsc --noEmit`
- `lint` — oxlint
- `test` — vitest
