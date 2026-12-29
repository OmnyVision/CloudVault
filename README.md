<table>
  <tr>
    <td align="center" valign="middle" width="160">
      <h1 align="center"><img src=".github/assets/omny.webp" width="112" height="112" alt="Логотип Omny"><br>CloudVault</h1>
    </td>
    <td align="left" valign="middle" width="850">
      <p>
        <a href="https://www.python.org/"><img alt="Python 3.14+" src="https://img.shields.io/badge/Python-3.14%2B-3776AB?style=plastic&amp;logo=python&amp;logoColor=3776AB&amp;labelColor=white"></a>
        <a href="https://fastapi.tiangolo.com/"><img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=plastic&amp;logo=fastapi&amp;logoColor=009688&amp;labelColor=white"></a>
        <a href="https://www.sqlalchemy.org/"><img alt="SQLAlchemy" src="https://img.shields.io/badge/SQLAlchemy-B6292F?style=plastic&amp;logo=sqlalchemy&amp;logoColor=B6292F&amp;labelColor=white"></a>
        <br>
        <a href="https://www.postgresql.org/"><img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-336791?style=plastic&amp;logo=postgresql&amp;logoColor=336791&amp;labelColor=white"></a>
        <a href="https://www.docker.com/"><img alt="Docker" src="https://img.shields.io/badge/Docker-1565C0?style=plastic&amp;logo=docker&amp;logoColor=2496ED&amp;labelColor=white"></a>
        <a href="https://docs.astral.sh/uv/"><img alt="uv" src="https://img.shields.io/badge/uv-6332A3?style=plastic&amp;logo=uv&amp;logoColor=6332A3&amp;labelColor=white"></a>
      </p>
      <p>
        <a href="#локальный-запуск">Быстрый старт</a> ·
        <a href="docs/README.md">Документация</a> ·
        <a href="docs/API.md">REST API</a> ·
        <a href="docs/CLI.md">Командная строка</a>
      </p>
    </td>
  </tr>
</table>

[![CI](https://github.com/OmnyVision/CloudVault/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/OmnyVision/CloudVault/actions/workflows/ci.yml)
[![Release](https://github.com/OmnyVision/CloudVault/actions/workflows/release.yml/badge.svg)](https://github.com/OmnyVision/CloudVault/actions/workflows/release.yml)
[Выпуски](https://github.com/OmnyVision/CloudVault/releases) · [Запуск комплекта](docs/Run.md) · [Обновление](docs/Compatibility.md)

CloudVault — менеджер секретов для собственной инфраструктуры. Приложения и пользователи получают доступ к паролям, ключам и настройкам через REST API или консольный клиент. При обновлении секрета CloudVault сохраняет предыдущие версии.

## Как устроено хранилище

Сервис шифрует значения секретов перед записью в PostgreSQL. При первой инициализации он выдаёт мастер-ключ и root-токен. Мастер-ключ открывает хранилище, а root-токен даёт административный доступ. В базе хранятся их хеши.

Пользователи входят по имени и паролю, приложения — через AppRole. Права задаются для путей. Например, сервису можно разрешить чтение `secret/data/billing/*`, а запись оставить за администратором. По журналу аудита можно проверить, кто и когда обращался к секрету.

## Локальный запуск

Для чистого стенда понадобятся Docker с Compose v2 и OpenSSL. В корне проекта выполните команды в Bash. Для существующей установки прочитайте [порядок обновления](docs/Compatibility.md) и сохраните действующие параметры. Используйте один процесс API с одной базой. Ключ открытия хранится в памяти процесса.

```bash
if [ ! -e .env ]; then
  (
    umask 077
    for name in POSTGRES_PASSWORD APP_SECRET_KEY APP_INIT_TOKEN; do
      printf '%s=%s\n' "$name" "$(openssl rand -hex 32)"
    done > .env
  )
fi
docker compose up --build -d --wait --wait-timeout 150
curl -fsS http://127.0.0.1:8000/sys/health
```

API доступен на loopback, порт PostgreSQL остаётся внутри сети Compose. Для доступа через сеть настройте TLS и ограничьте круг клиентов. Смотрите [список параметров](.env.example). Для первичной инициализации в той же оболочке экспортируйте токен из созданного вами файла.

```bash
export APP_INIT_TOKEN="$(sed -n 's/^APP_INIT_TOKEN=//p' .env)"
```

На новой базе ожидается `{"status":"healthy","sealed":true,"initialized":false}`. Поле `sealed` показывает, закрыто ли хранилище. Перед записью первого секрета выполните [инициализацию](docs/API.md#инициализация) или воспользуйтесь [консольным клиентом](docs/CLI.md). Выберите один способ. Повторный запуск `init` не выдаст ключ ещё раз.

## Что находится в репозитории

| Компонент | Назначение |
| --- | --- |
| [REST API](app/entrypoints/rest/) | Маршруты FastAPI, схемы запросов и проверка доступа |
| [Консольный клиент](app/cli/) | Команды `cloudvault` и локальные настройки |
| [Бизнес-логика](app/business_logic/) | Управление ключами, версиями секретов, политиками и аудитом |
| [Репозитории](app/repositories/) | Модели SQLAlchemy и работа с PostgreSQL |
| [Конфигурация](app/config/) | Настройки приложения и подключения к базе |
| [Миграции](migrations/) | История изменений схемы базы данных |
| [Docker Compose](docker-compose.yml) | Локальный запуск сервиса и PostgreSQL |
| [Тесты](tests/) | Проверки HTTP API |
| [Документация](docs/README.md) | Настройка, команды и сценарии проверки |

## Участие в разработке

[Руководство для участников](CONTRIBUTING.md) · [Правила общения](CODE_OF_CONDUCT.md) · [Сообщить об уязвимости](SECURITY.md)

## Лицензия

[MIT](LICENSE)
