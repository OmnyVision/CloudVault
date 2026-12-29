# Запуск готового комплекта CloudVault

Для Linux amd64 нужны Docker, Compose v2 и доступ к образу PostgreSQL 16 Alpine. Скачайте все пять файлов выпуска в новый каталог. Проверьте происхождение релиза и сравните контрольные суммы до распаковки.

```bash
sha256sum -c SHA256SUMS.txt
docker load -i "$(echo cloudvault-*-linux-amd64.tar.gz)"
tar xzf cloudvault-*-compose.tar.gz
umask 077
cp .env.example .env
for key in POSTGRES_PASSWORD APP_SECRET_KEY APP_INIT_TOKEN; do
  sed -i.bak "s/^$key=$/$key=$(openssl rand -hex 32)/" .env
done
rm -f .env.bak
docker compose up -d --wait --wait-timeout 150
curl -fsS http://127.0.0.1:8000/sys/health
```

Эти команды предназначены для первого запуска с новым томом. В существующей установке сохраните старые параметры PostgreSQL и JWT, имя Compose-проекта и том. Перед обновлением сделайте резервную копию. Смените только CLOUDVAULT_IMAGE на тег из нового .env.example и прочтите примечания к миграциям.

Для установки клиента используйте Python 3.14 в отдельном виртуальном окружении.

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install ./*.whl
set -a
source .env
set +a
.venv/bin/cloudvault status
.venv/bin/cloudvault init
```

Выполняйте init только на пустой базе в приватном терминале. Сохраните однократно выданные ключ и root-токен вне сервера. После перезапуска откройте хранилище через POST /sys/unseal с JSON-полем key, используя защищённый клиент. Не размещайте ключ в истории команд или логах. Доступ извне требует настройки TLS и ограничения доступа. Остановка с сохранением тома выполняется командой `docker compose down`.
