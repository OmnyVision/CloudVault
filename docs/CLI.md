# Консольный клиент CloudVault

[Документация](README.md) · [REST API](API.md) · [Проверка работы](Verification.md)

Клиент `cloudvault` работает с локальным или удалённым API. Ниже приведены независимые примеры для тестового стенда. Для пошаговой проверки используйте [сценарий работы с версиями](Verification.md).

## 1. Установка и запуск

Из корня репозитория установите зависимости и активируйте окружение в текущей оболочке.

```bash
uv sync --locked --python 3.14
source .venv/bin/activate
cloudvault --help
```

Без активации запускайте команды через `uv run --locked cloudvault`. Используйте отдельную тестовую учётную запись ОС. Команды `init` и `login` меняют локально сохранённый токен. Не передавайте рабочие секреты в аргументах командной строки.

### Адрес сервера и токен

Клиент выбирает адрес и токен в порядке убывания приоритета.

1. Глобальные флаги `--addr` и `--token`.
2. Переменные окружения `CLOUDVAULT_ADDR` и `CLOUDVAULT_TOKEN`.
3. Локальный конфиг `~/.cloudvault/config.json` (создаётся командами `init`/`login`).

```bash
export CLOUDVAULT_ADDR="http://localhost:8000"
```

### Работа с Docker Compose

Если стек поднят через `docker compose up -d`, backend доступен на хосте на порту `8000`.
CLI (запускаемый на хосте) направляется на `http://localhost:8000`:

```bash
export CLOUDVAULT_ADDR="http://localhost:8000"
cloudvault status
```

---

## 2. Глобальные опции

| Опция | Описание |
| :--- | :--- |
| `--addr <url>` | Адрес сервера CloudVault (по умолчанию `http://localhost:8000`). |
| `--token <token>` | Токен (root или JWT) для запросов. |
| `--help` | Показать справку. |

Пример:

```bash
cloudvault --addr http://localhost:8000 --token "$ROOT_TOKEN" secret list
```

---

## 3. Команды верхнего уровня

### `status`

Показать, инициализировано ли хранилище и закрыто ли оно.

```bash
cloudvault status
```

### `init`

Создать хранилище. Клиент выводит мастер-ключ и root-токен **один раз** и сохраняет токен в `~/.cloudvault/config.json`. Экспортируйте `APP_INIT_TOKEN` по инструкции в README. Клиент также поддерживает `--init-token`. Права на каталог — 0700, на файл — 0600. При ошибке API клиент возвращает код 1 и не печатает тело ответа.

```bash
cloudvault init
```

### `unseal <KEY>`

Открыть хранилище. Переменная `MASTER_KEY` должна содержать сохранённый мастер-ключ.

```bash
cloudvault unseal "$MASTER_KEY"
```

### `seal`

Закрыть хранилище. Нужны права администратора.

```bash
cloudvault seal
```

### `login`

Войти и сохранить токен локально.

```bash
# по логину/паролю
cloudvault login --username alice --password alice123

# по готовому токену (root или JWT)
cloudvault login --token "$CLOUDVAULT_TOKEN"
```

### `logout`

Удалить локальный токен. Значение `CLOUDVAULT_TOKEN` в окружении и уже выданные JWT остаются действующими.

```bash
cloudvault logout
```

### `audit`

Показать журнал аудита (только admin/root).

```bash
cloudvault audit --limit 50
```

### `help`

Показать справку по всем командам.

```bash
cloudvault help
```

---

## 4. Секреты (`cloudvault secret ...`)

### `list [PREFIX]`

Список секретов (со статусом active/deleted).

```bash
cloudvault secret list
cloudvault secret list app1/
```

### `write PATH DATA`

Создать или обновить секрет (создаёт новую версию). `DATA` — JSON-объект.

```bash
cloudvault secret write app1/db '{"username":"db_user","password":"secret123"}'
```

### `read PATH [--version N]`

Прочитать секрет (последнюю или конкретную версию).

```bash
cloudvault secret read app1/db
cloudvault secret read app1/db --version 1
```

### `versions PATH`

Список версий секрета.

```bash
cloudvault secret versions app1/db
```

### `delete PATH`

Мягко удалить секрет.

```bash
cloudvault secret delete app1/db
```

### `undelete PATH [--version N]`

Восстановить секрет (или конкретную версию).

```bash
cloudvault secret undelete app1/db
cloudvault secret undelete app1/db --version 1
```

---

## 5. Политики (`cloudvault policy ...`)

> Только admin/root.

### `list`

```bash
cloudvault policy list
```

### `create NAME --rule ...`

Создать политику. Правило задаётся флагом `--rule` (можно несколько) в формате
`path:cap1,cap2`.

```bash
cloudvault policy create app1-admin \
  --rule 'secret/data/app1/*:read,write,delete' \
  --rule 'secret/metadata/app1:list'
```

### `read NAME`

```bash
cloudvault policy read app1-admin
```

### `update NAME --rule ...`

Обновить правила политики.

```bash
cloudvault policy update app1-admin --rule 'secret/data/app1/*:read'
```

### `delete NAME`

```bash
cloudvault policy delete app1-admin
```

---

## 6. Пользователи (`cloudvault user ...`)

> Только admin/root.

### `list`

```bash
cloudvault user list
```

### `create USERNAME --password PWD [--admin] [--policies a,b]`

```bash
cloudvault user create alice --password alice123 --policies app1-admin
cloudvault user create admin --password admin123 --admin
```

### `read USERNAME`

```bash
cloudvault user read alice
```

### `update USERNAME [--admin/--no-admin] [--active/--inactive] [--policies a,b]`

```bash
cloudvault user update alice --admin --policies app1-admin,app1-read
cloudvault user update alice --inactive
```

### `delete USERNAME`

```bash
cloudvault user delete alice
```

---

## 7. AppRole (`cloudvault approle ...`)

> Только admin/root.

### `list`

```bash
cloudvault approle list
```

### `create NAME [--ttl N] [--policies a,b]`

Создать AppRole. `secret_id` выводится **один раз** — сохраните его.

```bash
cloudvault approle create backend-api --ttl 1800 --policies app1-admin
```

### `read NAME`

```bash
cloudvault approle read backend-api
```

### `delete NAME`

```bash
cloudvault approle delete backend-api
```
