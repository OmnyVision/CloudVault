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

CloudVault — менеджер секретов для собственной инфраструктуры. Приложения и пользователи получают доступ к паролям, ключам и настройкам через REST API или консольный клиент. При обновлении секрета CloudVault сохраняет предыдущие версии.

## Как устроено хранилище

Сервис шифрует значения секретов перед записью в PostgreSQL. При первой инициализации он выдаёт мастер-ключ и root-токен. Мастер-ключ открывает хранилище, а root-токен даёт административный доступ. В базе хранятся их хеши.

Пользователи входят по имени и паролю, приложения — через AppRole. Права задаются для путей. Например, сервису можно разрешить чтение `secret/data/billing/*`, а запись оставить за администратором. По журналу аудита можно проверить, кто и когда обращался к секрету.

## Локальный запуск

Для нового изолированного стенда понадобятся Docker с Compose и OpenSSL. Из корня проекта создайте локальный файл с параметрами запуска. Команды сохранят существующий `.env`, если он уже есть.

```sh
if [ ! -e .env ]; then
  (
    umask 077
    printf 'POSTGRES_PASSWORD=%s\nAPP_SECRET_KEY=%s\n' \
      "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" > .env
  )
fi
docker compose up -d --build --wait
docker compose ps
```

Compose запускает PostgreSQL и применяет миграции перед стартом API. Порты `8000` и `5435` публикуются на хосте. Ограничьте доступ к стенду до первого запуска, поскольку по умолчанию инициализация доступна без токена.

## Проверка работы

```sh
curl -fsS http://127.0.0.1:8000/sys/health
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

MIT
