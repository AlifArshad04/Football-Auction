COMPOSE = docker-compose

.PHONY: up down logs build migrate seed sh-backend test-backend

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

build:
	$(COMPOSE) build

sh-backend:
	$(COMPOSE) run --rm backend bash

migrate:
	$(COMPOSE) run --rm backend alembic upgrade head

seed:
	$(COMPOSE) run --rm backend python -m app.seed

test-backend:
	$(COMPOSE) run --rm backend pytest -q
