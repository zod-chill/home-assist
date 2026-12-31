# Home Assist MCP server — streamable-HTTP service on :8081.
#
# The build context is the repository root (see docker-compose.yml):
# the service depends on the backend package by path (../backend), so
# both trees must be present inside the image.
FROM python:3.12-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# The backend path dependency: pyproject + package source are enough
# for uv to build and install it editable into the MCP venv.
COPY backend/pyproject.toml ./backend/
COPY backend/app ./backend/app

COPY mcp/pyproject.toml mcp/uv.lock ./mcp/
COPY mcp/src ./mcp/src
WORKDIR /app/mcp
RUN uv sync --frozen --no-dev

EXPOSE 8081

CMD ["uv", "run", "python", "-m", "home_assist_mcp"]
