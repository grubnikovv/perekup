# PEREKUP.RF — Архитектура (черновик v0, на согласовании)

> Статус: **предложение к согласованию** (ТЗ v1.1, п. 25.1). Код не генерируется до утверждения владельцем проекта.

## 1. Ключевые архитектурные решения

| # | Решение | Обоснование |
|---|---------|-------------|
| A1 | **Модульный монолит** (один Python-пакет `app`), два процесса: `api` (FastAPI/Uvicorn) и `worker` (Celery) + `beat` (планировщик) | ТЗ 16.1. Один кодовый базис, общие модели/сервисы, простой деплой. Границы модулей контролируются линтером импортов. |
| A2 | **Celery 5 + Redis** (решение принято), очереди `sync`, `analytics`, `photo_ai`, `notifications`, `default`, `maintenance`, `dlq` | ТЗ 16.2. Задачи, которым нужен async-код, получат один event loop на процесс воркера. Окончательно упавшие задачи попадают в очередь `dlq`, которую воркеры не читают, — для разбора и ручного перезапуска. |
| A3 | **PostgreSQL 16 + PostGIS + pg_trgm** | Геопоиск по радиусу через `geography(Point,4326)` + GiST + `ST_DWithin` — точнее и быстрее ручной гаверсинусной формулы. Поддерживается в Yandex Managed PostgreSQL и Selectel. |
| A4 | **Денормализованная поисковая проекция `listing_search`** (1 строка на активное объявление) | Требование 500 мс на 100k объявлений при сортировке по прибыли/индексу. Проекция обновляется пайплайном, а не вычисляется на лету через JOIN-ы 6 таблиц. |
| A5 | Сортировка/фильтры списка — по **системному (базовому) расчёту**; пересчёт под пользовательский профиль расходов — в карточке и для топ-N результатов | Пересчитать прибыль 100k объявлений под каждого пользователя на каждый запрос невозможно в 500 мс. Для уведомлений пересчёт под профиль пользователя выполняется в воркере. |
| A6 | **Деньги — `Decimal` / `NUMERIC(14,2)`** везде, единый тип `Money` с округлением `ROUND_HALF_UP` до копеек; проценты/ставки — `NUMERIC(7,4)` | ТЗ 17, 25.2. Запрет `float` закрепляется линтером и тестами. |
| A7 | **Провайдеронезависимые порты** (интерфейсы) для: источников (`SourceAdapter`), VLM (`PhotoAnalysisProvider`), проверок (`VehicleCheckProvider`), оплаты (`PaymentProvider`), уведомлений (`NotificationChannel`), хранилища (`ObjectStorage`) | ТЗ 25.2. Реализация «не подключено» — честная: адаптер без ключа имеет статус `not_configured` и не возвращает данных. |
| A8 | **Конфигурация скоринга версионируется** (`scoring_configs`), каждый расчёт хранит `config_version` | ТЗ 4.3 «прозрачность правил»; воспроизводимость расчётов. |
| A9 | **Same-origin**: reverse-proxy (Caddy) отдаёт `/` → Next.js, `/api` → FastAPI | JWT в httpOnly cookie без CORS-проблем; `SameSite=Lax` + double-submit CSRF-токен для мутирующих запросов. |
| A10 | Frontend получает типы API **генерацией из OpenAPI** (`openapi-typescript`) | ТЗ 18: контракты фиксируются до реализации frontend. Расхождение контракта ломает сборку. |

## 2. Схема компонентов

```
                   ┌──────────────── Caddy (TLS, gzip, /api → api, / → web) ────────────────┐
 Браузер / PWA ───▶│                                                                         │
                   └───────┬─────────────────────────────────────────┬───────────────────────┘
                           │                                         │
                    ┌──────▼──────┐                          ┌───────▼────────┐
                    │  web        │  SSR/RSC → /api (cookie) │  api (FastAPI) │◀── Telegram webhook
                    │  Next.js    │─────────────────────────▶│  /api/v1       │◀── Payment webhooks
                    └─────────────┘                          └───┬───────┬────┘
                                                                 │       │ enqueue
                                    ┌────────────────────────────▼─┐   ┌─▼──────────────┐
                                    │ PostgreSQL 16 + PostGIS      │   │ Redis           │
                                    │ (ПДн — сервер в РФ)          │   │ broker + cache  │
                                    └────────────────────────────▲─┘   └─┬──────────────┘
                                                                 │       │
                     ┌───────────────────────────────────────────┴───────▼─────────────────┐
                     │ worker (Celery):  sync │ analytics │ photo_ai │ notifications │ maint │
                     │ beat: расписания адаптеров, мониторинг, очистка, переоценка          │
                     └───┬──────────────┬─────────────────┬──────────────────┬─────────────┘
                         │              │                 │                  │
                  Source Adapters   VLM-провайдер   B2B-проверки       Telegram / Email
                  (фиды, торги,     (через порт)    (Автокод и др.)
                   CSV, demo)
                         │
                     S3 (локально SeaweedFS / в проде Yandex Object Storage): фото, импорты, документы
```

## 3. Конвейер обработки объявления

### Контур 1 (для всех новых/изменённых объявлений, очередь `analytics`)

```
adapter.fetch() ──▶ RawListing ──▶ [1] ingest (upsert Listing + ListingSnapshot при изменении)
                                   [2] normalize  (catalog: алиасы → make/model/generation/modification; город → region/city/geo)
                                   [3] dedupe     (VIN/Frame → Vehicle; иначе вероятностный матч → флаг possible_duplicate)
                                   [4] seller_scoring
                                   [5] valuation  (аналоги, IQR, каскад холодного старта; кэш на (generation, year, region, ...))
                                   [6] profit     (системный профиль, 3 сценария, max_buy_price)
                                   [7] score      (предварительный индекс, veto, confidence)
                                   [8] project    (обновление listing_search)
                                   [9] match      (сопоставление с SearchProfiles → события уведомлений)
```

* Каждый шаг идемпотентен (ключ — `listing_id` + хэш входных данных), шаги — цепочка Celery-задач с retry/backoff, неуспешные — в `dlq`.
* Переоценка рынка выполняется пакетно (beat, раз в N часов по «грязным» сегментам), а не на каждый новый листинг.

### Контур 2 (по запросу или авто-триггер тарифа PRO/BUSINESS при предварительном индексе ≥ порога)

```
[10] photo_analysis (очередь photo_ai; кэш по photos_hash; лимит фото и квоты тарифа)
[11] vehicle_checks (очередь sync/analytics; только при подключённом провайдере и квоте)
[12] rescore        (итоговый индекс, veto-правила, уточнение финансовой модели) ──▶ project ──▶ notify (если порог пересечён)
```

Квота списывается через `usage_events` **до** вызова внешнего API (резерв), подтверждается после успешного вызова, откатывается при сбое.

## 4. Модули backend и правила границ

Каждый модуль: `models.py` (SQLAlchemy), `schemas.py` (Pydantic), `repository.py`, `service.py`, `router.py`, `tasks.py` (Celery), `public.py` (единственная точка импорта для других модулей), `tests/`.

Правила (контролируются тестом `tests/unit/test_module_boundaries.py`):
1. Модуль A может импортировать из модуля B **только** `B.public`.
2. `core` и `shared` не импортируют модули.
3. Чистая доменная логика (расчёт прибыли, налоги, индекс, валюация) — **без I/O**, в `domain/`-подпакетах, покрывается unit-тестами на 100% ветвей.

| Модуль | Ответственность | Очередь |
|--------|-----------------|---------|
| `auth` | регистрация, вход, refresh-ротация, сброс пароля, согласия 152-ФЗ | — |
| `users` | профиль, настройки, тихие часы, привязка Telegram, экспорт/удаление ПДн | `maintenance` |
| `organizations` | организации, участники, приглашения, RBAC | — |
| `catalog` | справочник авто + алиасы, регионы/города, нормализатор | — |
| `sources` / `source_adapters` | реестр источников, адаптеры, `SyncJobs`, статус | `sync` |
| `vehicles` / `listings` | Vehicle, Listing, Snapshots, Images, импорт CSV/XLSX, ручное добавление | `sync` |
| `deduplication` | VIN/Frame, вероятностный матч, perceptual hash | `analytics` |
| `seller_scoring` | собственник vs коммерческий продавец | `analytics` |
| `search` | фильтры, геопоиск, сортировки, проекция `listing_search` | — |
| `market_valuation` | аналоги, IQR, взвешивание, холодный старт, ликвидность | `analytics` |
| `profit_calculator` | расходы, налоги, НДС, сценарии, max buy price | — (чистая логика) |
| `attractiveness_scoring` | 6 компонентов, veto/cap, confidence, explanation | `analytics` |
| `photo_analysis` | порт VLM, ресайз, кэш, бюджет | `photo_ai` |
| `vehicle_checks` | порт B2B-проверок, история проверок | `sync` |
| `auctions` | лоты, график снижения, калькулятор макс. ставки | — |
| `search_profiles` / `monitoring` | сохранённые поиски, детекция изменений | `analytics` |
| `notifications` | in-app, email, Telegram-бот, дедуп по `event_key`, тихие часы | `notifications` |
| `deals` | CRM сделок, расходы, план/факт, статистика | — |
| `subscriptions` / `usage_tracking` | тарифы, квоты, платёжный порт | — |
| `admin` / `audit_logs` | админка, аудит | — |

## 5. Структура монорепозитория

```
.
├── backend/
│   ├── pyproject.toml            # uv; ruff, mypy --strict, pytest
│   ├── alembic.ini
│   ├── migrations/               # Alembic (async env), только миграциями
│   ├── app/
│   │   ├── main.py               # create_app(): роутеры, middleware, обработчики ошибок RFC 7807
│   │   ├── worker.py             # Celery app, очереди, beat schedule, DLQ
│   │   ├── core/                 # config (pydantic-settings), db, security, errors, pagination,
│   │   │                         # rate_limit, logging (JSON), money (Money/Percent), clock
│   │   ├── shared/               # Base, UUID/timestamp mixins, ports (интерфейсы), events
│   │   └── modules/<module>/     # см. раздел 4
│   ├── seeds/                    # справочник авто, регионы/города, демо-датасет (is_demo=true)
│   └── tests/                    # integration (testcontainers: Postgres+PostGIS, Redis)
├── frontend/
│   ├── package.json              # pnpm; Next.js (App Router), TS strict, Tailwind, shadcn/ui, TanStack Query
│   ├── src/app/
│   │   ├── (public)/             # лендинг, вход, регистрация, политика ПДн
│   │   └── (app)/                # dashboard, search, listings/[id], auctions, saved-searches,
│   │                             # favorites, notifications, deals, cost-profiles, settings, billing, team
│   ├── src/components/ui/        # shadcn
│   ├── src/features/<feature>/   # компоненты + хуки фичи
│   └── src/lib/api/              # сгенерированные типы OpenAPI + fetch-клиент
├── e2e/                          # Playwright (desktop + mobile-профили)
├── infra/
│   ├── caddy/Caddyfile
│   ├── docker/                   # Dockerfile.backend, Dockerfile.frontend
│   └── scripts/                  # backup, restore, seed
├── docs/                         # ARCHITECTURE, DATABASE, API, DEVELOPMENT_PLAN, INTEGRATIONS, SECURITY
├── docker-compose.yml            # postgres(postgis), redis, s3 (SeaweedFS), mailpit, api, worker, beat, web, caddy
├── Makefile                      # make up / test / lint / migrate / seed / openapi
├── .env.example
└── .github/workflows/ci.yml      # lint, typecheck, unit, integration, openapi-diff, e2e
```

## 6. Сквозные механизмы

* **Ошибки:** единый формат RFC 7807 (`application/problem+json`) с полями `type`, `title`, `status`, `detail`, `instance`, `code`, `errors[]`.
* **Пагинация:** курсорная (keyset) для лент объявлений и уведомлений; offset — для админки и небольших списков.
* **Авторизация на уровне объекта:** каждый репозиторий принимает `Actor` (user_id, org_id, роли) и фильтрует по владельцу/организации; тесты изоляции обязательны (ТЗ 23.1).
* **Rate limiting:** Redis token bucket по IP + user_id; отдельные лимиты на auth-эндпоинты.
* **Наблюдаемость:** структурные JSON-логи с `request_id`/`task_id`, Prometheus-метрики (`/metrics` внутри сети), Sentry-совместимый трекинг ошибок (self-hosted GlitchTip — данные остаются в РФ).
* **Демо-режим:** `DEMO_MODE_ENABLED` в конфиге; демо-объявления принадлежат источнику `demo` с `is_demo=true`, проходят тот же конвейер, в UI — постоянная плашка «Демонстрационные данные». При выключении режима — скрываются из выдачи и не триггерят уведомления.
* **Дисклеймер:** компонент-дисклеймер во всех финансовых/аналитических блоках, в Telegram-сообщениях — короткая версия.

## 7. Отклонения от ТЗ, принятые на этапе 1

| ТЗ | Фактически | Почему |
|---|---|---|
| MinIO для локального S3 (16.2) | **SeaweedFS** | MinIO прекратил публикацию Docker-образов; SeaweedFS — S3-совместимое хранилище с открытой лицензией. Код работает через стандартный S3 API (boto3), продакшен — Yandex Object Storage / Selectel. |
| import-linter | собственный тест границ модулей | проще, без зависимостей; проверяет то же правило «только через `public`» |
| `docker-compose.override.yml` | `make infra` + `make backend-dev` / `make frontend-dev` | одна compose-конфигурация вместо двух; hot reload работает нативно |

## 8. Дизайн-система «жидкое стекло»

* Под всеми страницами — фиксированное цветовое поле (`.app-bg`, статичные радиальные градиенты; без анимаций).
* Три уровня стекла (утилиты Tailwind в `globals.css`): `glass-subtle` (плитки внутри карточек), `glass` (карточки, боковая панель), `glass-strong` (верхняя панель, таб-бар, меню, уведомления). Размытие `backdrop-filter` + насыщенность + тонкая светлая кромка.
* Доступность: при отсутствии поддержки `backdrop-filter` и при системной настройке «уменьшить прозрачность» стекло становится непрозрачным.
* Кнопки — «пилюли» (`rounded-full`), основная — залитая с бликом; поля ввода — матовые; на телефоне — парящий таб-бар как в iOS.

## 9. Предпросмотр дизайна (GitHub Pages)

Сборка `PREVIEW_EXPORT=1 NEXT_PUBLIC_PREVIEW=1` даёт статический сайт без сервера: `lib/api/preview.ts` отвечает на запросы API демо-данными в памяти, на каждой странице — плашка «Предпросмотр дизайна — сервер не подключён». В обычной сборке этот код не загружается.
