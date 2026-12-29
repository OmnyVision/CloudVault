from importlib.metadata import version
from typing import ClassVar

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.const import PROJECT_PATH

ENV_FILE_PATH = PROJECT_PATH / ".env"


class DatabaseConfig(BaseSettings):
    """Database app config."""

    PG_DSN: PostgresDsn | None = None
    POOL_SIZE: int = 2

    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=ENV_FILE_PATH,
        extra="ignore",
        hide_input_in_errors=True,
    )


class AppConfig(BaseSettings):
    """App config."""

    TAG_VERSION: ClassVar[str] = version("cloudvoult")
    SECRET_KEY: str = Field(
        default_factory=str, min_length=16, repr=False, validate_default=True
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, gt=0, le=35791394)
    ROOT_TOKEN: str | None = None
    AUTO_UNSEAL: bool = False
    MASTER_KEY: str | None = None
    INIT_TOKEN: str | None = None

    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=ENV_FILE_PATH,
        extra="ignore",
        hide_input_in_errors=True,
    )


def get_app_config() -> AppConfig:
    return AppConfig()


def get_database_config() -> DatabaseConfig:
    return DatabaseConfig()
