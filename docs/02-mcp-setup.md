# MCP Server Setup

The household data is exposed over MCP (Model Context Protocol) by the
`mcp/` service — the `home_assist_mcp` package — which wraps the same
service layer the HTTP API uses (`app.services.notifications`,
`app.services.calendar`, `app.services.people`, `app.services.sms`,
`app.services.topic_service`). It speaks the **streamable-HTTP**
transport and is reachable from the home network; the old stdio server
(`backend/app/mcp_server.py`) has been deleted.

## 1. Run the server

- **Containers:** `make up` starts the `mcp` service (image
  `home-assist-mcp`, built from the repo root via `mcp/Dockerfile`) on
  port 8081, waiting for the backend to be healthy.
- **Dev:** `make mcp` (equivalently `cd mcp && uv run python -m
  home_assist_mcp`) runs it on the host against the same Postgres.

Prerequisites for the dev path: Postgres up (`make db-up`) and migrated
(the backend container migrates on startup; on the host run
`./db/migrate.sh`).

## 2. Connect a client

The endpoint is `http://<host>:8081/mcp` — on the home network,
`http://192.168.86.79:8081/mcp`.

The streamable-HTTP transport requires the `Accept` header to list both
media types. A bare POST without it is rejected with **406 Not
Acceptable**:

```bash
curl -X POST http://192.168.86.79:8081/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}'
```

Any MCP client that speaks streamable-HTTP (OpenCode, the official
`mcp` Python/TypeScript SDKs, Claude Desktop) handles this header itself;
you only meet the 406 when hand-rolling requests.

### desk-agent connection

The desk-agent client (`thinking/desk-agent/03-mcp-integration.md`)
connects over streamable-HTTP with the official `mcp` Python SDK. Point
it at the service with:

```
DESK_MCP_URL=http://192.168.86.79:8081/mcp
```

## 3. Tools (11)

| Tool | What it does |
|---|---|
| `list_people` | List household people ordered by name |
| `list_notifications` | List notifications ordered by scheduled time |
| `create_notification` | Create a notification and queue its pending delivery events |
| `update_notification` | Partially update a notification |
| `delete_notification` | Delete a notification and its future pending events |
| `list_calendar_events` | List calendar events starting within a day range |
| `send_test_sms` | Send a test SMS through the configured provider |
| `list_topics` | List all topics, newest first |
| `create_topic` | Create a topic and schedule its first run |
| `run_topic` | Run a topic now, independent of its schedule |
| `list_topic_summaries` | List a topic's stored summaries, newest first |

Tools are thin: validation lives in the Pydantic schemas
(`app.schemas.notifications`), logic in the services. Service errors
(`NotFoundError`, `ValidationError`) surface to the client as tool
errors, never as silent success.

## 4. Configuration (env vars)

Settings load from the environment with the `MCP_` prefix (and a local
`.env` in `mcp/`), mirroring `mcp/src/home_assist_mcp/config.py`:

| Env var | Default | Purpose |
|---|---|---|
| `MCP_DATABASE_URL` | `postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist` | Postgres connection — the same database the backend uses; compose sets it to the `db` service |
| `MCP_HOST` | `0.0.0.0` | Bind address — every interface, so the LAN can reach it |
| `MCP_PORT` | `8081` | Listen port |
| `MCP_STREAMABLE_HTTP_PATH` | `/mcp` | Endpoint path |
| `MCP_ALLOWED_HOSTS` | `["localhost:*", "127.0.0.1:*"]` | Hosts accepted by DNS-rebinding protection |
| `MCP_ALLOWED_ORIGINS` | `["*"]` | Origins accepted by DNS-rebinding protection |
| `MCP_ENABLE_DNS_REBINDING_PROTECTION` | `false` | Off by default; only matters when a public reverse proxy can reach the server — turn it on and narrow hosts/origins if so |

List-valued settings are JSON when set via the environment, e.g.
`MCP_ALLOWED_HOSTS='["home-assist.local"]'`.

## 5. Tests

```bash
cd mcp && uv run pytest   # 18 tests
```

The MCP suite shares the dedicated `test_home_assist` database with the
backend suite — **never run the two pytest suites concurrently**; they
would drop each other's schema.