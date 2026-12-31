# Contributing to home-assist

This file is the **single source of truth** for how code is written and
organized in this repo. Every task (02–11 and beyond) must conform to it. If a
change requires deviating from a rule here, update this file in the same
commit.

## 1. Repo layout

| Path | Purpose |
|------|---------|
| `backend/app/api/` | HTTP routes (FastAPI), versioned under `/api/v1` |
| `backend/app/core/` | Config, database session setup, logging |
| `backend/app/models/` | SQLAlchemy 2.0 ORM models |
| `backend/app/schemas/` | Pydantic 2 request/response schemas |
| `backend/app/services/` | Business logic — the **only** layer that talks to both the DB and HTTP/MCP consumers |
| `backend/app/worker.py` | Background polling/delivery worker (`python -m app.worker`) — delivers due calendar events and runs due topics |
| `backend/tests/` | pytest test suite |
| `backend/scripts/` | One-off operational scripts (data seeding) |
| `backend/alembic/` | Alembic migration config and versions |
| `mcp/` | MCP service package `home_assist_mcp` (FastMCP, streamable-HTTP transport) wrapping the backend service layer |
| `mcp/src/home_assist_mcp/` | `server.py` (the 11 tools), `config.py` (`MCP_` settings), `db.py` (own engine + session scope) |
| `mcp/tests/` | pytest suite |
| `mcp/Dockerfile` | Built from the repo root — the package depends on `home-assist-backend` at `../backend` |
| `frontend/` | Vite + React 18 + TypeScript app (Vaporwave theme; dev proxy `/api` → `:8000`) |
| `frontend/src/components/` | Reusable React components |
| `frontend/src/screens/` | Top-level screens/pages |
| `frontend/src/lib/` | Non-UI code (API client, hooks, utilities) |
| `frontend/src/styles/` | `app.css` (app-shell geometry only), `themes/vaporwave.css` (the only theme: tokens + component classes), `motion.css` (`--motion-*` tokens + keyframes), `tailwind.css` (the Tailwind entry) |
| `finished_plans/` | Archive of completed implementation plans |
| `docs/` | Decision docs and setup guides, `NN-topic-*.md` |
| `themes/` | Root-level mockup design sources (conservatory.css, kiln.css, timber.css) — unreferenced by the app |
| `designs/` | HTML mockups — **reference only**, not shipped with the app |

Rules:

- Do not add top-level directories or move paths without updating this table.
- Routes (`backend/app/api/`) never contain business logic; see §2.
- `designs/` is never imported, copied, or built into the app.

## 2. Python conventions

- File names: `snake_case.py`.
- Functions and variables: `snake_case`.
- Classes: `PascalCase`.
- **Google-style docstrings are required** on every public function, class,
  and module. Format: a mandatory summary line, then `Args`, `Returns`,
  `Raises` sections where non-obvious.
- Type hints on **all** public signatures.
- No wildcard imports (`from x import *` is banned); import names explicitly.
- One responsibility per module.
- **Layering:** services own the logic; routes stay thin — validate the
  request, call the service, serialize the response. The service layer is the
  only layer that imports models *and* is consumed by both the HTTP API and
  the MCP server.
- Pure logic engines live in their own module under `backend/app/services/`
  with no DB or app imports (e.g. `ingredient_merge.py`), so they are
  unit-testable in isolation.
- Runtime dependencies the service layer imports belong in `[project]
  dependencies` in `backend/pyproject.toml`, not the dev group — `httpx`
  moved there when the recipe service started fetching pages and calling
  the LLM.

## 3. API conventions

- REST, versioned: all endpoints live under `/api/v1/{resource}`, except the
  unversioned liveness probe `GET /health`, which is mounted at the root.
- Path segments and resource names: `kebab-case`.
- Request/response bodies: JSON.
- Errors are always serialized as:

  ```json
  { "code": "string", "message": "string", "details": "..." }
  ```

  with an appropriate HTTP status.
- **Every endpoint ships OpenAPI examples** (request and response) so the
  spec is a usable contract for the frontend and MCP server.
- Domain routers live in `backend/app/api/v1/<resource>.py` and are
  registered on `api_router` in `backend/app/api/v1/__init__.py`; the
  unversioned health probe stays mounted at the root.
- Services raise typed errors from a `*ServiceError` base class carrying
  `status_code`, `code`, `message`, and `details` (e.g.
  `app.services.notifications.NotificationServiceError`). Routes catch the
  base class and serialize it into the standard error body via
  `app.api.errors.error_response` — routes never build error bodies by
  hand.

## 4. Frontend conventions

- Components: `PascalCase.tsx`, **one component per file**.
- Hooks: `use*.ts`, colocated in `frontend/src/lib/`.
- Non-UI code (API client, utilities, hooks) lives in `frontend/src/lib/`,
  never in `components/`.
- Screens (top-level pages) live in `frontend/src/screens/`.
- New screens register in two places: the `View` union in
  `frontend/src/App.tsx` and `NAV_ITEMS` in
  `frontend/src/components/Sidebar.tsx`.
- Styles use **theme tokens only** (`var(--...)`); no raw hex colors in
  component files. Tokens and component classes live in the only theme,
  `frontend/src/styles/themes/vaporwave.css`;
  `frontend/src/styles/app.css` carries geometry only and must stay
  color-free. Motion timings and keyframes live in
  `frontend/src/styles/motion.css` behind the `--motion-*` tokens.
- Theme changes go in the theme file, not in components or `app.css`. The
  root-level `themes/*.css` mockup sources (conservatory, kiln, timber)
  are kept for reference only — do not import them into the app.
- `frontend/src/lib/types.ts` mirrors the backend's Pydantic schemas — keep
  the two in sync in the same commit.
- Screens that mutate shared data stay in sync through the refresh bus in
  `frontend/src/lib/refresh.ts`: subscribe with `subscribeRefresh`, call
  `notifyRefresh` after a successful create/delete.
- Icons come from `lucide-react` with **named imports only** —
  `import { CalendarDays } from 'lucide-react'`; never namespace or
  barrel imports.
- Tailwind CSS 3 is available with **preflight disabled**: the entry
  `frontend/src/styles/tailwind.css` is imported last in `src/main.tsx`,
  after the theme, `motion.css`, and `app.css`, so Tailwind utilities
  never reset the theme's base styles. Do not re-enable preflight.
- User-facing feedback goes through the toast system
  (`src/components/Toast.tsx` + `src/components/toastStore.ts`): screens call
  `pushToast` on successful and failed mutations. First-fetch
  placeholders use `src/components/Skeleton.tsx`, driven by an explicit
  `loading` flag on each screen.
- Client-side validation is pre-flight only — the backend re-checks
  everything. E.164 phone checks live in `frontend/src/lib/phone.ts`;
  pure calendar math (month grid, fetch range, day grouping) lives in
  `frontend/src/lib/calendar.ts` and stays pure for testability.

## 5. Plans & docs conventions

- Implementation plans: `plans/NN-name.md`, where `NN` is 3-digit
  zero-padded (e.g. `plans/012-foo.md`); completed plans are archived
  under `finished_plans/`.
- Decision docs: `docs/NN-topic-decision.md` (same 3-digit zero-padded
  numbering).
- Decision docs record a choice, the alternatives considered, and the
  rationale.

## 6. Commits

- [Conventional Commits](https://www.conventionalcommits.org/) types:
  `feat:`, `fix:`, `docs:`, `chore:`, `refactor:`, `test:`.
- Imperative mood ("add", not "added").
- Subject line ≤ 72 characters.

## 7. Quality gates (definition of done)

A change is not done until:

- **Backend** (run from `backend/`): `uv run pytest`, `uv run ruff
  check`, `uv run ruff format --check`, and `uv run mypy` all pass.
- **MCP** (run from `mcp/`): the same four — `uv run pytest`, `uv run
  ruff check`, `uv run ruff format --check`, `uv run mypy`.
- **Frontend** (run from `frontend/`): `npm test`, `npm run lint`
  (oxlint), `npm run typecheck` (tsc), and `npm run build` all pass. If
  `npm` is not on your PATH, use the fallback the Makefile uses:
  `/home/onthemove/.local/nodejs/bin/npm`. Lint currently reports
  exactly three pre-existing `react(set-state-in-effect)` warnings
  (RecipesScreen, CalendarScreen, ShoppingListScreen) — known and out of
  scope; they are not new and must not be silenced without discussion.
- Every new public function, class, and module has the docstring required by
  §2.
- **Ownership boundaries:** artisan owns `frontend/`; foundry owns
  `backend/`, `db/`, and `mcp/`. Changes outside your subtree go through
  the owning specialist.
- **Shared test database:** the backend and MCP pytest suites both use
  the dedicated `test_home_assist` database — never run them
  concurrently.

## 8. Testing conventions

- Framework: pytest, run from `backend/`.
- Test files: `test_*.py` under `backend/tests/`.
- The MCP suite uses the same framework, run from `mcp/`, with test
  files `test_*.py` under `mcp/tests/`. It shares the backend's
  `test_home_assist` database — never run the two suites concurrently.
- Test function names: `test_<subject>_<condition>_<expected>`, e.g.
  `test_create_notification_recurring_expands_occurrences`.
- **Test business logic at the service layer**, not only through HTTP —
  service-layer tests must not require a running FastAPI app.
- Pure engine modules (e.g. `services/ingredient_merge.py`) are tested
  directly — no DB fixtures or app needed.

## 9. Database conventions

- Models: SQLAlchemy 2.0, one model per file in `backend/app/models/`, all
  subclassing `app.core.db.Base`.
- **Every schema change ships an Alembic migration in the same commit.**
  Migrations live in `backend/alembic/versions/` and run from `backend/`
  (`uv run alembic ...`) against `Settings.database_url`.
- The application never creates or alters tables at startup — migrations are
  the only thing that touches the schema.
- Autogenerated migrations (from `Base.metadata`) are a starting point; they
  are reviewed and edited like any other code.
- DB tests use the fixtures in `backend/tests/conftest.py`, which create a
  dedicated `test_home_assist` database per session and roll back each
  test's transaction. Tests must not assume data from other tests or from
  the application database.

Frontend:

- Framework: vitest (jsdom + Testing Library), run from `frontend/`
  (`npm test`).
- Test files are colocated with their source as `*.test.ts(x)`.
- Test pure logic in the `lib/` helpers and behavior in the screens, with
  the API mocked at the module boundary (`vi.mock('../lib/api')`).
  Component tests must not hit the network.
