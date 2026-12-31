# 03 — MCP Integration: How the Desk Agent Plugs Into the Repo's Server

The repo already ships the server the desk agent needs:
`mcp/src/home_assist_mcp/server.py`, built by `create_server()` — a FastMCP
server exposing the household services. The desk agent is just another MCP
client, the same way OpenCode or Claude Desktop is. Nothing on the server
side changes.

---

## Transport

- **Streamable HTTP** — the server's native transport
  (`create_server().run(transport="streamable-http")`, via `make mcp` or the
  `mcp` compose service).
- **Endpoint:** `http://<host>:8081/mcp` — path `/mcp` is the server's
  default (`MCP_STREAMABLE_HTTP_PATH`), port 8081 is published on `0.0.0.0`,
  and DNS-rebinding protection is off by default, so any LAN client can
  connect. Today that host is `192.168.86.79` (the compose box); the desk
  agent's config points at it with `DESK_MCP_URL`.
- **Client library:** the official `mcp` Python SDK — the same package the
  server uses (`mcp<2`), client side. No stdio, no subprocess: the server is
  a separate process on another machine, so HTTP is the only sane transport.

## Connection and call flow

```python
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async with streamablehttp_client("http://192.168.86.79:8081/mcp") as (read, write, _):
    async with ClientSession(read, write) as session:
        await session.initialize()
        tools = await session.list_tools()          # once, at startup; cached
        result = await session.call_tool(
            "list_notifications", {"status": "upcoming"}
        )
```

The agent holds one session for the life of the process, reconnecting with
backoff if the compose stack restarts. Tool schemas are fetched once at
startup and cached; a changed tool list on the server is picked up on
reconnect.

## The tools, and which voice request uses each

The server currently registers seven tools (see `create_server()`):

| Tool | Voice request that reaches for it |
|---|---|
| `list_notifications(status)` | "What's coming up?" / "What reminders do I have?" |
| `list_calendar_events(start, end)` | "What's on tomorrow?" — the agent computes the date range from the spoken day. |
| `create_notification(title, description, scheduled_at, recurrence, end_date, recipients)` | "Remind me to take out the trash at six." The agent resolves "six" to an ISO datetime, picks recipients from the household, and **reads the created reminder back** for confirmation. |
| `update_notification(id, …)` | "Move the trash reminder to Friday." The agent lists first to find the id, then updates — and confirms the new schedule out loud. |
| `delete_notification(id)` | "Cancel the trash reminder." Destructive: the agent lists, names the match, and requires a yes before calling. |
| `list_people()` | "Who's in the house?" — also how the agent resolves "text Jordan" to a phone number. |
| `send_test_sms(to, body)` | "Text me the list." Never fails the call; provider errors come back in the result and the agent says them. |

Two rules the agent's system prompt enforces:

1. **Read before write.** Any update/delete finds its target by listing
   first; a wrong-id write is worse than a clarification question.
2. **Confirm out loud.** Creates, updates, deletes, and SMS all get a spoken
   confirmation of what changed. The user is across the kitchen, not looking
   at a screen.

## What is *not* in MCP yet — and the HTTP path

The shopping list and recipes exist only in the backend's FastAPI services
(`backend/app/services/shopping_list_service.py`, `recipe_service.py`),
exposed over HTTP at `:8000/api/v1/…`. Until MCP tools for them land, the
agent calls them directly with httpx:

- "What's on the grocery list?" → `GET /api/v1/shopping-list` → read the
  unchecked names back, grouped.
- "Add milk to the list." → `POST /api/v1/shopping-list/items`.
- "What can I make with chicken?" → `GET /api/v1/recipes` → match titles
  against the transcript locally.

When the repo adds MCP tools for these, the agent's tool list grows by
config, not code — the MCP client and the HTTP client sit behind the same
`HouseholdData` interface in the agent.

## Search

Out of MCP and out of the backend: web questions ("what's the weather",
"who won") go through the `SearchProvider` protocol — DuckDuckGo
(`ddgs`) by default, Brave or Tavily later as drop-in implementations.
Results are summarized by the LLM and spoken; the agent never reads URLs
aloud.

## Failure behavior

| Condition | Agent behavior |
|---|---|
| MCP session down | "I can't reach the house data right now." Household questions are answered only from what is already in context — never invented. |
| Tool call raises | The server surfaces service errors as tool errors (`NotFoundError`, `ValidationError`); the agent speaks the message and offers to retry. |
| Ambiguous target ("the trash one") | List, name the candidates, ask which. One clarification, then commit. |
