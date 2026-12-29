# REST API CloudVault

[Документация](README.md) · [Консольный клиент](CLI.md) · [Проверка работы](Verification.md)

Примеры рассчитаны на Bash, curl, jq и [новый локальный стенд](../README.md#локальный-запуск). Выполняйте команды по порядку в одной оболочке. Все имена и значения в примерах тестовые. В этом сценарии используется стандартный запуск без `APP_INIT_TOKEN`.

## Инициализация

Проверьте состояние процесса. Для нового хранилища ожидаются `initialized=false` и `sealed=true`.

```bash
curl -fsS http://127.0.0.1:8000/sys/health | jq .
```

Выполните `init` один раз. Ответ содержит мастер-ключ и root-токен. Сохраните оба значения в защищённом месте до закрытия оболочки. Не включайте трассировку команд и не перенаправляйте ответ в общий журнал.

```bash
INIT=$(curl -fsS -X POST http://127.0.0.1:8000/sys/init)
MASTER_KEY=$(jq -er '.keys[0]' <<< "$INIT")
ROOT_TOKEN=$(jq -er '.root_token' <<< "$INIT")
unset INIT
```

Если на сервере задан `APP_INIT_TOKEN`, при первом запросе передайте его в заголовке `X-Init-Token`. Для последующих запросов нужен `Authorization: Bearer <токен>`. Схемы запросов доступны в [Swagger UI](http://127.0.0.1:8000/docs).

## 1. Состояние хранилища

### 1.1 Состояние после инициализации

```bash
curl -sS http://127.0.0.1:8000/sys/health | jq .
# -> {"status":"healthy","sealed":false,"initialized":true}
```

### 1.2 Повторная инициализация (ошибка)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/init
# -> HTTP: 400, {"detail":"Vault is already initialized"}
```

### 1.3 Закрытие хранилища

```bash
curl -sS -X POST http://127.0.0.1:8000/sys/seal \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
# -> {"sealed":true}
```

### 1.4 Доступ к секретам в закрытом хранилище (503)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/foo
# -> HTTP: 503, {"sealed":true}
```

### 1.5 Открытие хранилища мастер-ключом

```bash
curl -sS -X POST http://127.0.0.1:8000/sys/unseal \
  -H "Content-Type: application/json" \
  -d "{\"key\":\"$MASTER_KEY\"}" | jq .
# -> {"sealed":false,"message":"Vault unsealed"}
```

### 1.6 Неверный мастер-ключ (400)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/unseal \
  -H "Content-Type: application/json" \
  -d '{"key":"wrong-key"}'
# -> HTTP: 400, {"detail":"Invalid master key"}
```

---

## 2. Пользователи

### 2.1 Создание пользователя (admin)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}'
# -> HTTP: 201, {"id":1,"username":"alice","is_active":true,...}
```

### 2.2 Вход пользователя

```bash
ALICE_TOKEN=$(curl -sS -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}' | jq -er '.access_token')

test -n "$ALICE_TOKEN"
```

### 2.3 Неверный пароль (401)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"wrong"}'
# -> HTTP: 401, {"detail":"Invalid username or password"}
```

### 2.4 Создание пользователя админом (root-токен)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username":"bob","password":"bob123","is_admin":false,"policies":[]}'
# -> HTTP: 201, {"id":2,"username":"bob","is_active":true,"is_admin":false,"policies":[],"created_at":"..."}
```

### 2.5 Список пользователей (root)

```bash
curl -sS http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

### 2.6 Назначение политики пользователю

```bash
curl -sS -X PUT http://127.0.0.1:8000/sys/users/alice \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"policies":["app1-admin"]}' | jq .
```

### 2.7 Удаление пользователя (root)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X DELETE http://127.0.0.1:8000/sys/users/bob \
  -H "Authorization: Bearer $ROOT_TOKEN"
# -> HTTP: 204
```

### 2.8 Управление пользователями без root-токена (403)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ALICE_TOKEN"
# -> HTTP: 403, {"detail":"Admin privileges required"}
```

---

## 3. Политики (RBAC)

### 3.1 Создание политики (root)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/policies \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "app1-admin",
    "rules": [
      {"path": "secret/data/app1/*", "capabilities": ["read", "write", "delete"]},
      {"path": "secret/metadata/app1", "capabilities": ["list"]}
    ]
  }'
# -> HTTP: 201, {"name":"app1-admin","rules":[...]}

# Получаем новый JWT после назначения политики
ALICE_TOKEN=$(curl -sS -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}' | jq -er '.access_token')
```

### 3.2 Политика только на чтение

```bash
curl -sS -X POST http://127.0.0.1:8000/sys/policies \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "app1-read",
    "rules": [
      {"path": "secret/data/app1/*", "capabilities": ["read"]},
      {"path": "secret/metadata/app1", "capabilities": ["list"]}
    ]
  }' | jq .
```

### 3.3 Список политик (root)

```bash
curl -sS http://127.0.0.1:8000/sys/policies \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

### 3.4 Получение политики по имени (root)

```bash
curl -sS http://127.0.0.1:8000/sys/policies/app1-admin \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

## 4. AppRole (аутентификация приложений)

### 4.1 Создание AppRole (root)

```bash
ROLE=$(curl -fsS -X POST http://127.0.0.1:8000/sys/approle \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"backend-api","token_ttl":1800,"policies":["app1-admin"]}')
# -> {"name":"backend-api","role_id":"<ROLE_ID>","secret_id":"<SECRET_ID>","token_ttl":1800,"policies":["app1-admin"]}
```

> `secret_id` показывается **только один раз** — сохраните его.

```bash
ROLE_ID=$(jq -er '.role_id' <<< "$ROLE")
SECRET_ID=$(jq -er '.secret_id' <<< "$ROLE")
unset ROLE
```

### 4.2 Вход приложения через AppRole

```bash
curl -sS -X POST http://127.0.0.1:8000/auth/approle/login \
  -H "Content-Type: application/json" \
  -d "{\"role_id\":\"$ROLE_ID\",\"secret_id\":\"$SECRET_ID\"}" | jq 'del(.access_token)'
# -> {"token_type":"bearer","expires_in":1800}
```

### 4.3 Неверный secret_id (401)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/auth/approle/login \
  -H "Content-Type: application/json" \
  -d "{\"role_id\":\"$ROLE_ID\",\"secret_id\":\"wrong\"}"
# -> HTTP: 401, {"detail":"Invalid role_id or secret_id"}
```

### 4.4 Список AppRole (root)

```bash
curl -sS http://127.0.0.1:8000/sys/approle \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

### 4.5 Удаление неиспользованной роли

Для проверки создайте отдельную роль без входов. В версии `5621c4a` удаление роли `backend-api` после входа возвращает HTTP 500 из-за ссылки на роль в журнале аудита.

```bash
curl -fsS -X POST http://127.0.0.1:8000/sys/approle \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"unused-role"}' > /dev/null

curl -sS -w "\nHTTP: %{http_code}\n" -X DELETE http://127.0.0.1:8000/sys/approle/unused-role \
  -H "Authorization: Bearer $ROOT_TOKEN"
# -> HTTP: 204
```

---

## 5. Версии секретов

> Для записи/чтения нужен токен с правами на `secret/data/app1/*`.
> Используем `ALICE_TOKEN` (ей выдали политику `app1-admin` в шаге 2.6).

### 5.1 Запись секрета

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"username":"db_user","password":"secret123","host":"db.example.com"}}'
# -> HTTP: 201, {"path":"app1/db","version":1,"created_at":"..."}
```

### 5.2 Чтение секрета (последняя версия)

```bash
curl -sS http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> {"data":{"username":"db_user","password":"secret123","host":"db.example.com"},
#     "metadata":{"path":"app1/db","version":1,"created_at":"...","deleted":false}}
```

### 5.3 Обновление секрета (новая версия)

```bash
curl -sS -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"username":"db_user","password":"newpass456","host":"db.example.com"}}' | jq .
# -> {"path":"app1/db","version":2,"created_at":"..."}
```

### 5.4 Чтение конкретной версии

```bash
curl -sS "http://127.0.0.1:8000/secret/data/app1/db?version=1" \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> данные версии 1 (старый пароль "secret123")
```

### 5.5 История версий и список ключей

```bash
curl -fsS http://127.0.0.1:8000/secret/versions/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
curl -fsS "http://127.0.0.1:8000/secret/list?prefix=app1/" \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
```

```bash
curl -sS http://127.0.0.1:8000/secret/metadata/app1 \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> {"keys":["db"]}
```

### 5.6 Мягкое удаление

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X DELETE http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN"
# -> HTTP: 204
```

### 5.7 Чтение удалённого секрета (404)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN"
# -> HTTP: 404, {"detail":"Secret deleted: app1/db"}
```

### 5.8 Восстановление (undelete)

```bash
curl -sS -X POST http://127.0.0.1:8000/secret/undelete/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> {"path":"app1/db","restored":true}
```

### 5.9 Чтение после восстановления

```bash
curl -sS http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> данные снова доступны
```

### 5.10 Секрет с TTL

```bash
curl -sS -X POST http://127.0.0.1:8000/secret/data/app1/temp \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"api_key":"temp123"},"ttl":3600}' | jq .
```

---

## 6. Проверка прав доступа (RBAC)

### 6.1 Пользователь без прав (403)

```bash
# Создаём пользователя без политик
curl -sS -X POST http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username":"carol","password":"carol123"}' > /dev/null

CAROL_TOKEN=$(curl -sS -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"carol","password":"carol123"}' | jq -er '.access_token')

# Попытка записи без прав
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $CAROL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"x":"y"}}'
# -> HTTP: 403
```

### 6.2 Пользователь с правами только на чтение (403 на запись)

```bash
# Выдаём carol политику только на чтение
curl -sS -X PUT http://127.0.0.1:8000/sys/users/carol \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"policies":["app1-read"]}' > /dev/null

# Получаем новый JWT после назначения политики
CAROL_TOKEN=$(curl -sS -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"carol","password":"carol123"}' | jq -er '.access_token')

# Проверяем чтение
curl -sS -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $CAROL_TOKEN"
# -> HTTP: 200

# Запись — 403
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $CAROL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"x":"y"}}'
# -> HTTP: 403
```

---

## 7. Ошибки запросов

### 7.1 Запрос без токена (401)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/db
# -> HTTP: 401, {"detail":"Not authenticated"}
```

### 7.2 Неверный токен (401)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer invalid_token"
# -> HTTP: 401, {"detail":"Invalid or expired token"}
```

### 7.3 Несуществующий секрет (404)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/nonexistent \
  -H "Authorization: Bearer $ALICE_TOKEN"
# -> HTTP: 404, {"detail":"Secret not found: app1/nonexistent"}
```

### 7.4 Несуществующая версия (404)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" "http://127.0.0.1:8000/secret/data/app1/db?version=999" \
  -H "Authorization: Bearer $ALICE_TOKEN"
# -> HTTP: 404
```

### 7.5 Неверный формат запроса (422)

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"invalid":"data"}'
# -> HTTP: 422
```

---

## 8. Проверка аудита

Запросите последние 20 событий от имени администратора. Для проверки записи и чтения сопоставьте путь, действие и код ответа.

```bash
curl -fsS "http://127.0.0.1:8000/sys/audit?limit=20" \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

## 9. Удаление тестовой политики

```bash
curl -sS -w "\nHTTP: %{http_code}\n" -X DELETE http://127.0.0.1:8000/sys/policies/app1-read \
  -H "Authorization: Bearer $ROOT_TOKEN"
# -> HTTP: 204
```


Удалите локальные переменные после работы. Эта команда не отзывает выданные токены.

```bash
unset ROOT_TOKEN MASTER_KEY ALICE_TOKEN CAROL_TOKEN ROLE_ID SECRET_ID
```
