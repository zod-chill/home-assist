# Home Assist — development and Docker targets.
#
# npm is not on the default PATH on this machine; NPM resolves to it
# automatically and can be overridden: `make NPM=/path/to/npm frontend-dev`.

NPM := $(shell command -v npm 2>/dev/null || echo /home/onthemove/.local/nodejs/bin/npm)

.PHONY: db-up db-down install dev frontend-dev worker mcp migrate test lint typecheck build up down logs ps

db-up: ## Start Postgres in Docker and wait until it is healthy
	docker compose up -d db
	docker compose wait db

db-down: ## Stop Postgres
	docker compose down

install: ## Install all dependencies (backend, mcp, frontend)
	cd backend && uv sync
	cd mcp && uv sync
	cd frontend && $(NPM) ci

dev: ## Run the API with reload on :8000
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend-dev: ## Run the React dev server (Vite, proxies /api → :8000)
	cd frontend && $(NPM) run dev

worker: ## Run the notification worker (polls and delivers due events)
	cd backend && uv run python -m app.worker

mcp: ## Run the MCP server (streamable-HTTP on :8081)
	cd mcp && uv run python -m home_assist_mcp

migrate: ## Apply database migrations (host-side, against localhost:5432)
	./db/migrate.sh

test: ## Run every test suite (backend, mcp, frontend)
	cd backend && uv run pytest
	cd mcp && uv run pytest
	cd frontend && $(NPM) test

lint: ## Ruff check + format check (backend, mcp) and oxlint (frontend)
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd mcp && uv run ruff check . && uv run ruff format --check .
	cd frontend && $(NPM) run lint

typecheck: ## Mypy (backend, mcp) and tsc (frontend)
	cd backend && uv run mypy app
	cd mcp && uv run mypy src
	cd frontend && $(NPM) run typecheck

build: ## Build all container images
	docker compose build

up: ## Build and start the whole stack in the background
	docker compose up -d --build

down: ## Stop the whole stack (volumes are kept)
	docker compose down

logs: ## Follow logs for the whole stack
	docker compose logs -f

ps: ## Show container status
	docker compose ps
