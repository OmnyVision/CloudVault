# CloudVault CLI — Сценарии использования и план реализации

> Документ описывает CLI-клиент `cloudvault` (аналог `vault` CLI от HashiCorp):
> сценарии работы из командной строки, а также **что необходимо добавить и куда**.

---

## 1. Цель

Предоставить удобный интерфейс командной строки для управления CloudVault, чтобы
не писать `curl` вручную. CLI оборачивает существующий REST API и управляет
локальным хранением токенов/ключей.

---

## 2. Обзор команд

| Команда | HTTP-запрос | Описание |
| :--- | :--- | :--- |
| `cloudvault init` | `POST /sys/init` | Инициализация, сохранение мастер-ключа и root-токена |
| `cloudvault unseal` | `POST /sys/unseal` | Распломбирование |
| `cloudvault seal` | `POST /sys/seal` | Пломбирование |
| `cloudvault status` | `GET /sys/health` | Статус (sealed/initialized) |
| `cloudvault register` | `POST /auth/register` | Регистрация пользователя |
| `cloudvault login` | `POST /auth/login` | Вход (userpass), сохранение токена |
| `cloudvault approle login` | `POST /auth/approle/login` | Вход приложения (AppRole) |
| `cloudvault policy create/list/get/delete` | `/sys/policies` | Управление политиками |
| `cloudvault approle create/list/delete` | `/sys/approle` | Управление AppRole |
| `cloudvault user create/list/get/update/delete` | `/sys/users` | Управление пользователями |
| `cloudvault secret write/read/list/delete/undelete` | `/secret/data`, `/secret/metadata`, `/secret/undelete` | Работа с секретами (KV v2) |

---

## 3. Сценарии использования

### 3.1 Инициализация и распломбирование

```bash
# Инициализация: возвращает мастер-ключ и root-токен, сохраняет их локально
cloudvault init
# -> Master key: <...>
# -> Root token: <...>
# -> Saved to ~/.cloudvault/config.json

# Статус
cloudvault status
# -> sealed: false, initialized: true

# Пломбирование
cloudvault seal

# Распломбирование (ключ берётся из локального конфига или флагом --key)
cloudvault unseal
```

### 3.2 Аутентификация

```bash
# Регистрация
cloudvault register --username alice --password alice123

# Вход (токен сохраняется в ~/.cloudvault/token)
cloudvault login --username alice --password alice123

# Вход приложения
cloudvault approle login --role-id <ROLE_ID> --secret-id <SECRET_ID>
```

### 3.3 Управление политиками (root/admin)

```bash
cloudvault policy create --name app1-admin \
  --rule 'secret/data/app1/*:read,write,delete' \
  --rule 'secret/metadata/app1*:list'

cloudvault policy list
cloudvault policy get app1-admin
cloudvault policy delete app1-admin
```

### 3.4 Управление пользователями (root/admin)

```bash
cloudvault user create --username bob --password bob123 --admin
cloudvault user list
cloudvault user get bob
cloudvault user update bob --policies app1-admin
cloudvault user delete bob
```

### 3.5 Управление AppRole (root/admin)

```bash
cloudvault approle create --name backend-api --ttl 1800 --policies app1-admin
# -> role_id: <...>, secret_id: <...> (secret_id показывается один раз)

cloudvault approle list
cloudvault approle delete backend-api
```

### 3.6 Работа с секретами (KV v2)

```bash
# Запись
cloudvault secret write app1/db '{"username":"db_user","password":"secret123"}'

# Чтение (последняя версия)
cloudvault secret read app1/db

# Чтение конкретной версии
cloudvault secret read app1/db --version 1

# Список ключей
cloudvault secret list app1

# Мягкое удаление
cloudvault secret delete app1/db

# Восстановление
cloudvault secret undelete app1/db
```

---

## 4. Что необходимо добавить

### 4.1 CLI-пакет (`app/cli/`)

- `main.py` — точка входа, приложение `typer` (или `click`), регистрация подкоманд.
- `client.py` — тонкая обёртка над REST API (httpx), формирует `Authorization: Bearer <token>`.
- `config.py` — чтение/запись локального конфига и токенов.
- `commands/` — по одному модулю на группу команд (`sys`, `auth`, `policies`, `approle`, `users`, `secrets`).

### 4.2 HTTP-клиент

- Библиотека `httpx` (уже используется в dev-зависимостях; перенести в основные).
- Базовый URL из `CLOUDVAULT_ADDR` (по умолчанию `http://localhost:8000`).
- Единая обработка ошибок (401/403/404/503 → понятные сообщения).

### 4.3 Хранилище конфигурации и токенов

- Файл `~/.cloudvault/config.json`:
  - `addr` — адрес сервера;
  - `master_key` — мастер-ключ (для `unseal`);
  - `root_token` — root-токен;
  - `token` — текущий JWT (после `login`/`approle login`).
- Переменные окружения как альтернатива: `CLOUDVAULT_ADDR`, `CLOUDVAULT_TOKEN`.

### 4.4 Точка входа

- В `pyproject.toml` добавить:
  ```toml
  [project.scripts]
  cloudvault = "app.cli.main:app"
  ```
- Зависимости: `typer` (или `click`), `httpx` (в основные).

---

## 5. Куда (структура проекта)

```
CloudVoult/
├── app/
│   ├── cli/                      # ← НОВОЕ: CLI-клиент
│   │   ├── __init__.py
│   │   ├── main.py               # typer-приложение, точка входа
│   │   ├── client.py             # HTTP-клиент (httpx)
│   │   ├── config.py             # ~/.cloudvault/config.json
│   │   └── commands/
│   │       ├── __init__.py
│   │       ├── sys.py            # init/unseal/seal/status
│   │       ├── auth.py           # register/login/approle login
│   │       ├── policies.py
│   │       ├── approle.py
│   │       ├── users.py
│   │       └── secrets.py
│   ├── business_logic/           # (существующее, не трогаем)
│   ├── entrypoints/rest/         # (существующее, не трогаем)
│   └── ...
├── docs/
│   ├── ComandCloudVoult.md       # curl-команды (ручное тестирование)
│   └── CLIScenariosCloudVoult.md # этот документ
├── pyproject.toml                # + typer/httpx, + [project.scripts]
└── ...
```

---

## 6. Технические детали

- **Фреймворк**: `typer` (типизированный, на базе `click`, хорошо сочетается с Pydantic/FastAPI).
- **HTTP**: `httpx` (синхронный клиент для CLI).
- **Аутентификация**: все токены (root и JWT) передаются в `Authorization: Bearer <token>`.
- **Приоритет токена**: флаг `--token` > `CLOUDVAULT_TOKEN` > `~/.cloudvault/config.json`.
- **Вывод**: JSON по умолчанию (`--format json|table`), человекочитаемые сообщения об ошибках.
- **Безопасность**: `master_key`/`root_token` хранятся локально с правами `0600`; предупреждение при первом сохранении.

---

## 7. Порядок реализации (предложение)

1. `app/cli/config.py` — хранилище конфига/токенов.
2. `app/cli/client.py` — HTTP-клиент.
3. `app/cli/commands/sys.py` — `init/unseal/seal/status`.
4. `app/cli/commands/auth.py` — `register/login/approle login`.
5. `app/cli/commands/secrets.py` — `secret write/read/list/delete/undelete`.
6. `app/cli/commands/policies.py`, `approle.py`, `users.py` — admin-команды.
7. `app/cli/main.py` + `[project.scripts]` в `pyproject.toml`.
