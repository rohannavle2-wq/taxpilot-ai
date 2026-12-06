.PHONY: help install migrate seed api web test test-api test-e2e build docker-up backup restore lint

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## install backend + frontend dependencies
	cd backend && pip install -r requirements.txt
	cd frontend && npm ci

migrate: ## apply database migrations
	cd backend && alembic upgrade head

seed: ## create the demo workspace
	cd backend && python -m app.seed

api: ## run the API on :8000
	cd backend && uvicorn app.main:app --reload --port 8000

web: ## run the Vite dev server on :5173
	cd frontend && npm run dev

test: test-api test-e2e ## run every test

test-api: ## pytest (engines, API, isolation)
	cd backend && pytest

test-e2e: ## Playwright on Chromium
	cd e2e && npx playwright test --project=chromium

build: ## build the frontend bundle
	cd frontend && npm run build

lint: ## typecheck the frontend and byte-compile the backend
	cd frontend && npx tsc --noEmit
	cd backend && python -m compileall -q app

docker-up: ## build and start the full stack
	docker compose up -d --build

backup: ## run a database backup
	ops/backup/backup.sh

restore: ## restore a dump: make restore DUMP=path/to/file.dump
	ops/backup/restore.sh $(DUMP)
