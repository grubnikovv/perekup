# PEREKUP.RF — Контракты REST API v1 (черновик v0, на согласовании)

Базовый префикс: `/api/v1`. Документация: `/api/v1/docs` (Swagger), `/api/v1/openapi.json`.
Фактические Pydantic-схемы фиксируются в коде перед реализацией каждого frontend-модуля; frontend-типы генерируются из `openapi.json`, CI проверяет обратную совместимость (`oasdiff`).

## Общие правила

* **Аутентификация:** `access_token` (JWT, 15 мин) и `refresh_token` (opaque, 30 дней, ротация с детекцией повторного использования) — в httpOnly `Secure` `SameSite=Lax` cookie. Для мутирующих запросов — заголовок `X-CSRF-Token` (double-submit cookie `csrf_token`).
* **Ошибки:** RFC 7807, `Content-Type: application/problem+json`:
  ```json
  {"type":"https://perekup.rf/errors/quota-exceeded","title":"Квота исчерпана","status":402,
   "code":"quota_exceeded","detail":"Лимит ИИ-анализа фото на тарифе PRO: 50/мес","instance":"/api/v1/photo-analysis",
   "errors":[]}
  ```
  Коды: `400 validation_error`, `401 unauthorized`, `403 forbidden`, `404 not_found`, `409 conflict`, `402 quota_exceeded`, `422 integration_not_configured`, `429 rate_limited`, `503 provider_unavailable`.
* **Пагинация:** курсорная — `?limit=20&cursor=<opaque>` → `{"items":[...],"next_cursor":"...","total_estimate":1234}`; offset — `?page=&page_size=` для админки.
* **Деньги** в JSON — **строки** (`"1250000.00"`), чтобы не терять точность в JS. Проценты — строки (`"0.2200"`).
* **Идемпотентность:** `Idempotency-Key` для платежей, запуска платных проверок и ИИ-анализа.
* **Демо:** каждый объект объявления содержит `is_demo`; ответы поиска — `meta.demo_mode: true/false`.
* **Асинхронные операции** (анализ фото, проверки, синхронизация) возвращают `202 Accepted` + `{"job_id", "status"}`; статус — `GET` по ресурсу или in-app уведомление.

## Эндпоинты

### `/auth`
| Метод | Путь | Назначение |
|---|---|---|
| POST | `/auth/register` | email, пароль, согласия (ПДн, оферта) → письмо подтверждения |
| POST | `/auth/verify-email` | токен из письма |
| POST | `/auth/login` | устанавливает cookies |
| POST | `/auth/refresh` | ротация refresh |
| POST | `/auth/logout` | отзыв сессии |
| POST | `/auth/password/forgot`, `/auth/password/reset` | сброс пароля |
| GET | `/auth/sessions`, DELETE `/auth/sessions/{id}` | управление сессиями |

### `/users`
`GET/PATCH /users/me` · `PATCH /users/me/settings` (тема, тихие часы, TZ) · `POST /users/me/password` · `GET /users/me/consents`, `POST /users/me/consents` · `POST /users/me/telegram/link` (одноразовый deep-link `t.me/<bot>?start=<token>`) · `DELETE /users/me/telegram` · `POST /users/me/export` (202, архив ПДн) · `DELETE /users/me` (удаление аккаунта, 152-ФЗ).

### `/organizations`
`POST /organizations` · `GET /organizations/{id}` · `PATCH` · `GET/POST /organizations/{id}/members` · `PATCH/DELETE /organizations/{id}/members/{user_id}` · `POST /organizations/{id}/invites` · `POST /organizations/invites/accept`.

### `/catalog`
`GET /catalog/makes` · `GET /catalog/makes/{id}/models` · `GET /catalog/models/{id}/generations` · `GET /catalog/generations/{id}/modifications` · `GET /catalog/suggest?q=камри 70` (нормализация + автокомплит) · `GET /catalog/regions` · `GET /catalog/cities?q=&region_id=` · `POST /catalog/normalize` (отладка/админ: сырой текст → идентификаторы).

### `/sources`
`GET /sources` (публичный статус: подключён / не подключён / демо, время последнего обновления).

### `/listings`, `/vehicles`
| Метод | Путь | Назначение |
|---|---|---|
| GET | `/listings/{id}` | карточка: характеристики, фото, продавец, источник, дубли, статус демо |
| GET | `/listings/{id}/price-history` | снимки цены/статуса |
| GET | `/listings/{id}/duplicates` | дубли/возможные дубли на других площадках |
| POST | `/listings` | ручное добавление |
| PATCH | `/listings/{id}` | правка ручных/импортированных объявлений владельцем |
| POST | `/listings/import` | загрузка CSV/XLSX (multipart) → 202 + `import_job_id` |
| GET | `/listings/import/{job_id}` | прогресс, ошибки по строкам |
| GET | `/listings/import/template` | шаблон файла |
| GET | `/vehicles/{id}` | физическое авто, все объявления, история проверок |

### `/search`, `/search-profiles`
* `POST /search` — тело `SearchFilters` (все фильтры ТЗ 3.2, гео: `{mode: "russia"|"regions"|"radius", region_ids, city_id, radius_km}`), `sort` (`score`,`profit`,`roi`,`discount`,`price`,`liquidity`,`published_at`,`price_drop`), курсор. Возвращает карточки списка (ТЗ 13.2). POST, т.к. фильтр сложный; `GET /search?q=<base64>` для шаринга ссылки.
* `POST /search/count` — число результатов для живого счётчика в фильтре.
* `GET/POST /search-profiles` · `GET/PATCH/DELETE /search-profiles/{id}` · `POST /search-profiles/{id}/toggle-monitoring` · `GET /search-profiles/{id}/matches`.

### `/valuations`, `/profit`, `/cost-profiles`, `/scores`
| Метод | Путь | Назначение |
|---|---|---|
| GET | `/valuations/listing/{listing_id}` | диапазон P25/медиана/P75, аналоги, scope, confidence, basis |
| GET | `/valuations/{id}/comparables` | список аналогов с весами и выбросами |
| PUT | `/valuations/listing/{listing_id}/manual` | ручная рыночная цена (холодный старт) |
| POST | `/profit/calculate` | stateless-расчёт: listing_id + cost_profile_id + overrides → 3 сценария, break-even, max buy price |
| POST | `/profit/max-buy-price` | целевая прибыль/ROI → предельная цена (для ползунка; чистая функция, < 50 мс) |
| POST | `/profit/listing/{listing_id}/save` | сохранить индивидуальный расчёт |
| GET/POST | `/cost-profiles` | профили расходов (+ системный только на чтение) |
| GET/PATCH/DELETE | `/cost-profiles/{id}` | |
| GET | `/scores/listing/{listing_id}` | итоговый индекс, 6 компонентов, veto, confidence, причины |
| GET | `/scores/config` | активные веса и потолки (прозрачность, ТЗ 4.3) |

### `/photo-analysis`, `/vehicle-checks`
* `POST /photo-analysis` `{listing_id}` → 202 (или 200 из кэша); `422 integration_not_configured`, если провайдер не подключён; `402`, если квота исчерпана.
* `GET /photo-analysis/listing/{listing_id}` — последний результат.
* `GET /vehicle-checks/providers` — доступные провайдеры/типы проверок и статус подключения.
* `POST /vehicle-checks` `{vehicle_id|listing_id, check_types[]}` → 202.
* `GET /vehicle-checks/vehicle/{vehicle_id}` — история.

### `/auctions`
`GET /auctions` (фильтры: тип торгов, окончание приёма заявок, ЭЦП, НДС, регион) · `GET /auctions/{lot_id}` · `POST /auctions/{lot_id}/max-bid` (калькулятор максимальной ставки) · `GET /auctions/{lot_id}/price-schedule`.

### `/favorites`, `/listing-states`, `/notes`
`GET/POST /favorites`, `DELETE /favorites/{listing_id}` · `PUT /listing-states/{listing_id}` `{state}`, `DELETE` · `GET/POST /notes?listing_id=`, `PATCH/DELETE /notes/{id}`. Параметр `scope=personal|organization` для BUSINESS.

### `/notifications`
`GET /notifications` · `POST /notifications/{id}/read` · `POST /notifications/read-all` · `GET/PUT /notifications/settings` (каналы, триггеры, тихие часы) · `POST /notifications/telegram/webhook` (секрет в заголовке `X-Telegram-Bot-Api-Secret-Token`; обработка `/start <token>`, callback-кнопок «В избранное»/«Скрыть»).

### `/deals`
`GET/POST /deals` · `GET/PATCH/DELETE /deals/{id}` · `POST /deals/from-listing/{listing_id}` · `GET/POST /deals/{id}/expenses`, `PATCH/DELETE /deals/{id}/expenses/{eid}` · `POST /deals/{id}/files` · `GET /deals/stats?from=&to=` (прибыль, ROI, срок, топ моделей, план vs факт).

### `/dashboard`
`GET /dashboard/summary` — агрегаты главной панели (ТЗ 11.2) одним запросом.

### `/subscriptions`
`GET /plans` · `GET /subscriptions/me` · `GET /subscriptions/usage` · `POST /subscriptions/checkout` → URL платёжной формы провайдера · `POST /subscriptions/cancel` · `POST /subscriptions/webhooks/{provider}` (проверка подписи/IP провайдера).

### `/admin` (роль `admin`, все действия — в `audit_logs`)
`/admin/users` (список, блокировка, лимиты) · `/admin/organizations` · `/admin/sources` (статус, расписание, `POST /admin/sources/{id}/sync`, `/pause`, логи `sync_jobs`) · `/admin/catalog` (CRUD, алиасы, очередь «ненормализованных» значений) · `/admin/providers` (ИИ/проверки: статус, стоимость, кэш-хиты) · `/admin/scoring-configs` (версии, активация) · `/admin/monitoring` (очереди, DLQ, retry, задержки, S3) · `/admin/audit-logs`.

### Служебные
`GET /health/live`, `GET /health/ready` (БД, Redis, S3), `/metrics` (только внутренняя сеть).
