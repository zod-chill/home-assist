.PHONY: db-up db-down install dev worker mcp test lint typecheck frontend-dev

db-up: ## Start Postgres in Docker and wait until it is healthy
	docker compose up -d db
	docker compose wait db

db-down: ## Stop Postgres
	docker compose down

install: ## Install backend dependencies (uv sync)
	cd backend && uv sync

dev: ## Run the API with reload on :8000
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend-dev: ## Run the React dev server (Vite, proxies /api → :8000)
	cd frontend && npm run dev

worker: ## Run the notification worker (polls and delivers due events)
	cd backend && uv run python -m app.worker

mcp: ## Run the MCP server (stdio)
	cd backend && uv run python -m app.mcp_server

test: ## Run the backend test suite
	cd backend && uv run pytest

lint: ## Ruff check + format check
	cd backend && uv run ruff check . && uv run ruff format --check .

typecheck: ## Mypy
	cd backend && uv run mypy app
