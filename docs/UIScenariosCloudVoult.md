# CloudVault UI — Порядок работы и рабочие сценарии

> Документ описывает, как пользоваться веб-интерфейсом CloudVault (`/ui`):
> порядок действий от первого запуска до повседневной работы с секретами.

---

## 1. Запуск

### Вариант A — Docker Compose (весь стек)

```bash
docker compose up -d --build
```

- UI доступен на `http://localhost` (nginx → backend).
- Миграции применяются автоматически при старте backend.

### Вариант B — локально (без Docker)

```bash
docker compose up -d postgres
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

- UI доступен на `http://localhost:8000/ui`.

---

## 2. Первый запуск: инициализация

1. Откройте `http://localhost/ui` → редирект на `/ui/status`.
2. Статус: `Initialized: no`, `Sealed: yes`.
3. Нажмите **Initialize**.

После инициализации:
- Vault становится распломбированным (`Sealed: no`).
- В браузере автоматически устанавливается cookie с **root-токеном** (вы вошли как root).
- **Важно:** мастер-ключ и root-токен возвращаются **только один раз**.
  Их нужно сохранить (см. `docs/ComandCloudVoult.md`, шаг 1.1 — там они выводятся через `curl`).

> В UI мастер-ключ/root-токен не отображаются повторно. Если нужно их увидеть —
> используйте `curl -X POST /sys/init` (см. `ComandCloudVoult.md`).

---

## 3. Распломбирование после перезапуска

После перезапуска сервиса vault снова запломбирован (мастер-ключ живёт только в памяти).

1. Откройте `/ui/status` → `Sealed: yes`.
2. Введите мастер-ключ в поле **Master key** и нажмите **Unseal**.
3. Статус станет `Sealed: no`.

---

## 4. Вход

На странице `/ui/login` два способа:

- **Username / Password** — вход обычного пользователя (userpass).
- **Root token / JWT** — вставьте root-токен (или JWT) и нажмите **Login with token**.

После входа в шапке отображается субъект (`root`, `user:1`, `approle:1` и т.д.)
и появляются пункты меню, доступные вашей роли.

---

## 5. Создание пользователей (admin)

1. Перейдите в **Users** (`/ui/users`).
2. В форме «Create user» укажите:
   - `Username`, `Password`;
   - `Admin` — `Yes`/`No`;
   - `Policies` — имена политик через запятую.
3. Нажмите **Create**.

В таблице для каждого пользователя можно:
- изменить `admin`/`active` и список политик (кнопка **Update**);
- удалить (**Delete**).

---

## 6. Создание политик (admin)

1. Перейдите в **Policies** (`/ui/policies`).
2. В форме «Create policy» укажите:
   - `Name` — имя политики;
   - `Rules` — по одному правилу на строку в формате `path:cap1,cap2`.

Пример:
```
secret/data/app1/*:read,write,delete
secret/metadata/app1*:list
```

3. Нажмите **Create**.

> `read`/`write`/`delete` проверяются на `secret/data/{path}`, `list` — на `secret/metadata/{prefix}`.

---

## 7. Создание AppRole (admin)

1. Перейдите в **AppRoles** (`/ui/approles`).
2. Укажите `Name`, `Token TTL` (сек), `Policies` (через запятую).
3. Нажмите **Create**.

После создания вверху появится жёлтый блок с `role_id` и `secret_id`
(**`secret_id` показывается только один раз** — сохраните его для приложения).

---

## 8. Работа с секретами

1. Перейдите в **Secrets** (`/ui/secrets`).
2. **Запись**: в форме «Write secret» укажите `Path` (например `app1/db`) и
   `Data` (JSON), нажмите **Save**.
3. **Чтение**: кликните по пути в таблице → откроется страница секрета
   с расшифрованными данными и версией.
4. **Удаление**: кнопка **Delete** (мягкое удаление).
5. **Восстановление**: на странице секрета кнопка **Restore**.

---

## 9. Аудит

Перейдите в **Audit** (`/ui/audit`) — таблица последних действий
(время, пользователь/AppRole, действие, путь, HTTP-статус).
Значения секретов в аудите не отображаются.

---

## 10. Полный рабочий сценарий (пошагово)

1. **Запуск** → `docker compose up -d --build`.
2. **Инициализация** → `/ui/status` → **Initialize** (сохранить root-токен).
3. **Создать пользователя-админа** → `/ui/users` → `admin` / `admin123`, `Admin: Yes`.
4. **Создать политику** → `/ui/policies` → `app1-admin` с правилами
   `secret/data/app1/*:read,write,delete` и `secret/metadata/app1*:list`.
5. **Создать обычного пользователя** → `/ui/users` → `alice` / `alice123`,
   `Policies: app1-admin`.
6. **Выйти** (Logout) и **войти как `alice`** → `/ui/login`.
7. **Записать секрет** → `/ui/secrets` → `app1/db` с
   `{"username":"db_user","password":"secret123"}`.
8. **Прочитать** → клик по `app1/db`.
9. **Удалить/восстановить** → **Delete**, затем **Restore**.
10. **Проверить аудит** → `/ui/audit` (войти как admin).

---

## 11. Роли и доступ

| Действие | Кто может |
| :--- | :--- |
| `init` / `unseal` | без аутентификации (публично) |
| `seal` | admin / root |
| `secrets` (read/write/delete/list) | по политикам (или admin/root) |
| `policies`, `users`, `approles`, `audit` | admin / root |

---

## Примечания

- Мастер-ключ и root-токен показываются **один раз** при инициализации.
- После перезапуска vault запломбирован — распломбируйте через `/ui/status`.
- Аутентификация UI — через HttpOnly-cookie (`cv_token`).
- Все действия пишутся в аудит (кроме значений секретов).
