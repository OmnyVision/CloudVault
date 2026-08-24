# CloudVault — Ручное тестирование через curl

> Файл с готовыми curl-командами для ручного тестирования всех endpoint'ов CloudVault.

---

## Предварительная подготовка

### 1. Запустите сервис

```bash
# Вариант A: локально через uvicorn
docker compose up -d postgres
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Вариант B: через Docker Compose (весь стек)
docker compose up -d
```

### 2. Создайте тестового пользователя

```bash
uv run python -c "
import asyncio
from app.business_logic.database import database_client
from app.business_logic.auth import AuthService
from app.repositories.entities.tables import User, Policy

async def setup():
    async for session in database_client.get_session():
        auth = AuthService(session)
        user = User(username='admin', password_hash=auth.hash_password('admin123'), is_active=True)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        
        policy = Policy(user_id=user.id, path='*', permissions='read,write,delete')
        session.add(policy)
        await session.commit()
        print(f'User ID: {user.id}')

asyncio.run(setup())
"
```

### 3. Сохраните токен в переменную окружения

```bash
export TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}' | jq -r '.access_token')

echo "Token: ${TOKEN:0:50}..."
```

---

## Сценарий 1: Health Check

### Проверка работоспособности

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  http://localhost:8000/api/v1/health | jq .
```

**Ожидаемый результат:**
- HTTP Status: `200`
- Body: `{"status": "healthy"}`

---

## Сценарий 2: Аутентификация

### 2.1 Успешный вход

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `200`
- Body содержит `access_token` и `token_type: "bearer"`

### 2.2 Неверный пароль

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"wrongpass"}' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `401`
- Body: `{"detail": "Invalid username or password"}`

### 2.3 Несуществующий пользователь

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"nobody","password":"pass"}' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `401`

### 2.4 Logout

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST http://localhost:8000/api/v1/auth/logout | jq .
```

**Ожидаемый результат:**
- HTTP Status: `200`
- Body: `{"detail": "Successfully logged out"}`

---

## Сценарий 3: Управление секретами

### 3.1 Создание секрета

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "path": "prod/db/password",
    "data": {
      "password": "supersecret123",
      "host": "db.example.com",
      "port": "5432"
    }
  }' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `201`
- Body содержит `path`, маскированные `data` (например, `su***23`), `created_at`, `version: 0`

### 3.2 Обновление секрета (создает новую версию)

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "path": "prod/db/password",
    "data": {
      "password": "newpassword456",
      "host": "db.example.com",
      "port": "5432"
    }
  }' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `201`
- Body содержит обновленные данные

### 3.3 Чтение секрета (последняя версия)

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer $TOKEN" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `200`
- Body содержит `data` с маскированными значениями, `created_at`, `updated_at`

### 3.4 Чтение конкретной версии

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/prod/db/password?version=1" \
  -H "Authorization: Bearer $TOKEN" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `200`
- Body содержит данные версии 1 (старая версия)

### 3.5 Список секретов с фильтром

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets?prefix=prod/" \
  -H "Authorization: Bearer $TOKEN" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `200`
- Body содержит `items` (список секретов), `total`, `limit`, `offset`

### 3.6 Список секретов с пагинацией

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets?prefix=prod/&limit=10&offset=0" \
  -H "Authorization: Bearer $TOKEN" | jq .
```

### 3.7 Удаление секрета

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X DELETE "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer $TOKEN"
echo ""
```

**Ожидаемый результат:**
- HTTP Status: `204`
- Пустое тело ответа

### 3.8 Попытка чтения удаленного секрета

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer $TOKEN" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `404`
- Body: `{"detail": "Secret not found: prod/db/password"}`

---

## Сценарий 4: Управление политиками доступа

### 4.1 Создание политики

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/policies" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "path": "staging/*",
    "permissions": "read,write"
  }' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `201`
- Body содержит `id`, `path`, `permissions`

### 4.2 Создание политики с wildcard

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/policies" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "path": "dev/app*/config",
    "permissions": "read"
  }' | jq .
```

### 4.3 Список политик пользователя

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/policies" \
  -H "Authorization: Bearer $TOKEN" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `200`
- Body: массив политик

### 4.4 Удаление политики

```bash
# Получите ID политики из списка выше, затем:
POLICY_ID=1  # замените на реальный ID

curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X DELETE "http://localhost:8000/api/v1/policies/${POLICY_ID}" \
  -H "Authorization: Bearer $TOKEN"
echo ""
```

**Ожидаемый результат:**
- HTTP Status: `204`

---

## Сценарий 5: Проверка прав доступа (RBAC)

### 5.1 Создание пользователя без прав

```bash
uv run python -c "
import asyncio
from app.business_logic.database import database_client
from app.business_logic.auth import AuthService
from app.repositories.entities.tables import User

async def setup():
    async for session in database_client.get_session():
        auth = AuthService(session)
        user = User(username='readonly', password_hash=auth.hash_password('readonly123'), is_active=True)
        session.add(user)
        await session.commit()
        print(f'Readonly user ID: {user.id}')

asyncio.run(setup())
"
```

### 5.2 Попытка создания секрета без прав

```bash
# Получите токен для readonly пользователя
export RO_TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"readonly","password":"readonly123"}' | jq -r '.access_token')

curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer $RO_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"path":"prod/db/password","data":{"password":"test"}}' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `403`
- Body содержит сообщение об отсутствии прав

### 5.3 Создание политики для readonly пользователя

```bash
# Создаем политику read-only для prod/*
uv run python -c "
import asyncio
from app.business_logic.database import database_client
from app.repositories.entities.tables import User, Policy
from sqlalchemy import select

async def setup():
    async for session in database_client.get_session():
        result = await session.execute(select(User).where(User.username == 'readonly'))
        user = result.scalar_one()
        policy = Policy(user_id=user.id, path='prod/*', permissions='read')
        session.add(policy)
        await session.commit()
        print(f'Policy created for user {user.id}')

asyncio.run(setup())
"
```

### 5.4 Повторная попытка чтения (теперь с правами)

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer $RO_TOKEN" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `200` (если секрет существует) или `404` (если удален)

---

## Сценарий 6: Edge Cases и ошибки

### 6.1 Запрос без токена

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/prod/db/password" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `401`

### 6.2 Неверный токен

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer invalid_token_123" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `401`
- Body: `{"detail": "Invalid or expired token"}`

### 6.3 Несуществующий секрет

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/nonexistent/path" \
  -H "Authorization: Bearer $TOKEN" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `404`
- Body: `{"detail": "Secret not found: nonexistent/path"}`

### 6.4 Несуществующая версия

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/prod/db/password?version=999" \
  -H "Authorization: Bearer $TOKEN" | jq .
```

**Ожидаемый результат:**
- HTTP Status: `404`

### 6.5 Неверный формат запроса

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"invalid": "data"}' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `422`

### 6.6 Создание секрета с TTL

```bash
curl -s -w "\nHTTP Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/secrets/temp/token" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "path": "temp/token",
    "data": {"api_key": "temp123"},
    "ttl": 3600
  }' | jq .
```

**Ожидаемый результат:**
- HTTP Status: `201`
- Секрет будет иметь `expires_at` через 1 час

---

## Сценарий 7: Проверка аудита

### 7.1 Проверка записей аудита в БД

```bash
uv run python -c "
import asyncio
from app.business_logic.database import database_client
from app.repositories.entities.tables import AuditLog
from sqlalchemy import select

async def check():
    async for session in database_client.get_session():
        result = await session.execute(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(10))
        logs = result.scalars().all()
        for log in logs:
            print(f'{log.timestamp} | User:{log.user_id} | Action:{log.action} | Path:{log.path}')

asyncio.run(check())
"
```

**Ожидаемый результат:**
- Список последних действий (secret_create, secret_read, secret_delete, secret_list, policy_create)

---

## Сценарий 8: Полный рабочий цикл

### Создание, чтение, обновление, удаление

```bash
# Экспортируем токен
export TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}' | jq -r '.access_token')

# 1. Создаем секрет
echo "=== CREATE ==="
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/secrets/app/config" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"path":"app/config","data":{"key":"value123"}}'

# 2. Читаем секрет
echo "=== READ ==="
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/app/config" \
  -H "Authorization: Bearer $TOKEN"

# 3. Обновляем секрет
echo "=== UPDATE ==="
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X POST "http://localhost:8000/api/v1/secrets/app/config" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"path":"app/config","data":{"key":"newvalue456"}}'

# 4. Читаем старую версию
echo "=== READ VERSION 1 ==="
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/app/config?version=1" \
  -H "Authorization: Bearer $TOKEN"

# 5. Удаляем секрет
echo "=== DELETE ==="
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X DELETE "http://localhost:8000/api/v1/secrets/app/config" \
  -H "Authorization: Bearer $TOKEN"

# 6. Проверяем удаление
echo "=== VERIFY DELETE ==="
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X GET "http://localhost:8000/api/v1/secrets/app/config" \
  -H "Authorization: Bearer $TOKEN"
```

**Ожидаемый результат:**
- CREATE: `201`
- READ: `200`
- UPDATE: `201`
- READ VERSION 1: `200`
- DELETE: `204`
- VERIFY DELETE: `404`

---

## Чистка тестовых данных

```bash
uv run python -c "
import asyncio
from app.business_logic.database import database_client
from app.repositories.entities.tables import AuditLog, Secret, SecretVersion, Policy, User
from sqlalchemy import delete

async def cleanup():
    async for session in database_client.get_session():
        await session.execute(delete(AuditLog))
        await session.execute(delete(SecretVersion))
        await session.execute(delete(Secret))
        await session.execute(delete(Policy))
        await session.execute(delete(User))
        await session.commit()
        print('All test data cleaned')

asyncio.run(cleanup())
"
```

---

## Примечания

- Все секреты в ответах API маскируются (например, `supersecret123` → `su***23`)
- JWT токен действителен 60 минут
- Для работы с путями содержащими `/` используйте URL-encoding или curl автоматически обработает путь
- PostgreSQL запущен на порту `5435` (маппинг из Docker Compose)
