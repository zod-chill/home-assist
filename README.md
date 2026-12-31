# home-assist

Household notification and reminder dashboard: notifications and calendar
events delivered by SMS, recipes and a shopping list, and scheduled
topic-search digests — served by a FastAPI backend, a React dashboard, a
background worker, and an MCP server, all in one compose stack.

## The services

| Service | What it is |
|---|---|
| `db` | Postgres 16 — the single database (`home_assist`) |
| `backend` | FastAPI app under `/api/v1` (+ root `/health`); migrates on startup; Swagger at `/docs` |
| `worker` | Polls every 30 s: delivers due calendar events by SMS, runs due topic searches |
| `mcp` | MCP server (streamable-HTTP at `/mcp`, port 8081) exposing 11 tools over the same service layer |
| `frontend` | React 18 + Vite + TypeScript dashboard (Vaporwave theme), served by nginx with `/api` proxied to the backend |

## Quick start

```bash
make up        # build + start all five containers
```

Then open, from this machine or any on the LAN (host `192.168.86.79`):

- Dashboard — http://192.168.86.79:8080
- API docs — http://192.168.86.79:8000/docs (liveness: `/health`)
- MCP endpoint — http://192.168.86.79:8081/mcp

`make down` stops the stack (data volume survives); `make logs` and
`make ps` inspect it. Full service map, ports, and the volume story:
[docs/03-services-and-access.md](docs/03-services-and-access.md).

## Developing

```bash
make install       # uv sync for backend + mcp, npm install for frontend
make dev           # backend with reload on :8000
make frontend-dev  # Vite dev server, /api proxied to :8000
make worker        # background worker on the host
make mcp           # MCP server on the host (:8081/mcp)
```

Gates per package (backend: pytest/ruff/mypy from `backend/`; mcp: the
same from `mcp/`; frontend: `npm test`, oxlint, tsc, build from
`frontend/`) and the ownership rules live in
[CONTRIBUTING.md](CONTRIBUTING.md). One caveat: the backend and MCP test
suites share the `test_home_assist` database — never run their pytest
suites concurrently.

## The agent team

Work in this repo is routed through ten OpenCode agents
(`.opencode/agents/`): **conductor** (entry point, routes everything),
**foreman** (interviews you, writes the high-level plan), **blueprint**
(scoped implementation plans), **sleuth** (read-only codebase
investigation), **artisan** (frontend — owns `frontend/`), **foundry**
(backend — owns `backend/`, `db/`, `mcp/`), **stylist** (design
authority), **sentinel** (tests), **scribe** (docs), **coach** (agent
definitions). Three skills ship alongside: `frontend-design`,
`torrent-movies`, and `vaporwave-theme`.

## Where things are documented

- [docs/03-services-and-access.md](docs/03-services-and-access.md) —
  containers, ports, LAN URLs, volume, build story, dev-vs-prod.
- [docs/02-mcp-setup.md](docs/02-mcp-setup.md) — MCP transport, tools,
  env vars, client connection.
- [docs/01-sms-provider-decision.md](docs/01-sms-provider-decision.md) /
  [docs/01-sms-provider-setup.md](docs/01-sms-provider-setup.md) —
  Twilio decision and credentials setup.
- [CONTRIBUTING.md](CONTRIBUTING.md) — layout, conventions, gates,
  ownership.
- [thinking/desk-agent/](thinking/desk-agent/) — the desk-agent project,
  including its MCP integration; [thinking/wifi-hud/](thinking/wifi-hud/)
  — the Wi-Fi HUD project.
- `db/README.md` — Postgres bootstrap and migrations;
  `frontend/README.md` — the frontend package.