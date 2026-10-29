# CloudVault — Ручное тестирование через curl

> Готовые curl-команды для локального ручного тестирования всех endpoint'ов CloudVault.

---

## 0. Подготовка

### 0.1 Запуск сервиса

```bash
# 1. Поднять PostgreSQL
docker compose up -d postgres

# 2. Применить миграции
uv run alembic upgrade head

# 3. Запустить приложение
uv run uvicorn app.main:app --port 8000 --reload
```

Проверка, что сервис поднялся (пока запломбирован и не инициализирован):

```bash
curl -s http://127.0.0.1:8000/sys/health | jq .
# -> {"status":"healthy","sealed":true,"initialized":false}
```

> **Важно про токены.** Все токены (root-токен и JWT) передаются в заголовке
> `Authorization: Bearer <token>`.

---

## 1. Инициализация и Seal/Unseal

### 1.1 Инициализация (получаем мастер-ключ и root-токен)

```bash
curl -s -X POST http://127.0.0.1:8000/sys/init | tee /tmp/init.json | jq .
# -> {"keys":["<MASTER_KEY>"],"root_token":"<ROOT_TOKEN>"}
```

Сохраните значения в переменные:

```bash
export MASTER_KEY=$(jq -r '.keys[0]' /tmp/init.json)
export ROOT_TOKEN=$(jq -r '.root_token' /tmp/init.json)
echo "MASTER_KEY: ${MASTER_KEY:0:20}..."
echo "ROOT_TOKEN: ${ROOT_TOKEN:0:20}..."
```

> Мастер-ключ и root-токен показываются **только один раз** — сохраните их.

### 1.2 Health после init

```bash
curl -s http://127.0.0.1:8000/sys/health | jq .
# -> {"status":"healthy","sealed":false,"initialized":true}
```

### 1.3 Повторная инициализация (ошибка)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/init | jq .
# -> HTTP: 400, {"detail":"Vault is already initialized"}
```

### 1.4 Seal (запломбировать, root-токен)

```bash
curl -s -X POST http://127.0.0.1:8000/sys/seal \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
# -> {"sealed":true}
```

### 1.5 Доступ к секретам в запломбированном состоянии (503)

```bash
curl -s -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/foo | jq .
# -> HTTP: 503, {"sealed":true}
```

### 1.6 Unseal (распломбировать мастер-ключом)

```bash
curl -s -X POST http://127.0.0.1:8000/sys/unseal \
  -H "Content-Type: application/json" \
  -d "{\"key\":\"$MASTER_KEY\"}" | jq .
# -> {"sealed":false,"message":"Vault unsealed"}
```

### 1.7 Unseal с неверным ключом (400)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/unseal \
  -H "Content-Type: application/json" \
  -d '{"key":"wrong-key"}' | jq .
# -> HTTP: 400, {"detail":"Invalid master key"}
```

---

## 2. Пользователи (userpass)

### 2.1 Создание пользователя (admin)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}' | jq .
# -> HTTP: 201, {"id":1,"username":"alice","is_active":true,...}
```

### 2.2 Логин

```bash
export ALICE_TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}' | jq -r '.access_token')

curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}' | jq .
# -> {"access_token":"...","token_type":"bearer","expires_in":3600}
```

### 2.3 Неверный пароль (401)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"wrong"}' | jq .
# -> HTTP: 401, {"detail":"Invalid username or password"}
```

### 2.4 Создание пользователя админом (root-токен)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username":"bob","password":"bob123","is_admin":false,"policies":[]}' | jq .
# -> HTTP: 201, {"id":2,"username":"bob","is_active":true,"is_admin":false,"policies":[],"created_at":"..."}
```

### 2.5 Список пользователей (root)

```bash
curl -s http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

### 2.6 Обновление пользователя (выдать политики / сделать админом)

```bash
curl -s -X PUT http://127.0.0.1:8000/sys/users/alice \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"policies":["app1-admin"]}' | jq .
```

### 2.7 Удаление пользователя (root)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X DELETE http://127.0.0.1:8000/sys/users/bob \
  -H "Authorization: Bearer $ROOT_TOKEN"
# -> HTTP: 204
```

### 2.8 Управление пользователями без root-токена (403)

```bash
curl -s -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> HTTP: 403, {"detail":"Admin privileges required"}
```

---

## 3. Политики (RBAC)

### 3.1 Создание политики (root)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/sys/policies \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "app1-admin",
    "rules": [
      {"path": "secret/data/app1/*", "capabilities": ["read", "write", "delete"]},
      {"path": "secret/metadata/app1*", "capabilities": ["list"]}
    ]
  }' | jq .
# -> HTTP: 201, {"name":"app1-admin","rules":[...]}
```

### 3.2 Политика только на чтение

```bash
curl -s -X POST http://127.0.0.1:8000/sys/policies \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "app1-read",
    "rules": [
      {"path": "secret/data/app1/*", "capabilities": ["read"]},
      {"path": "secret/metadata/app1*", "capabilities": ["list"]}
    ]
  }' | jq .
```

### 3.3 Список политик (root)

```bash
curl -s http://127.0.0.1:8000/sys/policies \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

### 3.4 Получение политики по имени (root)

```bash
curl -s http://127.0.0.1:8000/sys/policies/app1-admin \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

### 3.5 Удаление политики (root)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X DELETE http://127.0.0.1:8000/sys/policies/app1-read \
  -H "Authorization: Bearer $ROOT_TOKEN"
# -> HTTP: 204
```

---

## 4. AppRole (аутентификация приложений)

### 4.1 Создание AppRole (root)

```bash
curl -s -X POST http://127.0.0.1:8000/sys/approle \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"backend-api","token_ttl":1800,"policies":["app1-admin"]}' | tee /tmp/approle.json | jq .
# -> {"name":"backend-api","role_id":"<ROLE_ID>","secret_id":"<SECRET_ID>","token_ttl":1800,"policies":["app1-admin"]}
```

> `secret_id` показывается **только один раз** — сохраните его.

```bash
export ROLE_ID=$(jq -r '.role_id' /tmp/approle.json)
export SECRET_ID=$(jq -r '.secret_id' /tmp/approle.json)
```

### 4.2 Логин приложения через AppRole

```bash
curl -s -X POST http://127.0.0.1:8000/auth/approle/login \
  -H "Content-Type: application/json" \
  -d "{\"role_id\":\"$ROLE_ID\",\"secret_id\":\"$SECRET_ID\"}" | jq .
# -> {"access_token":"...","token_type":"bearer","expires_in":1800}
```

### 4.3 Неверный secret_id (401)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/auth/approle/login \
  -H "Content-Type: application/json" \
  -d "{\"role_id\":\"$ROLE_ID\",\"secret_id\":\"wrong\"}" | jq .
# -> HTTP: 401, {"detail":"Invalid role_id or secret_id"}
```

### 4.4 Список AppRole (root)

```bash
curl -s http://127.0.0.1:8000/sys/approle \
  -H "Authorization: Bearer $ROOT_TOKEN" | jq .
```

### 4.5 Удаление AppRole (root)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X DELETE http://127.0.0.1:8000/sys/approle/backend-api \
  -H "Authorization: Bearer $ROOT_TOKEN"
# -> HTTP: 204
```

---

## 5. Секреты (KV v2)

> Для записи/чтения нужен токен с правами на `secret/data/app1/*`.
> Используем `ALICE_TOKEN` (ей выдали политику `app1-admin` в шаге 2.6).

### 5.1 Запись секрета

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"username":"db_user","password":"secret123","host":"db.example.com"}}' | jq .
# -> HTTP: 201, {"path":"app1/db","version":1,"created_at":"..."}
```

### 5.2 Чтение секрета (последняя версия)

```bash
curl -s http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> {"data":{"username":"db_user","password":"secret123","host":"db.example.com"},
#     "metadata":{"path":"app1/db","version":1,"created_at":"...","deleted":false}}
```

### 5.3 Обновление секрета (новая версия)

```bash
curl -s -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"username":"db_user","password":"newpass456","host":"db.example.com"}}' | jq .
# -> {"path":"app1/db","version":2,"created_at":"..."}
```

### 5.4 Чтение конкретной версии

```bash
curl -s "http://127.0.0.1:8000/secret/data/app1/db?version=1" \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> данные версии 1 (старый пароль "secret123")
```

### 5.5 Список ключей (list)

```bash
curl -s http://127.0.0.1:8000/secret/metadata/app1 \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> {"keys":["db"]}
```

### 5.6 Мягкое удаление

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X DELETE http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN"
# -> HTTP: 204
```

### 5.7 Чтение удалённого секрета (404)

```bash
curl -s -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> HTTP: 404, {"detail":"Secret deleted: app1/db"}
```

### 5.8 Восстановление (undelete)

```bash
curl -s -X POST http://127.0.0.1:8000/secret/undelete/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> {"path":"app1/db","restored":true}
```

### 5.9 Чтение после восстановления

```bash
curl -s http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> данные снова доступны
```

### 5.10 Секрет с TTL

```bash
curl -s -X POST http://127.0.0.1:8000/secret/data/app1/temp \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"api_key":"temp123"},"ttl":3600}' | jq .
```

---

## 6. Проверка прав доступа (RBAC)

### 6.1 Пользователь без прав (403)

```bash
# Создаём пользователя без политик
curl -s -X POST http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username":"carol","password":"carol123"}' > /dev/null

export CAROL_TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"carol","password":"carol123"}' | jq -r '.access_token')

# Попытка записи без прав
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $CAROL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"x":"y"}}' | jq .
# -> HTTP: 403
```

### 6.2 Пользователь с правами только на чтение (403 на запись)

```bash
# Выдаём carol политику только на чтение
curl -s -X PUT http://127.0.0.1:8000/sys/users/carol \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"policies":["app1-read"]}' > /dev/null

# Чтение — ок
curl -s -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $CAROL_TOKEN" | jq .
# -> HTTP: 200

# Запись — 403
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $CAROL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"x":"y"}}' | jq .
# -> HTTP: 403
```

---

## 7. Edge Cases

### 7.1 Запрос без токена (401)

```bash
curl -s -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/db | jq .
# -> HTTP: 401, {"detail":"Not authenticated"}
```

### 7.2 Неверный токен (401)

```bash
curl -s -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer invalid_token" | jq .
# -> HTTP: 401, {"detail":"Invalid or expired token"}
```

### 7.3 Несуществующий секрет (404)

```bash
curl -s -w "\nHTTP: %{http_code}\n" http://127.0.0.1:8000/secret/data/nonexistent \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> HTTP: 404, {"detail":"Secret not found: nonexistent"}
```

### 7.4 Несуществующая версия (404)

```bash
curl -s -w "\nHTTP: %{http_code}\n" "http://127.0.0.1:8000/secret/data/app1/db?version=999" \
  -H "Authorization: Bearer $ALICE_TOKEN" | jq .
# -> HTTP: 404
```

### 7.5 Неверный формат запроса (422)

```bash
curl -s -w "\nHTTP: %{http_code}\n" -X POST http://127.0.0.1:8000/secret/data/app1/db \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"invalid":"data"}' | jq .
# -> HTTP: 422
```

---

## 8. Проверка аудита

```bash
uv run python -c "
import asyncio
from sqlalchemy import select
from app.business_logic.database import database_client
from app.repositories.entities.tables import AuditLog

async def check():
    async for session in database_client.get_session():
        result = await session.execute(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(20))
        for log in result.scalars().all():
            print(f'{log.timestamp} | user={log.user_id} | approle={log.app_role_id} | {log.action} | {log.path} | {log.status_code}')

asyncio.run(check())
"
```

Ожидаемый результат — список действий (`login`, `user_create`, `policy_create`,
`secret_create`, `secret_read`, `secret_delete`, `secret_undelete`, `permission_denied` и т.д.)
с кодами статусов. **Значения секретов в аудите отсутствуют** (только путь).

---

## 9. Полный рабочий цикл

```bash
# 1. Инициализация
curl -s -X POST http://127.0.0.1:8000/sys/init | tee /tmp/init.json > /dev/null
export MASTER_KEY=$(jq -r '.keys[0]' /tmp/init.json)
export ROOT_TOKEN=$(jq -r '.root_token' /tmp/init.json)

# 2. Создаём пользователя-админа и политику
curl -s -X POST http://127.0.0.1:8000/sys/users \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123","is_admin":true}' > /dev/null

curl -s -X POST http://127.0.0.1:8000/sys/policies \
  -H "Authorization: Bearer $ROOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"full","rules":[{"path":"*","capabilities":["read","write","delete","list"]}]}' > /dev/null

# 3. Логинимся под admin
export ADMIN_TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}' | jq -r '.access_token')

# 4. Пишем секрет
curl -s -X POST http://127.0.0.1:8000/secret/data/app/config \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"key":"value123"}}' | jq .

# 5. Читаем
curl -s http://127.0.0.1:8000/secret/data/app/config \
  -H "Authorization: Bearer $ADMIN_TOKEN" | jq .

# 6. Обновляем (новая версия)
curl -s -X POST http://127.0.0.1:8000/secret/data/app/config \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"data":{"key":"newvalue456"}}' | jq .

# 7. Читаем старую версию
curl -s "http://127.0.0.1:8000/secret/data/app/config?version=1" \
  -H "Authorization: Bearer $ADMIN_TOKEN" | jq .

# 8. Удаляем
curl -s -o /dev/null -w "DELETE: %{http_code}\n" -X DELETE http://127.0.0.1:8000/secret/data/app/config \
  -H "Authorization: Bearer $ADMIN_TOKEN"

# 9. Проверяем удаление
curl -s -o /dev/null -w "READ after delete: %{http_code}\n" http://127.0.0.1:8000/secret/data/app/config \
  -H "Authorization: Bearer $ADMIN_TOKEN"

# 10. Восстанавливаем
curl -s -X POST http://127.0.0.1:8000/secret/undelete/app/config \
  -H "Authorization: Bearer $ADMIN_TOKEN" | jq .
```

---

## Примечания

- Мастер-ключ и root-токен возвращаются **один раз** при `/sys/init` — сохраните их.
- После перезапуска сервис снова запломбирован — распломбируйте через `/sys/unseal`.
- Все токены передаются в `Authorization: Bearer <token>`.
- `read`/`write`/`delete` проверяются на пути `secret/data/{path}`, `list` — на `secret/metadata/{prefix}`.
- Значения секретов в ответах возвращаются в открытом виде и **не** попадают в аудит.
- PostgreSQL запущен на порту `5435` (маппинг из Docker Compose).
