.DEFAULT_GOAL := help
SHELL := /bin/bash

PY := uv --directory server
NPM := npm --prefix web

.PHONY: help install dev test lint fmt type check determinism build up down logs clean web-install web-dev web-build

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

install: ## Sync Python dependencies into server/.venv
	$(PY) sync --all-extras

dev: ## Start Postgres for local development
	docker compose -f docker-compose.dev.yml up -d
	@echo "Postgres on 127.0.0.1:5432"
	@echo "API:  cd server && uv run catalog serve --reload"
	@echo "Web:  cd web && npm run dev"

test: ## Run unit and integration tests
	$(PY) run pytest

test-integration: ## Run tests that need a database (TEST_DATABASE_URL)
	$(PY) run pytest tests/integration

lint: ## Lint
	$(PY) run ruff check .

fmt: ## Format
	$(PY) run ruff format .

type: ## Type check
	$(PY) run pyright

check: lint type test ## Everything CI runs

determinism: ## Compile the fixture twice and compare bytes (CI does two runners)
	$(PY) run pytest tests/unit/test_engine_typst.py -q -k byte_identical

web-install: ## Install frontend dependencies
	$(NPM) install

web-build: ## Build the static frontend into web/build
	$(NPM) run build

web-dev: ## Run the frontend dev server
	$(NPM) run dev

build: ## Build the container image
	docker build \
	  --build-arg TARGETARCH=$$(uname -m | sed 's/x86_64/amd64/;s/aarch64/arm64/') \
	  -t catalog:dev .

up: ## Start the stack
	docker compose up -d

down: ## Stop the stack
	docker compose down

logs: ## Tail logs
	docker compose logs -f catalog

clean: ## Remove caches and local state
	rm -rf server/.pytest_cache server/.ruff_cache server/.venv web/node_modules web/.svelte-kit web/build
	docker compose -f docker-compose.dev.yml down -v
