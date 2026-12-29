# Как предложить изменение в CloudVault

Небольшое исправление можно сразу отправить в Pull Request. Изменения API, формата данных или способа обновления удобно сначала обсудить в [Issues](https://github.com/OmnyVision/CloudVault/issues). Для чувствительных сведений используйте [инструкцию по безопасности](SECURITY.md).

## Подготовить рабочую копию

```sh
git clone https://github.com/OmnyVision/CloudVault.git
cd CloudVault
git switch -c fix/short-description
uv sync --locked --python 3.14
```

## Запустить API локально

Для разработки можно запустить только PostgreSQL в Docker, а API — на хосте. Используйте новую тестовую базу и свободные порты `5435` и `8000`. Пример рассчитан на стандартные имя базы и пользователя из [Compose](docker-compose.yml).

```sh
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export APP_SECRET_KEY="$(openssl rand -hex 32)"
export APP_PG_DSN="postgresql+asyncpg://cloud_voult:$POSTGRES_PASSWORD@127.0.0.1:5435/cloud_voult"
docker compose up -d --wait postgres
uv run --locked alembic upgrade head
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Для существующего тома укажите действующий пароль базы вместо генерации нового. Alembic получает `APP_PG_DSN` из окружения процесса. Если переменная отсутствует, используется адрес из `alembic.ini`. Сверьте адрес до применения миграций.

## Проверить изменения

```sh
uvx ruff format --check app tests migrations/env.py
uvx ruff check --select I,F401 app tests migrations/env.py
uv run --locked cloudvault --help
```

Проверьте изменённые операции по [сценарию для тестового стенда](docs/Verification.md). Для проверки HTTP-контрактов используйте [Swagger UI](http://127.0.0.1:8000/docs).

> **Тестовые данные.** Фикстура `cleanup_db` очищает таблицы аудита, секретов, версий и политик. Перед запуском pytest подготовьте отдельную одноразовую базу и явно задайте её адрес в `TEST_PG_DSN`. Не используйте рабочую базу или стенд с нужными данными.

```sh
(
  set -e
  export APP_PG_DSN="${TEST_PG_DSN:?Укажите отдельную тестовую базу}"
  export APP_SECRET_KEY="$(openssl rand -hex 32)"
  uv run --locked alembic upgrade head
  uv run --locked pytest -q
)
```

Некоторые тесты используют прежние пути `/api/v1` и старую модель политик. Указывайте результаты до и после изменения отдельно.

## Открыть Pull Request

Опишите задачу, способ проверки и влияние на существующие установки. Для изменения CLI или API обновите [справочник](docs/README.md). Прикладывайте только обезличенные данные.
