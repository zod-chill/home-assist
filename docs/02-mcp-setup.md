# MCP Server Setup

The backend ships an MCP (Model Context Protocol) server that exposes the
household data — people, notifications, calendar events, and a test SMS
sender — to any MCP client (OpenCode, Claude Desktop, etc.) over stdio.
It lives in `backend/app/mcp_server.py` and is a thin wrapper over the same
service layer the HTTP API uses, so behavior, validation, and errors match
the API exactly.

## 1. Run the server manually

The server speaks JSON-RPC over stdin/stdout, so running it in a terminal
just blocks waiting for a client — it is meant to be launched *by* an MCP
client, not used interactively.

```bash
make mcp
# or, equivalently:
cd backend && uv run python -m app.mcp_server
```

Prerequisites: Postgres up (`make db-up`) and the database migrated
(`make db-up` runs the baseline; see the main README). The server reads the
same `backend/.env` the API and worker use.

## 2. Database connectivity (env vars)

The MCP server uses `app.core.config.Settings`, which reads environment
variables (or a local `backend/.env` file, mirroring `backend/.env.example`):

| Env var | Required | Default | Purpose |
|---|---|---|---|
| `DATABASE_URL` | yes (in practice) | `postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist` | Postgres DSN for the MCP server's read/write access |
| `SMS_PROVIDER` | no | `fake` | `fake` (no-op, logs) or `twilio`; used by the `send_test_sms` tool |
| `SMS_FROM` | for real sends | empty | Sender number in E.164 format |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` | for real sends | empty | Twilio credentials; see `docs/01-sms-provider-setup.md` |

Everything else (`CORS_ORIGINS`, `APP_VERSION`, `WORKER_POLL_SECONDS`) is
ignored by the MCP server. If you point the server at a non-default
Postgres, set `DATABASE_URL` in the client's env block (below) or in
`backend/.env`.

## 3. Configure an MCP client (stdio)

Standard stdio client config. `cd backend && uv run python -m app.mcp_server`
keeps the server inside the project's `uv` environment; `env` passes the DB
DSN (and SMS settings, if you want real test sends) through.

```json
{
  "mcpServers": {
    "home-assist": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/to/this/repo/backend", "python", "-m", "app.mcp_server"],
      "env": {
        "DATABASE_URL": "postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist",
        "SMS_PROVIDER": "fake"
      }
    }
  }
}
```

Notes:

- **OpenCode** (`.opencode/opencode.json`): add the `home-assist` entry under
  `"mcp"` (same shape as above).
- **Claude Desktop** (`claude_desktop_config.json`): add the same entry under
  `mcpServers`.
- If `backend/.env` already holds your `DATABASE_URL`, you can drop it from
  the `env` block — `Settings` reads the `.env` file automatically.
- `uv` must be on the client's `PATH` (or use its absolute path). `--directory`
  points `uv` at the `backend/` project so the right virtualenv is used.

## 4. Tools

| Tool | Description |
|---|---|
| `list_people` | List household people ordered by name (id, name, color, is_active). |
| `list_notifications` | List notifications (upcoming or past) with schedule, recipients, and upcoming occurrences. |
| `create_notification` | Create a notification and queue its pending delivery events; validates recurrence, end date, and phone numbers. |
| `update_notification` | Partially update a notification; changing schedule fields regenerates future pending events. |
| `delete_notification` | Delete a notification and its future pending events (sent/failed events kept as history). |
| `list_calendar_events` | List calendar events starting within an inclusive day range, ordered by start time. |
| `send_test_sms` | Send a test SMS through the configured provider; provider errors come back in the result, never as a failed call. |
