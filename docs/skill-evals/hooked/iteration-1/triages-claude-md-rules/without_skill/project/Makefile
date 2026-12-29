.PHONY: help fmt lint test test-fast

help: ## List the targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/ —/'

fmt: ## Format with ruff
	uv run ruff format .

lint: ## ruff check + mypy (about 8 s)
	uv run ruff check .
	uv run mypy src

test: ## Full suite with Postgres integration tests (about 12 min)
	docker compose up -d db
	uv run pytest

test-fast: ## Unit tests only (about 20 s)
	uv run pytest -m "not integration"
