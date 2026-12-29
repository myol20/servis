API := apps/api
WEB := apps/web
UV := uv run --directory $(API) --locked
NPM := npm --prefix $(WEB)
COMPOSE := docker compose --env-file .env -f infra/docker-compose.yml

.PHONY: install up down logs migrate lint format typecheck test test-api test-web test-e2e ml-export backup restore-drill audit

install:
	uv sync --directory $(API) --locked
	$(NPM) ci
	$(NPM) run e2e:install

up:
	$(COMPOSE) up --build --detach --wait

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs --follow

migrate:
	$(COMPOSE) run --rm migrate

lint:
	$(UV) ruff check .
	$(UV) ruff format --check .
	$(NPM) run lint

format:
	$(UV) ruff check --fix .
	$(UV) ruff format .
	$(NPM) run format

typecheck:
	$(UV) mypy
	$(NPM) run typecheck

test: test-api test-web test-e2e

test-api:
	$(UV) pytest

test-web:
	$(NPM) run test

test-e2e:
	$(NPM) run test:e2e

# Kullanım: make ml-export OUT=ml-exports/deneme
ml-export:
	uv run --directory $(API) --locked --env-file ../../.env python -m app.ml.cli export --output $(OUT)

# Kullanım: make backup OUT=backups/oto.otobkp
backup:
	uv run --directory $(API) --locked --env-file ../../.env python -m app.ops.backup create --output $(OUT)

# Kullanım: make restore-drill OUT=backups/tatbikat.otobkp
restore-drill:
	uv run --directory $(API) --locked --env-file ../../.env python -m app.ops.backup drill --output $(OUT) --report $(OUT).json

audit:
	uv export --directory $(API) --locked --all-groups --no-emit-project --output-file .requirements-audit.txt --quiet
	uvx pip-audit==2.10.1 -r $(API)/.requirements-audit.txt --disable-pip --require-hashes
	$(NPM) audit --audit-level=high
