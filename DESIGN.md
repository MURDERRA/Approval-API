# Approval Service — Дизайн

## Модель данных

### Сущности
- **`approval_requests`** — заявка на согласование:
  - `id` (PK), `workspace_id`, `source_type` (`publication`, `scenario`, `edit`, `external`), `source_id`, `title`, `description`
  - `status` (`pending` → `approved`/`rejected`/`cancelled`), `created_by`, `resolved_by`, `resolved_at`, `resolution_note`
  - `created_at`, `updated_at`
  - **Индексы**: `workspace_id`, `status`

- **`approval_reviewers`** — список ревьюеров для заявки:
  - `id` (PK), `request_id` (FK), `user_id`
  - **Уникальный индекс**: `(request_id, user_id)`

- **`audit_logs`** — неизменяемый журнал действий:
  - `id` (PK), `workspace_id`, `request_id` (FK), `action`, `actor_user_id`, `details` (JSON), `created_at`
  - **Индексы**: `workspace_id`, `request_id`

- **`idempotency_records`** — идемпотентность POST-запросов:
  - `id` (PK), `workspace_id`, `endpoint`, `key`, `request_hash`, `response_status`, `response_body` (JSON), `created_at`
  - **Уникальный индекс**: `(workspace_id, endpoint, key)`

- **`outbox_events`** — исходящие события для интеграции:
  - `id` (PK), `workspace_id`, `event_type`, `payload` (JSON), `published`, `created_at`
  - **Индексы**: `workspace_id`

---

## Границы сервиса

- **Вход**: HTTP API (`/api/v1/workspaces/{workspace_id}/approval-requests`)
- **Выход**: События в `outbox_events` (для будущей интеграции с шиной сообщений)
- **Внешние сущности**: `workspace`, `user`, `source` (publication/scenario/edit) представлены **только идентификаторами**
- **Изоляция**: Все запросы к БД фильтруются по `workspace_id`

---

## Обработка повторов (Idempotency)

- **Механизм**: Заголовок `Idempotency-Key` для всех POST-запросов
- **Логика**:
  1. Перед обработкой запроса проверяется `idempotency_records` по `(workspace_id, endpoint, key)`
  2. Если запись есть:
     - Если `request_hash` совпадает → возвращается сохранённый ответ
     - Если `request_hash` различается → `409 Conflict`
  3. Иначе:
     - Выполняется бизнес-логика
     - Результат сохраняется в `idempotency_records`
- **Гарантии**: Конкурентные запросы с одинаковым ключом не создадут дубли (уникальный индекс в БД)

---

## События и интеграции

- **Типы событий**:
  - `approval.requested` — заявка создана
  - `approval.approved` — заявка одобрена
  - `approval.rejected` — заявка отклонена
  - `approval.cancelled` — заявка отменена
- **Хранение**: События записываются в `outbox_events` (таблица как брокер)
- **Публикация**: В будущем можно добавить воркер, читающий `outbox_events` и отправляющий события в NATS/Kafka
- **Формат payload**: Только идентификаторы и статусы (без пользовательского текста)

---

## Известные компромиссы

| Решение | Плюсы | Минусы |
|---------|-------|--------|
| **SQLite вместо PostgreSQL** | Простота развёртывания, нет внешних зависимостей | Нет support для конкурентных записей (WAL mode помогает частично) |
| **Idempotency-Key на уровне БД** | Гарантирует идемпотентность даже при рестарте сервиса | Усложняет миграции (нужно учитывать уникальные индексы) |
| **Outbox-паттерн** | Надёжная доставка событий, нет потери при краше | Дополнительная таблица, нужно чистить опубликованные события |
| **Auth-заглушка** | Быстрая разработка, нет зависимости от внешнего auth-сервиса | Не подходит для продакшн (нужно заменить на JWT/OAuth) |
| **Alembic для миграций** | Стандарт для SQLAlchemy, поддержка autogenerate | Требует ручного контроля при сложных миграциях |
| **FastAPI + Pydantic** | Автодокументация, валидация, асинхронность | Дополнительная зависимость (но минимальная) |

---

## Бизнес-правила

1. **Статусы**: `pending` → `approved`/`rejected`/`cancelled` (финальные статусы неизменяемы)
2. **Права**:
   - `approve`/`reject` → только пользователь из `reviewer_user_ids`
   - `cancel` → только автор (`created_by`)
3. **Валидация**:
   - `reviewer_user_ids` не может быть пустым
   - `source_type` должен быть одним из `publication`, `scenario`, `edit`, `external`
   - `reason` обязателен для `reject`/`cancel`
4. **Конфликты**: Повторное `approve`/`reject`/`cancel` на финальном статусе → `409 Conflict`
