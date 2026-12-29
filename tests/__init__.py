import os
import secrets

for key in ("APP_ROOT_TOKEN", "APP_MASTER_KEY", "CLOUDVAULT_TOKEN", "CLOUDVAULT_ADDR"):
    os.environ[key] = ""
os.environ.update(
    APP_AUTO_UNSEAL="false",
    APP_SECRET_KEY=secrets.token_hex(32),
    APP_INIT_TOKEN=secrets.token_hex(20),
    APP_ACCESS_TOKEN_EXPIRE_MINUTES=str(60),
    APP_PG_DSN="postgresql+asyncpg://127.0.0.1:1/unconfigured",
)
