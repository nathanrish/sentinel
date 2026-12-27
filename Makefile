.PHONY: setup check backend frontend stories e2e api-types up lab-image

setup: ## Install everything from the lockfiles
	cd backend && uv sync --locked
	cd frontend && npm ci

check: backend frontend stories ## Everything CI checks, except e2e and containers

backend:
	cd backend && uv run ruff format --check . ../scripts && uv run ruff check . ../scripts
	cd backend && uv run mypy && uv run lint-imports && uv run pytest

frontend:
	cd frontend && npm run lint && npm test && npm run build

stories:
	cd backend && uv run python ../scripts/check_traceability.py && uv run python ../scripts/check_licences.py

e2e: ## Browser test against the recorded catalogue
	cd frontend && npm run build && npm run e2e

api-types: ## Regenerate the frontend's types after an API change
	cd backend && uv run python scripts/export_openapi.py
	cd frontend && npm run generate-api

up: ## Run the whole system in containers
	docker compose up --build --wait

lab-image: ## Build the image that programs in the research lab run in
	docker build --file infra/docker/lab.Dockerfile --tag sentinel-lab backend
