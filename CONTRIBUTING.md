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
| `backend/app/worker.py` | Background polling/delivery worker (`python -m app.worker`) |
| `backend/app/mcp_server.py` | MCP server (FastMCP, stdio transport) over the service layer |
| `backend/tests/` | pytest test suite |
| `backend/scripts/` | One-off operational scripts (data seeding) |
| `backend/alembic/` | Alembic migration config and versions |
| `frontend/` | Vite + React 18 + TypeScript app (Timber theme; dev proxy `/api` → `:8000`) |
| `frontend/src/components/` | Reusable React components |
| `frontend/src/screens/` | Top-level screens/pages |
| `frontend/src/lib/` | Non-UI code (API client, hooks, utilities) |
| `frontend/src/styles/` | Theme CSS files (Timber is the design source) |
| `plans/` | Implementation plans, `NN-name.md` (3-digit zero-padded) |
| `docs/` | Decision docs and setup guides, `NN-topic-*.md` |
| `themes/` | Design sources (conservatory.css, kiln.css, timber.css) |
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
- Styles use **theme tokens only** (`var(--...)`); no raw hex colors in
  component files. Tokens come from the Timber theme in
  `frontend/src/styles/`.
- `frontend/src/lib/types.ts` mirrors the backend's Pydantic schemas — keep
  the two in sync in the same commit.
- Screens that mutate shared data stay in sync through the refresh bus in
  `frontend/src/lib/refresh.ts`: subscribe with `subscribeRefresh`, call
  `notifyRefresh` after a successful create/delete.
- Client-side validation is pre-flight only — the backend re-checks
  everything. E.164 phone checks live in `frontend/src/lib/phone.ts`;
  pure calendar math (month grid, fetch range, day grouping) lives in
  `frontend/src/lib/calendar.ts` and stays pure for testability.

## 5. Plans & docs conventions

- Implementation plans: `plans/NN-name.md`, where `NN` is 3-digit
  zero-padded (e.g. `plans/012-foo.md`).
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

- **Backend:** `ruff check` passes, `ruff format --check` passes, and
  `mypy` passes.
- **Frontend:** `tsc --noEmit` passes and `vite build` succeeds.
- Relevant tests pass (`pytest` for backend changes, `vitest` for frontend
  changes).
- Every new public function, class, and module has the docstring required by
  §2.

## 8. Testing conventions

- Framework: pytest, run from `backend/`.
- Test files: `test_*.py` under `backend/tests/`.
- Test function names: `test_<subject>_<condition>_<expected>`, e.g.
  `test_create_notification_recurring_expands_occurrences`.
- **Test business logic at the service layer**, not only through HTTP —
  service-layer tests must not require a running FastAPI app.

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
