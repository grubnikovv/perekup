# PEREKUP.RF — Схема базы данных (черновик v0, на согласовании)

PostgreSQL 16, расширения: `postgis`, `pg_trgm`, `citext`, `btree_gist`.

## 0. Общие соглашения

* PK — `id UUID` (UUIDv7, генерируется приложением: монотонный → хорошая локальность B-tree индексов).
* Временные метки — `TIMESTAMPTZ`, хранение в UTC; `created_at`, `updated_at` (`DEFAULT now()`, обновление в ORM).
* Деньги — `NUMERIC(14,2)`; ставки/доли/ROI — `NUMERIC(7,4)` (0.2200 = 22%); баллы — `NUMERIC(5,2)` c `CHECK (0..100)`.
* Перечисления — `TEXT` + `CHECK (... IN (...))` (проще миграции, чем `CREATE TYPE`).
* Внешние ключи — явные, с `ON DELETE` по смыслу (каскад для принадлежащих записей, `RESTRICT` для справочников, `SET NULL` для истории).
* Мультиарендность: таблицы пользовательских данных имеют `user_id` и nullable `organization_id`; доступ — через object-level проверку в репозиториях.
* Соглашение имён индексов: `ix_<table>__<cols>`, уникальные — `uq_...`, check — `ck_...`.

Ниже: **жирным** — колонки сверх перечня ТЗ (обоснование в конце раздела).

---

## 1. Пользователи, организации, доступ

### users
| Колонка | Тип | Ограничения |
|---|---|---|
| id | uuid | PK |
| email | citext | NOT NULL, UNIQUE |
| password_hash | text | NOT NULL (Argon2id) |
| role | text | `user`, `admin`, `support`; default `user` |
| status | text | `pending_verification`, `active`, `blocked`, `deleted` |
| **full_name** | text | NULL |
| telegram_chat_id | bigint | NULL, UNIQUE |
| allow_ml_training | boolean | NOT NULL DEFAULT false |
| **settings** | jsonb | NOT NULL DEFAULT '{}' (тема, тихие часы, TZ, активный профиль расходов) |
| **email_verified_at** | timestamptz | NULL |
| **deleted_at** | timestamptz | NULL (мягкое удаление → анонимизация по 152-ФЗ) |
| created_at, updated_at | timestamptz | |

### user_sessions (refresh-токены)
`id`, `user_id` FK→users CASCADE, `token_hash` (UNIQUE), `family_id` (детект повторного использования), `user_agent`, `ip_hash`, `expires_at`, `revoked_at`, `created_at`.
Индекс: `(user_id) WHERE revoked_at IS NULL`.

### user_consents
`id`, `user_id` FK, `consent_type` (`pdn_processing`, `terms`, `marketing`, `ml_training`), `document_version`, `granted` bool, `ip_hash`, `created_at`. Журнал только на добавление.

### auth_tokens (одноразовые)
`id`, `user_id`, `purpose` (`email_verify`, `password_reset`, `telegram_link`), `token_hash` UNIQUE, `expires_at`, `used_at`.

### organizations
`id`, `name`, `owner_id` FK→users RESTRICT, `created_at`, `updated_at`.

### organization_members
`id`, `organization_id` FK CASCADE, `user_id` FK CASCADE, `role` (`owner`, `admin`, `member`, `viewer`), `invited_at`, `joined_at`.
`UNIQUE (organization_id, user_id)`.

### organization_invites
`id`, `organization_id`, `email` citext, `role`, `token_hash` UNIQUE, `invited_by`, `expires_at`, `accepted_at`.

---

## 2. Справочники

### catalog_makes / catalog_models / catalog_generations / catalog_modifications
| Таблица | Ключевые колонки |
|---|---|
| catalog_makes | `id`, `name` (UNIQUE), `name_ru`, `slug` UNIQUE, `aliases jsonb` |
| catalog_models | `id`, `make_id` FK, `name`, `slug`, `segment`, `aliases jsonb`; `UNIQUE(make_id, slug)` |
| catalog_generations | `id`, `model_id` FK, `name` («XV70»), `code`, `year_from`, `year_to`, `restyling` bool, `aliases jsonb` |
| **catalog_modifications** | `id`, `generation_id` FK, `body_type`, `engine_type`, `engine_volume_cc` int, `power_hp` int, `transmission`, `drivetrain`, `name` |

### **catalog_aliases** (плоский индекс алиасов для нормализации)
`id`, `entity_type` (`make`,`model`,`generation`), `entity_id`, `alias_normalized` text, `source` (`manual`, `learned`).
Индексы: `UNIQUE(entity_type, alias_normalized, entity_id)`, GIN `gin_trgm_ops` на `alias_normalized` (нечёткий матч «камри 70» → XV70).
> JSONB-поле `aliases` из ТЗ остаётся как источник правды для админки; `catalog_aliases` — материализованный индекс для быстрого поиска.

### regions / cities
* `regions`: `id`, `code` (код субъекта РФ, UNIQUE), `name`, `federal_district`, `timezone`.
* `cities`: `id`, `region_id` FK, `name`, `population`, `lat`, `lon`, **`geo geography(Point,4326)`** (GiST), `aliases jsonb`.
  Индекс trgm на `name`.

---

## 3. Источники, автомобили, объявления

### sources
`id`, `name`, `adapter_key` UNIQUE, `source_type` (`classified_feed`, `auction`, `leasing_stock`, `bank_stock`, `insurance`, `gov_registry`, `import`, `manual`, `demo`), `status` (`active`,`paused`,`error`,`not_configured`), `last_sync_at`, **`last_success_at`**, `sync_interval_sec`, `configuration jsonb` (без секретов — секреты только в env/secret store), **`rate_limit jsonb`**, **`is_demo` bool**, `created_at`, `updated_at`.

### sync_jobs
`id`, `source_id` FK, `status` (`queued`,`running`,`succeeded`,`partially_failed`,`failed`), `started_at`, `finished_at`, `duration_ms`, `received_count`, `created_count`, `updated_count`, `dropped_count`, `error_count`, `errors jsonb` (агрегат причин), `triggered_by` (`schedule`,`admin`,`upload`).
Индекс `(source_id, started_at DESC)`.

### vehicles (физический автомобиль)
| Колонка | Тип | Примечание |
|---|---|---|
| id | uuid | PK |
| make_id / model_id / generation_id / **modification_id** | uuid | FK RESTRICT, generation/modification NULL |
| year | smallint | CHECK 1950..2100 |
| mileage | integer | последний известный, CHECK ≥ 0 |
| engine_type, engine_volume, power_hp, transmission, drivetrain, body_type, steering_wheel | | `engine_volume NUMERIC(4,1)` (литры) |
| **color** | text | |
| vin_hash | text | HMAC-SHA256(VIN, pepper); `UNIQUE WHERE vin_hash IS NOT NULL` |
| frame_hash | text | `UNIQUE WHERE frame_hash IS NOT NULL` |
| **vin_encrypted / frame_encrypted** | bytea | AES-GCM, ключ из секрет-хранилища — нужен для запросов к провайдерам проверок и отображения (см. вопрос Q9) |
| **vin_masked** | text | `XTA21****1234` для списков |
| created_at, updated_at | | |

Индекс: `(model_id, generation_id, year)`.

### listings
| Колонка | Тип | Примечание |
|---|---|---|
| id | uuid | PK |
| vehicle_id | uuid | FK SET NULL (NULL до дедупликации) |
| source_id | uuid | FK RESTRICT |
| external_id | text | `UNIQUE(source_id, external_id)` |
| source_url | text | |
| is_demo | boolean | NOT NULL DEFAULT false |
| price | numeric(14,2) | CHECK > 0 |
| **currency** | char(3) | default `RUB` |
| vat_included | boolean | NULL = неизвестно |
| **raw_title, raw_attributes jsonb** | | сырые данные адаптера для перенормализации |
| **make_id, model_id, generation_id, year, mileage, ...** | | атрибуты объявления (могут отличаться между площадками для одного Vehicle) |
| region_id, city_id | uuid | FK |
| lat, lon | numeric(9,6) | + **`geo geography(Point,4326)`** (координаты объявления, иначе — центр города) |
| description | text | |
| seller_type | text | `owner`, `probable_reseller`, `dealer`, `legal_entity`, `leasing`, `auction`, `unknown` |
| seller_fingerprint | text | HMAC телефона/ID продавца, **телефон в открытом виде не хранится** |
| seller_score | numeric(5,2) | вероятность «собственник», 0..100 |
| condition_status | text | `no_damage`, `cosmetic`, `accident`, `needs_repair`, `unknown` |
| **docs_status jsonb** | | ПТС/ЭПТС, растаможка, кол-во владельцев |
| **duplicate_status** | text | `unique`, `confirmed_duplicate`, `possible_duplicate` |
| **photos_hash** | text | хэш упорядоченного набора image_hash |
| published_at, last_seen_at | timestamptz | |
| **removed_at** | timestamptz | снятие с публикации (для ликвидности) |
| status | text | `active`, `removed`, `sold`, `archived` |
| **content_hash** | text | быстрая проверка «изменилось ли» при синхронизации |
| created_at, updated_at | | |

Индексы: `(vehicle_id)`, `(source_id, status)`, `(seller_fingerprint)`, GiST `(geo)`, `(model_id, year) WHERE status='active'`.

### listing_snapshots
`id`, `listing_id` FK CASCADE, `price`, `mileage`, `description_hash`, `photos_hash`, **`status`**, `snapshot_at`. Пишется **только при изменении** (`content_hash`).
Индекс `(listing_id, snapshot_at DESC)`. Партиционирование по `snapshot_at` (месяц) — с этапа 6, при росте.

### **listing_duplicate_candidates**
`id`, `listing_id`, `candidate_listing_id`, `similarity` numeric(5,4), `signals jsonb`, `resolution` (`pending`,`merged`,`rejected`). `UNIQUE(listing_id, candidate_listing_id)`.

### images
`id`, `listing_id` FK CASCADE, `storage_key` (NULL, если храним только ссылку), `source_url`, `image_hash` (sha256), `perceptual_hash` (bigint, pHash 64 бита), `sort_order`, `metadata jsonb` (ракурс, размеры).
Индексы: `(listing_id, sort_order)`, `(perceptual_hash)`, `(image_hash)`.

### auction_lots
`id`, `listing_id` FK CASCADE UNIQUE, `auction_type` (`ascending`, `public_offer`, `tender_open`, `tender_closed`, `direct_sale`), `start_price`, `current_bid`, `bid_step`, `deposit_amount`, **`deposit_terms`**, `organizer_fee` (+ **`organizer_fee_type`**: fixed/percent), `vat_rate` numeric(7,4) NULL, `ecp_required`, `bids_start_at`, `bids_end_at`, `price_schedule jsonb` (`[{from, to, price}]`), `storage_address`, **`pickup_deadline`**, `inspection_available`, `documents_status jsonb`, **`platform_name`, `lot_number`, `encumbrances jsonb`**.
Индекс `(bids_end_at) WHERE bids_end_at > now()` — для напоминаний.

---

## 4. Поиск и аналитика

### **listing_search** (денормализованная проекция для выдачи)
1:1 c активным `listings`: `listing_id` PK, `make_id`, `model_id`, `generation_id`, `year`, `mileage`, `price`, `body_type`, `engine_type`, `engine_volume`, `power_hp`, `transmission`, `drivetrain`, `steering_wheel`, `region_id`, `city_id`, `geo`, `seller_type`, `condition_status`, `has_photos`, `photo_count`, `has_vin`, `is_demo`, `published_at`, `market_median`, `market_discount_pct`, `base_net_profit`, `base_roi`, `max_buy_price`, `score_total`, `score_confidence`, `veto_level` (`none`,`high`,`critical`), `liquidity_score`, `expected_days_to_sell`, `price_drop_amount`, `price_drop_pct`, `checks_status`, `main_image_url`, `updated_at`.

Индексы (подбираются по `EXPLAIN` на 100k–1M строк):
* `(model_id, year, price)`, `(make_id, year)`, `(region_id, published_at DESC)`
* `(score_total DESC, listing_id)`, `(base_net_profit DESC, listing_id)`, `(published_at DESC, listing_id)` — keyset-пагинация
* GiST `(geo)`; BRIN `(published_at)`
* Частичные индексы `WHERE is_demo = false`.

### search_profiles
`id`, `user_id` FK CASCADE, `organization_id` NULL, `name`, `filters jsonb` (валидируется Pydantic-схемой `SearchFilters`, хранит `schema_version`), `monitoring_enabled`, `notify_channels jsonb`, **`triggers jsonb`** (порог индекса, снижение цены сумма/%), **`last_matched_at`**, `created_at`, `updated_at`.

### market_valuations
`id`, `vehicle_id` FK NULL, **`listing_id` FK** (оценка делается для конкретного объявления с его пробегом/регионом), `region_id`, `estimated_min` (P25), `estimated_median`, `estimated_max` (P75), `comparable_count`, `valuation_scope` (`region`,`neighbor_regions`,`federal_district`,`russia`), **`basis`** (`asking_prices`, `transactions`, `manual`), **`bargain_discount_pct`**, `confidence` (`high`,`medium`,`low`,`insufficient`), `is_manual_override`, **`overridden_by`**, **`liquidity jsonb`** (DOM-медиана, активных предложений, оборачиваемость), **`config_version`**, `calculated_at`.
Индекс `(listing_id, calculated_at DESC)`.

### **market_valuation_comparables**
`valuation_id` FK CASCADE, `listing_id`, `price`, `weight` numeric(6,4), `is_outlier` bool. Для прозрачности «на каких аналогах посчитано».

### cost_profiles
`id`, `user_id` NULL (NULL = системный), `organization_id` NULL, `name`, `tax_regime` (`individual_none`, `individual_ndfl`, `usn_income`, `usn_income_expense`, `vat_general`, `vat_margin`, `custom`), **`tax_params jsonb`** (ставки, формула), `default_costs jsonb` (ремонт, логистика, комиссии, регистрация, подготовка, резерв %/фикс), `is_default`, `created_at`, `updated_at`.
`UNIQUE (user_id) WHERE is_default` — один профиль по умолчанию на пользователя.

### profit_calculations
`id`, `listing_id` FK CASCADE, `user_id` NULL, `cost_profile_id` NULL, `scenario` (`conservative`,`base`,`optimistic`), `purchase_price`, `resale_price`, `repair_cost`, `logistics_cost`, `fees_cost`, **`registration_cost`, `prep_cost`**, `tax_cost`, **`vat_cost`**, `additional_costs`, `reserve`, `net_profit`, `roi` numeric(9,4), **`break_even_price`**, `max_buy_price`, **`target_profit`**, **`inputs_hash`**, `calculated_at`.
`UNIQUE (listing_id, COALESCE(user_id, '000…'), COALESCE(cost_profile_id,'000…'), scenario)` — хранится только последняя версия; история не нужна.

### attractiveness_scores
`id`, `listing_id` FK CASCADE, `user_id` NULL, `base_score`, `total_score`, `veto_flags jsonb` (`[{code, level, cap, reason}]`), `component_scores jsonb` (`{P, D, L, C, J, Q}` + причины), `confidence`, `explanation jsonb`, **`stage`** (`preliminary`, `final`), **`config_version`**, `calculated_at`.
`UNIQUE (listing_id, COALESCE(user_id, …))`.

### **scoring_configs**
`version` int PK, `weights jsonb`, `caps jsonb`, `thresholds jsonb`, `valuation_params jsonb`, `is_active` bool (только одна активная — частичный уникальный индекс), `created_by`, `created_at`.

### photo_analyses
`id`, `listing_id` FK, `photos_hash`, `provider`, `model_name`, **`prompt_version`**, `result jsonb` (дефекты по схеме ТЗ 6.3), `estimated_repair_min`, `estimated_repair_max`, `confidence`, `cost_usd` numeric(10,4) + **`cost_rub` numeric(14,2)**, `status` (`queued`,`running`,`done`,`failed`), **`requested_by`, `trigger`** (`user`,`auto`), **`error`**, `created_at`.
`UNIQUE (photos_hash, provider, model_name, prompt_version) WHERE status='done'` — кэш.

### vehicle_checks
`id`, `vehicle_id` FK, `provider`, `check_type` (`restrictions`, `pledge`, `wanted`, `accidents`, `registrations`, `mileage`, `taxi_carsharing`, `insurance`), `result jsonb`, `risk_level` (`none`,`low`,`high`,`critical`), `status` (`clear`,`risk_detected`,`critical_risk`,`failed`,`no_data`,`manual_check_required`), **`report_url`, `reliability`, `requested_by`, `cost_rub`**, `checked_at`.
Индекс `(vehicle_id, check_type, checked_at DESC)`.

---

## 5. Пользовательская работа с объявлениями

* **favorites**: `id`, `user_id`, `organization_id` NULL, `listing_id`, `created_at`; `UNIQUE (user_id, listing_id)`.
* **user_listing_states**: `id`, `user_id`, `organization_id` NULL, `listing_id`, `state` (`hidden`,`interested`,`contacted`,`inspecting`), **`viewed_at`**, `updated_at`; `UNIQUE (user_id, listing_id)`.
* **listing_notes**: `id`, `user_id`, `organization_id` NULL, `listing_id`, `content`, `created_at`, `updated_at`.
* **notifications**: `id`, `user_id`, `listing_id` NULL, `channel` (`in_app`,`telegram`,`email`), `event_key`, `type`, `payload jsonb`, `status` (`pending`,`deferred_quiet_hours`,`sent`,`failed`,`read`), **`attempts`, `error`, `read_at`**, `created_at`, `sent_at`.
  **`UNIQUE (user_id, channel, event_key)`** — идемпотентность на уровне БД. `event_key` = например `price_drop:{listing_id}:{snapshot_id}`.

## 6. Сделки

* **deals**: поля ТЗ + `status` CHECK (`in_progress`,`for_sale`,`sold`,`cancelled`), **`planned_profit_calc_id`** (FK на расчёт для «план vs факт»), **`make_id/model_id/year`** (для ручного ввода без vehicle). `actual_profit`, `actual_roi`, `holding_days` — вычисляются сервисом при изменении (и проверяются тестами), не триггерами БД.
* **deal_expenses**: `id`, `deal_id` CASCADE, `category` (`repair`,`parts`,`delivery`,`cleaning`,`fees`,`registration`,`taxes`,`other`), `amount` CHECK ≥ 0, `description`, `incurred_at`.
* **deal_files**: `id`, `deal_id`, `kind` (`photo_before`,`photo_after`,`receipt`,`document`), `storage_key`, `mime`, `size`, `created_at`.

## 7. SaaS и сервисные таблицы

* **plans**: `id`, `code` UNIQUE (`START`,`PRO`,`BUSINESS`), `name`, `price_month`, `price_year`, `limits jsonb` (`search_profiles`, `poll_interval_min`, `photo_ai_per_month`, `checks_per_month`, `seats`, `auto_deep_analysis`), `features jsonb`, `is_active`.
* **subscriptions**: `id`, `user_id` NULL / `organization_id` NULL (CHECK ровно одно), `plan_id`, `status` (`trial`,`active`,`past_due`,`cancelled`,`expired`), `current_period_start/end`, `provider`, `provider_subscription_id`, `is_test_mode`.
* **payments**: `id`, `subscription_id`, `amount`, `status`, `provider`, `provider_payment_id` UNIQUE, `receipt jsonb` (54-ФЗ), `is_test_mode`, `created_at`. **Данные карт не хранятся.**
* **usage_events**: `id`, `user_id`, `organization_id` NULL, `kind` (`photo_ai`,`vehicle_check`,`search_profile`,…), `quantity`, `status` (`reserved`,`committed`,`released`), `cost_rub`, `ref_id`, `idempotency_key` UNIQUE, `created_at`. Индекс `(user_id, kind, created_at)`.
* **audit_logs**: `id`, `actor_id`, `action`, `entity_type`, `entity_id`, `before jsonb`, `after jsonb`, `ip_hash`, `created_at`. Только INSERT (права роли БД приложения на UPDATE/DELETE отозваны).

## 8. Обоснование дополнительных сущностей

| Добавлено | Зачем |
|---|---|
| `user_sessions`, `auth_tokens`, `user_consents` | refresh-ротация (ТЗ 18), верификация email, согласия 152-ФЗ (ТЗ 19) |
| `catalog_modifications`, `catalog_aliases` | ТЗ 2.4 требует модификации; быстрый нечёткий матч алиасов |
| `listing_search` | производительность поиска (ТЗ 20) |
| `listing_duplicate_candidates` | «возможный дубль» без принудительного слияния (ТЗ 16.4) |
| `market_valuation_comparables`, `scoring_configs` | прозрачность и воспроизводимость (ТЗ 4.3, 5.3) |
| `deal_files`, `payments` | ТЗ 12, 15.2 |
| `vin_encrypted` | VIN нужен в открытом виде для запроса к провайдеру проверок; хэш — для матчинга |
