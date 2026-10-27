from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.const import PROJECT_PATH


ENV_FILE_PATH = PROJECT_PATH / ".env"


class DatabaseConfig(BaseSettings):
    """Database app config."""

    PG_DSN: PostgresDsn | None = None
    POOL_SIZE: int = 2

    model_config = SettingsConfigDict(
        env_prefix="APP_", env_file=ENV_FILE_PATH, extra="ignore"
    )


class AppConfig(BaseSettings):
    """App config."""

    TAG_VERSION: str = "v 0.1.0"
    SECRET_KEY: str | None = None
    ALGORITHM: str | None = None
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ROOT_TOKEN: str | None = None
    AUTO_UNSEAL: bool = False
    MASTER_KEY: str | None = None
    ROOT_PATH: str = ""

    model_config = SettingsConfigDict(
        env_prefix="APP_", env_file=ENV_FILE_PATH, extra="ignore"
    )


def get_app_config() -> AppConfig:
    return AppConfig()


def get_database_config() -> DatabaseConfig:
    return DatabaseConfig()
