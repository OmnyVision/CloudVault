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

Команды ниже создают одноразовый стенд на loopback. Нужен Docker. Тесты требуют роли с правом CREATEDB. Каждый тест создаёт новую базу и удаляет только её. В переменной CLOUDVAULT_TEST_DSN допускается только локальная база cloudvault_test без дополнительных параметров.

```bash
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export APP_SECRET_KEY="$(openssl rand -hex 32)"
export APP_INIT_TOKEN="$(openssl rand -hex 24)"
db=$(docker run -d --rm -p 127.0.0.1:5435:5432 -e POSTGRES_PASSWORD \
  -e POSTGRES_DB=cloudvault_test postgres:16-alpine)
for i in {1..30}; do
  docker exec "$db" pg_isready -U postgres -d cloudvault_test && break
  sleep 1
done
export CLOUDVAULT_TEST_DSN="postgresql://postgres:$POSTGRES_PASSWORD@127.0.0.1:5435/cloudvault_test"
export APP_PG_DSN="postgresql+asyncpg://postgres:$POSTGRES_PASSWORD@127.0.0.1:5435/cloudvault_test"
uv run --locked alembic upgrade head
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked basedpyright --warnings
uv run --locked pytest -q
uv run --locked cloudvault --help
uv run --locked uvicorn app.main:app --no-access-log
```

После завершения работы остановите созданный контейнер командой `docker stop "$db"`. Для проверки API используйте [сценарий](docs/Verification.md). Для проверки выпуска прочитайте [инструкцию](docs/Release.md).

## Открыть Pull Request

Опишите задачу, способ проверки и влияние на существующие установки. Для изменения CLI или API обновите [справочник](docs/README.md). Прикладывайте только обезличенные данные.
