# CloudVault CLI — Справочник команд и сценарии

> CLI-клиент `cloudvault`. Позволяет делать из командной строки
> всё то же, что и через веб-интерфейс (`/ui`): seal/unseal, аутентификация,
> секреты, политики, пользователи, AppRole и аудит.

---

## 1. Установка и запуск

CLI входит в состав проекта и устанавливается как консольная команда `cloudvault`.

```bash
# после uv sync команда доступна:
uv run cloudvault --help

# либо напрямую как модуль:
uv run python -m app.cli.main --help
```

### Адрес сервера и токен

CLI берёт адрес и токен в следующем порядке приоритета:

1. Глобальные флаги `--addr` и `--token`.
2. Переменные окружения `CLOUDVAULT_ADDR` и `CLOUDVAULT_TOKEN`.
3. Локальный конфиг `~/.cloudvault/config.json` (создаётся командами `init`/`login`).

```bash
export CLOUDVAULT_ADDR="http://localhost:8000"
```

### Работа с Docker Compose

Если стек поднят через `docker compose up -d`, наружу смотрит только nginx-фронтенд
(порт `80`), а backend работает внутри docker-сети. Поэтому CLI (запускаемый на хосте)
нужно направить на `http://localhost`:

```bash
export CLOUDVAULT_ADDR="http://localhost"
cloudvault status
```

Далее все команды работают как обычно — nginx проксирует запросы на backend.

---

## 2. Глобальные опции

| Опция | Описание |
| :--- | :--- |
| `--addr <url>` | Адрес сервера CloudVault (по умолчанию `http://localhost:8000`). |
| `--token <token>` | Токен (root или JWT) для запросов. |
| `--help` | Показать справку. |

Пример:

```bash
cloudvault --addr http://localhost:8000 --token <root-token> secret list
```

---

## 3. Команды верхнего уровня

### `status`

Показать состояние vault (sealed / initialized).

```bash
cloudvault status
```

### `init`

Инициализировать vault. Выводит мастер-ключ и root-токен **один раз**;
root-токен автоматически сохраняется в конфиг.

```bash
cloudvault init
```

### `unseal <KEY>`

Распломбировать vault мастер-ключом.

```bash
cloudvault unseal <master-key>
```

### `seal`

Запломбировать vault (только admin/root).

```bash
cloudvault seal
```

### `login`

Войти и сохранить токен локально.

```bash
# по логину/паролю
cloudvault login --username alice --password alice123

# по готовому токену (root или JWT)
cloudvault login --token <token>
```

### `logout`

Удалить сохранённый токен.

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
  --rule 'secret/metadata/app1*:list'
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

---

## 8. Полный рабочий сценарий

```bash
export CLOUDVAULT_ADDR="http://localhost:8000"

# 1. Инициализация (сохраняет root-токен)
cloudvault init

# 2. Статус
cloudvault status

# 3. Создать политику
cloudvault policy create app1-admin \
  --rule 'secret/data/app1/*:read,write,delete' \
  --rule 'secret/metadata/app1*:list'

# 4. Создать пользователя
cloudvault user create alice --password alice123 --policies app1-admin

# 5. Войти как alice
cloudvault login --username alice --password alice123

# 6. Записать секрет
cloudvault secret write app1/db '{"username":"db_user","password":"secret123"}'

# 7. Прочитать
cloudvault secret read app1/db

# 8. Обновить (новая версия)
cloudvault secret write app1/db '{"username":"db_user","password":"newpass456"}'

# 9. Посмотреть версии
cloudvault secret versions app1/db

# 10. Удалить и восстановить
cloudvault secret delete app1/db
cloudvault secret undelete app1/db

# 11. Аудит (нужен admin/root)
cloudvault login --token <root-token>
cloudvault audit --limit 20
```

---

## 9. Примечания

- Мастер-ключ и root-токен показываются **один раз** при `init` — сохраните их.
- После перезапуска сервера vault запломбирован — распломбируйте через `unseal`.
- Токен хранится в `~/.cloudvault/config.json` (права `0600`).
- Все команды, требующие прав, возвращают понятную ошибку (`HTTP 403: ...`).
- Значения секретов в аудите не отображаются.
