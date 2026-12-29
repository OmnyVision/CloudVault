# Проверка работы CloudVault

[Документация](README.md) · [REST API](API.md) · [Консольный клиент](CLI.md)

Сценарий проверяет запись двух версий секрета, чтение предыдущего значения, мягкое удаление и восстановление. Используйте изолированный стенд и тестовую учётную запись ОС. Клиент хранит токен в `~/.cloudvault/config.json`.

## Подготовка

Запустите [сервис](../README.md#локальный-запуск) и [активируйте окружение CLI](CLI.md). В новой оболочке задайте адрес стенда и проверьте его состояние.

```sh
export CLOUDVAULT_ADDR=http://127.0.0.1:8000
cloudvault status
```

Только для новой пустой базы выполните `cloudvault init` и сохраните мастер-ключ и root-токен. Если вы уже проходили [инициализацию через API](API.md#инициализация), используйте полученный токен. Для сценария нужны открытое хранилище и права администратора. Убедитесь, что тестовый путь `demo/config` свободен.

## Запись и чтение

```sh
cloudvault secret write demo/config '{"region":"east"}'
cloudvault secret write demo/config '{"region":"west"}'
cloudvault secret versions demo/config
cloudvault secret read demo/config --version 1
cloudvault secret read demo/config
```

У секрета должны появиться две версии. Чтение первой возвращает `east`, чтение без номера — `west`.

## Удаление и восстановление

```sh
cloudvault secret delete demo/config
cloudvault secret versions demo/config
cloudvault secret undelete demo/config
cloudvault secret read demo/config
cloudvault audit --limit 20
```

После удаления ожидается `is_deleted=true`, а после восстановления снова доступно значение `west`. В журнале проверьте события `secret_delete` и `secret_undelete` для пути `secret/data/demo/config`.

## Если результат отличается

| Ответ | Что проверить |
| --- | --- |
| HTTP 401 | Срок действия токена и переменную `CLOUDVAULT_TOKEN` |
| HTTP 403 | Права на полный путь секрета. Проверьте назначение политики и её действующие правила |
| HTTP 404 | Путь, номер версии и отметку об удалении |
| HTTP 422 | Наличие объекта `data` в теле запроса при записи через REST API |
| HTTP 503 | Доступность PostgreSQL, состояние `sealed` и [загрузку состояния хранилища](README.md#состояние-хранилища) |

После проверки выполните `cloudvault logout` и удалите тестовый токен из окружения командой `unset CLOUDVAULT_TOKEN`.
