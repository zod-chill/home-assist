# Services and Access

The full stack runs as five containers defined in `docker-compose.yml`
(compose project name `home-assist`). This doc covers what each container
is, how to reach it, how to start and stop the stack, how each image is
built, and how the dev and prod serving paths differ.

## 1. The five containers

| Service  | Image                 | Built from                | Host port | Container port | Role |
|----------|-----------------------|---------------------------|-----------|----------------|------|
| `db`     | `postgres:16-alpine`  | stock image               | 5432      | 5432           | Postgres; database `home_assist`, user `home_assist` |
| `backend`| `home-assist-backend` | `backend/Dockerfile`      | 8000      | 8000           | FastAPI app; runs Alembic migrations on startup |
| `mcp`    | `home-assist-mcp`     | `mcp/Dockerfile` (context: repo root) | 8081 | 8081        | FastMCP streamable-HTTP server at `/mcp` |
| `frontend` | `home-assist-frontend` | `frontend/Dockerfile`   | 8080      | 8080           | nginx serving the built dashboard; `/api` proxied to `backend:8000` |
| `worker` | `home-assist-backend` (same image, different command) | `backend/Dockerfile` | — (none published) | — | Background poller: `uv run python -m app.worker`, due calendar events + due topics every `WORKER_POLL_SECONDS` (30) |

Start-up order is enforced with healthchecks: `backend` waits for `db` to
be healthy, and `mcp`, `frontend`, and `worker` all wait for `backend` to
pass its `/health` probe.

## 2. Reach it from the LAN

All published ports bind `0.0.0.0`, so from any machine on the home
network use the host address (currently `192.168.86.79`):

| What | URL |
|---|---|
| Dashboard (frontend) | http://192.168.86.79:8080 |
| API docs (Swagger) | http://192.168.86.79:8000/docs |
| API liveness probe | http://192.168.86.79:8000/health |
| MCP endpoint (streamable-HTTP) | http://192.168.86.79:8081/mcp |
| Postgres | `localhost:5432` — host-only; not exposed for LAN use |

From the host itself the same URLs work on `localhost`. The dashboard is
same-origin: nginx serves the SPA and proxies `/api/` to the backend
container, so the frontend's relative `/api/v1` calls need no CORS. The
backend's `CORS_ORIGINS` only matters for direct API access: the code
default is `http://localhost:5173`, and compose overrides it with
`http://localhost:5173`, `http://192.168.86.79:8080`, and
`http://192.168.86.79:8000` for the LAN.

## 3. The data volume

Postgres data lives in the named volume `db_data`, which is pinned to the
explicit name **`home-assist-frontend_db_data`**:

```yaml
volumes:
  db_data:
    name: home-assist-frontend_db_data
```

The volume predates the repo move — it was created back when the compose
project was named `home-assist-frontend` — and it holds real data. Docker
names volumes `<project>_<volume>` by default, so without the explicit
`name:` a project rename would have orphaned the old volume and started
fresh on an empty one. The explicit name keeps the stack pointing at the
existing data across renames.

## 4. Start, stop, inspect

```bash
make up        # build (if needed) and start all five containers
make down      # stop and remove the containers (volume survives)
make logs      # follow logs for the whole stack
make ps        # container status + healthchecks
```

Useful single-service variants: `make db-up` / `make db-down` for just
Postgres, and `make build` to rebuild images without starting. The
backend container runs `alembic upgrade head` on startup (see
`backend/entrypoint.sh`), so a fresh volume is migrated automatically;
on the host, `./db/migrate.sh` does the same against a running Postgres.

## 5. Build-per-service story

Each service that ships code has its own Dockerfile:

- `backend/Dockerfile` — installs the backend package with `uv`, copies
  the app, and uses `backend/entrypoint.sh` (migrate, then serve with
  uvicorn). The `worker` service reuses this same image and only changes
  the command.
- `frontend/Dockerfile` — builds the Vite app and serves the output with
  nginx.
- `mcp/Dockerfile` — **builds from the repository root**, not from
  `mcp/`: `docker-compose.yml` sets `context: .` with
  `dockerfile: mcp/Dockerfile`. The reason is the package's editable path
  dependency — `mcp/pyproject.toml` depends on `home-assist-backend` at
  `../backend`, so the build context must include the `backend/`
  directory for the install to resolve.

## 6. Dev vs prod serving

- **Prod (containers):** nginx listens on 8080 inside the frontend
  container. Unknown paths fall back to `index.html` (SPA routing), real
  assets are served from disk, and `/api/` is proxied to
  `http://backend:8000`. One origin covers app and API.
- **Dev (host):** the Vite dev server (`make frontend-dev`) serves the
  app and proxies `/api` to `http://localhost:8000` (see
  `frontend/vite.config.ts`), while the API runs under `make dev`
  (uvicorn reload) and the worker under `make worker`. The MCP server
  runs standalone with `make mcp`. Dev ports: frontend 5173, backend
  8000, MCP 8081.

See `docs/02-mcp-setup.md` for connecting MCP clients, and
`CONTRIBUTING.md` for the quality gates each package must pass.