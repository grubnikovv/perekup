# PEREKUP.RF — частые команды. Запуск: make <команда>
.PHONY: help up down logs ps infra backend-dev frontend-dev migrate migration test test-backend lint openapi e2e clean

COMPOSE = docker compose

help: ## Показать список команд
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

up: ## Собрать и запустить весь проект → http://localhost:8080 (почта: http://localhost:8025)
	$(COMPOSE) up -d --build
	@echo "Готово: http://localhost:8080  |  письма: http://localhost:8025  |  API: http://localhost:8080/api/v1/docs"

down: ## Остановить проект (данные сохраняются)
	$(COMPOSE) down

logs: ## Логи всех сервисов
	$(COMPOSE) logs -f --tail=100

ps: ## Статус сервисов
	$(COMPOSE) ps

infra: ## Только инфраструктура (БД, Redis, S3, почта) — для разработки с hot reload
	$(COMPOSE) up -d postgres redis s3 mailpit

backend-dev: ## API с автоперезагрузкой (нужен make infra)
	cd backend && uv run alembic upgrade head && S3_ENDPOINT_URL=http://localhost:8333 EMAIL_BACKEND=smtp APP_BASE_URL=http://localhost:3000 uv run uvicorn app.main:app --reload --port 8000

frontend-dev: ## Сайт с автоперезагрузкой → http://localhost:3000
	cd frontend && pnpm install && pnpm dev

migrate: ## Применить миграции БД
	cd backend && uv run alembic upgrade head

migration: ## Создать миграцию: make migration m="описание"
	cd backend && uv run alembic revision --autogenerate -m "$(m)"

test: test-backend ## Все быстрые тесты (backend)

test-backend: ## Тесты backend (нужен make infra)
	cd backend && uv run pytest -q

lint: ## Линтеры и проверка типов
	cd backend && uv run ruff check app tests migrations && uv run ruff format --check app tests migrations && uv run mypy app
	cd frontend && pnpm lint && pnpm typecheck

openapi: ## Обновить openapi.json и типы для frontend
	cd backend && uv run python -c "import json; from app.main import create_app; print(json.dumps(create_app().openapi(), ensure_ascii=False, indent=2))" > openapi.json
	cd frontend && pnpm gen:api

e2e: ## E2E-тесты Playwright (поднимает стек с повышенными лимитами)
	RATE_LIMIT_LOGIN_PER_MIN=1000 RATE_LIMIT_REGISTER_PER_MIN=1000 RATE_LIMIT_PASSWORD_PER_MIN=1000 $(COMPOSE) up -d --build
	cd e2e && pnpm install && pnpm exec playwright install chromium && pnpm test

clean: ## Остановить и УДАЛИТЬ все локальные данные (БД, файлы)
	$(COMPOSE) down -v
