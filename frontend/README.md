# Home Assist — frontend

Vite + React 18 + TypeScript app shell for home-assist: Timber theme,
Daylight/Lamplight mode toggle, Calendar/Notifications nav, and a typed
fetch client for the `/api/v1` API. See the [root README](../README.md) for
the full project docs.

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
