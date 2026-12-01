# PEREKUP.RF

Аналитическая платформа поиска автомобилей для выгодной перепродажи.

**Статус:** Этап 2 «Справочник, данные и поиск» готов, ждёт приёмки. Подробности — в [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md).

## Посмотреть дизайн без установки

**https://grubnikovv.github.io/perekup/** — предпросмотр интерфейса. Сервера там нет: вход срабатывает с любыми
данными, все данные демонстрационные (это видно по жёлтой плашке сверху). Обновляется автоматически после каждого
изменения фронтенда (workflow `.github/workflows/preview.yml` → ветка `gh-pages`).

## Запуск за 5 минут

Нужен только [Docker Desktop](https://www.docker.com/products/docker-desktop/) (на Windows — с WSL 2).

```bash
git clone https://github.com/grubnikovv/perekup.git
cd perekup
docker compose up -d --build      # или: make up
```

Первый запуск собирает образы — 3–5 минут. Потом откройте:

| Что | Адрес |
|---|---|
| Сайт | http://localhost:8080 |
| Письма (подтверждение email, сброс пароля, приглашения) | http://localhost:8025 |
| Документация API | http://localhost:8080/api/v1/docs |

Зарегистрируйтесь на сайте → откройте http://localhost:8025 → нажмите ссылку в письме → войдите.
Настоящие письма никуда не уходят: в режиме разработки их перехватывает Mailpit.

Остановить: `docker compose down`. Удалить все локальные данные: `docker compose down -v`.

## Из чего состоит проект

```
backend/    API на Python (FastAPI) + фоновые задачи (Celery) + миграции БД (Alembic)
frontend/   Сайт на Next.js (React, Tailwind)
e2e/        Сквозные тесты в браузере (Playwright)
infra/      Dockerfile, настройки Caddy и локального S3
docs/       Архитектура, схема БД, API, план, интеграции, безопасность
```

Сервисы в `docker-compose.yml`: `postgres` (PostgreSQL 16 + PostGIS), `redis`, `s3` (локальное S3-хранилище SeaweedFS),
`mailpit` (перехват писем), `api`, `worker` (фоновые задачи), `beat` (расписание задач), `web` (сайт), `caddy` (единый вход на :8080).

## Администрирование

```bash
docker compose exec api python -m app.cli.make_admin you@example.com      # сделать себя администратором
docker compose exec api python -m app.cli.set_plan 4829137 PRO --days 30  # выдать тариф по ID на 30 дней
docker compose exec api python -m app.cli.sync_source demo                # обновить демо-объявления сейчас
docker compose exec api python -m app.cli.seed_reference                  # перезагрузить справочники (после правки backend/seeds)
```
После этого в меню появится раздел «Админка» — там тарифы выдаются мышкой.

## Для разработки

Нужны: Python 3.12 + [uv](https://docs.astral.sh/uv/), Node.js 22 + pnpm.

```bash
make infra          # БД, Redis, S3, почта в Docker
make backend-dev    # API с автоперезагрузкой на :8000
make frontend-dev   # сайт с автоперезагрузкой на http://localhost:3000
make test           # тесты backend
make lint           # линтеры и типы
make e2e            # тесты в браузере (desktop + мобильный)
make help           # все команды
```

После изменения API выполните `make openapi` — обновятся `backend/openapi.json` и TypeScript-типы фронтенда.

## Документация
- [Архитектура](docs/ARCHITECTURE.md) · [Схема БД](docs/DATABASE.md) · [API](docs/API.md)
- [План разработки и отчёты по этапам](docs/DEVELOPMENT_PLAN.md) · [Интеграции](docs/INTEGRATIONS.md) · [Безопасность](docs/SECURITY.md)

> Расчёты прибыли, рыночной стоимости, индекса привлекательности и ИИ-анализ фото носят
> информационно-аналитический характер и не являются гарантией доходности, юридической чистоты
> или технического состояния автомобиля.
