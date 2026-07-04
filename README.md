# Approval Service

Backend-сервис согласования контента перед публикацией. Принимает заявки на согласование от внешних сервисов (публикации, сценарии, черновики), позволяет согласующим одобрить/отклонить заявку, а автору — отменить её, и фиксирует итоговое решение вместе с журналом изменений.

Внешние сущности (publication/scenario/edit, пользователи, workspace) представлены только идентификаторами, сами сервисы не реализуются.

---

## Содержание

- [Стек](#стек)
- [Архитектура](#архитектура)
- [Модель данных](#модель-данных)
- [Бизнес-правила](#бизнес-правила)
- [Безопасность и логи](#безопасность-и-логи)
- [Auth-заглушка](#auth-заглушка)
- [HTTP API](#http-api)
- [Запуск локально](#запуск-локально)
- [Запуск в Docker](#запуск-в-docker)
- [Тесты](#тесты)
- [Новая миграция](#новая-миграция)
- [Переменные окружения](#переменные-окружения)
- [Документация по дизайну](#документация-по-дизайну)

---

## Стек

- **Язык**: Python 3.12+
- **Фреймворк**: FastAPI
- **ORM**: SQLAlchemy 2.0
- **База данных**: SQLite (docker-compose и локальный запуск)
- **Миграции**: Alembic
- **Тесты**: pytest + FastAPI TestClient
- **Логирование**: JSON (`python-json-logger`), конфигурация в YAML
- **Rate Limiting**: `slowapi` (100 запросов/минута)

---

## Архитектура

```
app/
├── main.py          # Точка входа FastAPI, обработчики ошибок, настройка Swagger
├── config.py        # Загрузка config.yaml (+ переопределение переменными окружения)
├── logger.py        # JSON-логгер
├── database.py      # Engine/session SQLAlchemy
├── models.py        # ORM-модели (заявки, ревьюеры, аудит, идемпотентность, outbox)
├── schemas.py       # Pydantic-схемы запросов/ответов (camelCase на границе API)
├── serializers.py   # ORM → Pydantic
├── auth.py          # Auth-заглушка (чтение заголовков)
├── idempotency.py   # Обработка Idempotency-Key
├── events.py        # Запись доменных событий в outbox
├── exceptions.py    # Доменные исключения → HTTP-статусы
├── interfaces.py    # Protocol-интерфейсы для repository/service (для тестов)
├── routers/         # HTTP-эндпоинты
└── services/        # Бизнес-логика

migrations/         # Alembic
tests/              # pytest (unit + integration)
```

---

## Модель данных

Подробное описание см. в [DESIGN.md#модель-данных](DESIGN.md#модель-данных).

Кратко:
- `approval_requests` — заявка (статус, автор, ревьюеры, source)
- `approval_reviewers` — список ревьюеров для заявки
- `audit_logs` — неизменяемый журнал действий
- `idempotency_records` — идемпотентность POST-запросов
- `outbox_events` — исходящие события для интеграции

---

## Бизнес-правила

Подробнее см. [DESIGN.md#бизнес-правила](DESIGN.md#бизнес-правила).

Кратко:
- Заявка переходит: `pending` → `approved`/`rejected`/`cancelled` (финальные статусы неизменяемы)
- `approve`/`reject` — только пользователь из `reviewer_user_ids` (иначе `403`)
- `cancel` — только автор (`created_by`) (иначе `403`)
- Повторное действие на финальном статусе → `409 Conflict`
- Изоляция workspace: проверка заголовка + фильтрация в БД

---

## Безопасность и логи

Подробнее см. [DESIGN.md#известные-компромиссы](DESIGN.md#известные-компромиссы).

Кратко:
- В ответах, логах и событиях **не попадают** токены, секреты, email, storage keys
- В `audit_log` и `outbox_events` пишутся только идентификаторы/статусы (не текст комментариев)
- `sourceId` и `reviewerUserIds` — непрозрачные идентификаторы

---

## Auth-заглушка

Для локального запуска аутентификация — через заголовки запроса:

| Заголовок       | Назначение                                      | Пример                          |
|-----------------|-------------------------------------------------|---------------------------------|
| `X-Workspace-Id` | workspace, от имени которого выполняется запрос | `ws_1`                          |
| `X-User-Id`     | пользователь, выполняющий запрос               | `usr_1`                         |
| `X-Actions`     | список разрешённых действий через запятую       | `approval:read,approval:create` |

**Действия**:
- `approval:read` — чтение заявок
- `approval:create` — создание заявок
- `approval:decide` — одобрение/отклонение
- `approval:cancel` — отмена заявок

**Правила**:
- `X-Workspace-Id` должен совпадать с `{workspace_id}` в пути (иначе `403`)
- Отсутствие заголовков → `401`
- Отсутствие действия в `X-Actions` → `403`

---

## HTTP API

Базовый URL: `http://localhost:8000`

### Эндпоинты

```
GET /health                     # Проверка здоровья сервиса
GET /ready                      # Проверка готовности (БД)

POST /api/v1/workspaces/{workspace_id}/approval-requests      # Создать заявку
GET  /api/v1/workspaces/{workspace_id}/approval-requests      # Список заявок
GET  /api/v1/workspaces/{workspace_id}/approval-requests/{id} # Получение заявки

POST /api/v1/workspaces/{workspace_id}/approval-requests/{id}/approve  # Одобрить
POST /api/v1/workspaces/{workspace_id}/approval-requests/{id}/reject   # Отклонить
POST /api/v1/workspaces/{workspace_id}/approval-requests/{id}/cancel   # Отменить
```

### Параметры запросов

- **Список заявок**: `?status=pending|approved|rejected|cancelled`, `?limit=20`, `?offset=0`
- **Создание заявки**:
  ```json
  {
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_1", "usr_2"]
  }
  ```
- **Approve**: `{"comment": "Approved"}` (необязательно)
- **Reject**: `{"reason": "Brand tone is wrong"}` (обязательно)
- **Cancel**: `{"reason": "Draft was removed"}` (обязательно)

### Заголовки

- `Idempotency-Key` — для идемпотентности POST-запросов (обязателен для `create`, `approve`, `reject`, `cancel`)
- `X-Workspace-Id`, `X-User-Id`, `X-Actions` — см. [Auth-заглушка](#auth-заглушка)

---

## Запуск локально

### 1. Установка зависимостей

Требуется Python 3.12+. Рекомендуется использовать `venv`:

```bash
python3 -m venv .venv
source .venv/bin/activate  # Linux/macOS
# или
.\venv\Scripts\activate   # Windows

pip install -r requirements.txt
```

### 2. Применение миграций

По умолчанию используется SQLite (`./data/approval_service.db`). Путь можно задать в `config.yaml` или через переменную окружения `DATABASE_URL`:

```bash
alembic upgrade head
```

### 3. Запуск сервиса

```bash
uvicorn app.main:app --reload --port 8000
```

Сервис будет доступен по адресу: [http://localhost:8000/docs](http://localhost:8000/docs)

### 4. Проверка работы

```bash
# Проверка здоровья
curl http://127.0.0.1:8000/health

# Создание заявки
curl -X POST http://127.0.0.1:8000/api/v1/workspaces/ws_1/approval-requests \
  -H 'Content-Type: application/json' \
  -H 'X-Workspace-Id: ws_1' \
  -H 'X-User-Id: usr_owner' \
  -H 'X-Actions: approval:read,approval:create,approval:decide,approval:cancel' \
  -H 'Idempotency-Key: demo-1' \
  -d '{"sourceType":"publication","sourceId":"pub_123","title":"Instagram reel draft","description":"Needs final approval","reviewerUserIds":["usr_1","usr_2"]}'
```

---

## Запуск в Docker

```bash
docker compose up --build
```

- Поднимет сервис на `http://localhost:8000` с **SQLite**
- Миграции применяются автоматически при старте контейнера (`alembic upgrade head` в `CMD`)
- Данные БД хранятся в Docker Volume (`approval_service_data`)

### Просмотр логов

```bash
docker logs -f approval-api-api-1
```

### Остановка

```bash
docker compose down
```

---

## Тесты

```bash
source .venv/bin/activate
pytest -q
```

- Тесты используют **отдельную временную SQLite-базу** для каждого теста (фикстура в `tests/conftest.py`)
- Не требуют поднятого сервера или внешней БД
- Покрытие:
  - Создание заявки и валидация
  - Чтение одной/списка заявок с фильтром по статусу
  - Изоляция workspace
  - `approve`/`reject` только ревьюером
  - `cancel` только автором
  - Запрет перехода из финального состояния
  - Идемпотентность `create`/`decision`

---

## Новая миграция

1. Измените модели в `app/models.py`
2. Сгенерируйте миграцию:
   ```bash
   alembic revision --autogenerate -m "описание изменения"
   ```
3. Примените миграцию:
   ```bash
   alembic upgrade head
   ```

---

## Переменные окружения

| Переменная      | Назначение                                      | По умолчанию                          |
|-----------------|-------------------------------------------------|---------------------------------------|
| `DATABASE_URL`  | Строка подключения к БД                          | `sqlite:///./data/approval_service.db` |
| `CONFIG_PATH`   | Путь к альтернативному `config.yaml`             | `-`                                   |
| `LOG_LEVEL`     | Уровень логирования                              | `INFO`                                |
| `LOG_FILE`      | Путь к файлу логов (дополнительно к stdout)      | `-`                                   |

---

## Документация по дизайну

Подробное описание архитектурных решений, модели данных, обработки повторов и компромиссов см. в [DESIGN.md](DESIGN.md).
