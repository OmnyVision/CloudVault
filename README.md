# CloudVault

Self-hosted менеджер секретов на Python (FastAPI + SQLAlchemy + PostgreSQL).

## Возможности

- **Async API** — полностью асинхронный код на FastAPI + SQLAlchemy 2.0 async
- **Seal/Unseal** — мастер-ключ хранится только в памяти; сервис стартует запломбированным
- **JWT-аутентификация** — userpass (bcrypt) + AppRole + root-токен
- **Шифрование секретов** — Fernet (AES-128) на мастер-ключе из памяти
- **KV v2 версионирование** — каждое обновление создаёт новую версию; мягкое удаление и восстановление
- **Именованные RBAC-политики** — wildcard-пути через `fnmatch` с правами `read/write/delete/list`
- **Аудит** — все действия записываются с кодами статусов
- **CLI** — консольный клиент `cloudvault`
- **Alembic-миграции** — поддержка асинхронных миграций
- **Docker Compose** — локальный запуск одной командой (postgres + backend)

## Быстрый старт

### 1. Переменные окружения

Создайте `.env` в корне проекта:

```bash
APP_PG_DSN="postgresql+asyncpg://cloud_voult:mXEXD@localhost:5435/cloud_voult"
APP_SECRET_KEY="your-secret-key-here-change-in-production"
# APP_INIT_TOKEN="change-me"  # опционально: защищает /sys/init
```

### 2. База данных

Запустите PostgreSQL через Docker Compose:

```bash
docker compose up -d postgres
```

Примените миграции:

```bash
uv run alembic upgrade head
```

### 3. Запуск приложения

```bash
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Инициализация и распломбирование

Сервис стартует запломбированным. Инициализируйте его — мастер-ключ и root-токен
возвращаются **один раз** (сохраните их):

```bash
curl -X POST http://localhost:8000/sys/init
# -> {"keys": ["<master-key>"], "root_token": "<root-token>"}
```

После инициализации сервис распломбирован. После перезапуска распломбируйте его
мастер-ключом заново:

```bash
curl -X POST http://localhost:8000/sys/unseal \
  -H "Content-Type: application/json" \
  -d '{"key": "<master-key>"}'
```

### 5. Работа с API

**Проверка здоровья**

```bash
curl http://localhost:8000/sys/health
```

**Вход**

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"strong_password"}'
```

> Пользователи создаются только администратором через `cloudvault user create`
> (или `POST /sys/users`).

**Создание политики (root-токен)**

```bash
curl -X POST http://localhost:8000/sys/policies \
  -H "Authorization: Bearer <root-token>" \
  -H "Content-Type: application/json" \
  -d '{"name":"read-app1","rules":[{"path":"secret/data/app1/*","capabilities":["read","list"]}]}'
```

**Запись / чтение секрета**

```bash
curl -X POST "http://localhost:8000/secret/data/myapp/db" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"data":{"username":"db_user","password":"secret123"}}'

curl -X GET "http://localhost:8000/secret/data/myapp/db" \
  -H "Authorization: Bearer <token>"
```

**Список ключей**

```bash
curl -X GET "http://localhost:8000/secret/metadata/myapp" \
  -H "Authorization: Bearer <token>"
```

**Удаление / восстановление**

```bash
curl -X DELETE "http://localhost:8000/secret/data/myapp/db" \
  -H "Authorization: Bearer <token>"

curl -X POST "http://localhost:8000/secret/undelete/myapp/db" \
  -H "Authorization: Bearer <token>"
```

## Архитектура

```
app/
├── business_logic/       # Бизнес-логика (сервисы)
│   ├── seal.py           # Seal/Unseal + мастер-ключ в памяти
│   ├── encryption.py     # Шифрование Fernet
│   ├── auth.py           # userpass + AppRole + JWT
│   ├── approle.py        # Управление AppRole
│   ├── secrets.py        # KV v2 движок секретов
│   ├── policies.py       # RBAC-политики
│   ├── audit.py          # Аудит
│   └── services/         # UsersService
├── repositories/         # Слой доступа к данным
│   ├── database.py       # Async SQLAlchemy client
│   ├── users.py          # UsersRepository
│   ├── app_roles.py      # AppRoleRepository
│   ├── policies.py       # PolicyRepository
│   ├── secrets.py        # SecretRepository
│   ├── audit.py          # AuditRepository
│   ├── system_state.py   # SystemStateRepository
│   └── entities/
│       ├── base.py       # Base + naming convention
│       └── tables.py     # Модели: User, AppRole, Policy, Secret, SecretVersion, AuditLog, SystemState
├── entrypoints/
│   ├── rest/             # REST API
│   │   ├── app.py        # FastAPI factory
│   │   ├── dependencies.py  # DI: get_db, get_current_identity, require_admin
│   │   ├── middleware/
│   │   │   ├── seal.py   # Блокировка запросов в запломбированном состоянии
│   │   │   └── logging.py
│   │   └── routes/v1/
│   │       ├── schemas.py
│   │       ├── sys_router.py
│   │       ├── auth_router.py
│   │       ├── secrets_router.py
│   │       ├── policies_router.py
│   │       ├── approle_router.py
│   │       ├── users_router.py
│   │       └── audit_router.py
├── cli/                  # CLI-клиент
│   ├── main.py           # команды (typer)
│   ├── client.py         # HTTP-клиент
│   └── config.py         # хранение токена/адреса
├── models/
│   ├── identity.py       # Identity dataclass
│   └── response/         # Модели ответов
├── config/
│   ├── schemas.py        # Pydantic settings
│   └── config.py         # Экземпляры конфигурации
└── main.py               # Точка входа
```

## Тестирование

Запуск тестов:

```bash
uv run pytest tests/ -v
```

## CLI

Консольный клиент `cloudvault` — основной интерфейс управления. Полный справочник —
`docs/CLIScenariosCloudVoult.md`.

```bash
uv run cloudvault --help
uv run cloudvault --addr http://localhost:8000 status
```

## Docker Compose

Запуск всего стека (PostgreSQL + backend):

```bash
docker compose up -d
```

- Backend (FastAPI) доступен на `http://localhost:8000`.
- Миграции применяются автоматически при старте backend.

Dockerfile находится в `Docker/Dockerfile.backend`.

## Примечания по безопасности

- Сохраните мастер-ключ и root-токен из `/sys/init` — они показываются только один раз
- В production смените `APP_SECRET_KEY`
- В production используйте HTTPS
- Конфигурация Docker Compose по умолчанию предназначена только для локальной разработки
- Значения секретов никогда не записываются в журнал аудита

## Лицензия

MIT
